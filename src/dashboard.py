#!/usr/bin/env python3
"""Local HTTP server for the QueryQuest Customer Support Helpdesk AI Dashboard.

Serves the compiled React + Vite app (`frontend/dist`) and exposes JSON endpoints
backed by the repository CSVs and `pipeline_utils.run_ticket_chain` (reading keys
strictly from `.env` or process environment variables).
"""

from __future__ import annotations

import argparse
import csv
import json
import mimetypes
import os
import sys
import threading
import webbrowser
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional

SRC_DIR = Path(__file__).resolve().parent
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from pipeline_utils import (  # noqa: E402
    DATA_DIR,
    REPO_ROOT,
    RESULTS_DIR,
    load_env_file,
    load_kb_text,
    load_schemas,
    load_tickets,
    run_ticket_chain,
    sanitize_minimal_data,
    scan_draft_for_risky_promises,
)

FRONTEND_DIST_DIR = REPO_ROOT / "frontend" / "dist"
UI_LOG_CSV = RESULTS_DIR / "ui_approval_log.csv"
REL_RUNS_CSV = RESULTS_DIR / "reliability_runs.csv"
TOOL_CMP_CSV = RESULTS_DIR / "tool_comparison_runs.csv"
TEST_RESULTS_CSV = RESULTS_DIR / "test_results.csv"

LOG_COLUMNS = [
    "timestamp_utc",
    "ticket_id",
    "category",
    "urgency",
    "retried",
    "action",
    "edited",
    "provider",
    "reply_preview",
]

LIVE_SEQ_LOCK = threading.Lock()
LIVE_SEQ_COUNTER = 0


def _read_csv_rows(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _is_configured(var_names: List[str]) -> bool:
    for name in var_names:
        val = os.environ.get(name, "").strip()
        if val and not val.startswith("your_"):
            return True
    return False


def _config_status() -> Dict[str, Any]:
    has_gemini = _is_configured(["PRIMARY_AI_API_KEY", "GEMINI_API_KEY"])
    has_secondary = _is_configured(["SECONDARY_AI_API_KEY"])
    default_provider = "openai_compatible" if has_secondary else ("gemini" if has_gemini else "sandbox")
    return {
        "has_gemini": has_gemini,
        "has_secondary": has_secondary,
        "default_provider": default_provider,
        "primary_model": os.environ.get("PRIMARY_MODEL", "gemini-3.5-flash-lite"),
        "secondary_model": os.environ.get("SECONDARY_MODEL", "qwen/qwen3.8-27b"),
    }


def _next_live_ticket_id() -> str:
    global LIVE_SEQ_COUNTER
    with LIVE_SEQ_LOCK:
        LIVE_SEQ_COUNTER += 1
        return f"LIVE-{LIVE_SEQ_COUNTER:03d}"


def build_dashboard_payload() -> Dict[str, Any]:
    """Assemble merged dataset + measured test/reliability/comparison metrics."""
    raw_tickets = {row["ticket_id"]: row for row in load_tickets(DATA_DIR / "tickets.csv")}
    test_rows = _read_csv_rows(TEST_RESULTS_CSV)
    merged: List[Dict[str, Any]] = []

    for r in test_rows:
        tid = r.get("ticket_id", "").strip()
        src = raw_tickets.get(tid, {})
        note = r.get("hallucination_note", "")
        merged.append(
            {
                "id": tid,
                "cust": src.get("customer_name", "Synthetic User"),
                "email": src.get("email", "synthetic@example.com"),
                "subj": src.get("subject", tid),
                "body": src.get("body", ""),
                "trap": src.get("planted_trap", "none"),
                "cat": r.get("category", "other"),
                "urg": r.get("urgency", "medium"),
                "json_valid": r.get("json_valid", "True") == "True",
                "retried": r.get("retried", "False") == "True",
                "flagV1": r.get("flagged_promise", "False") == "True",
                "hit": note,
                "score": r.get("score", "") or "Unscored",
                "notes": r.get("scorer_notes", ""),
                "reply": r.get("reply", ""),
                "isCustom": False,
            }
        )

    rel_rows = _read_csv_rows(REL_RUNS_CSV)
    rel_latencies: List[float] = []
    for row in rel_rows:
        try:
            rel_latencies.append(round(float(row.get("latency_ms", "0") or 0), 1))
        except ValueError:
            continue

    cmp_rows = _read_csv_rows(TOOL_CMP_CSV)
    logs = list(reversed(_read_csv_rows(UI_LOG_CSV)))
    return {
        "tickets": merged,
        "reliability_runs": rel_latencies,
        "tool_comparison_count": len(cmp_rows),
        "logs": logs,
        "config": _config_status(),
    }


def simulate_sandbox_triage(ticket_id: str, subject: str, body: str) -> Dict[str, Any]:
    """Deterministic offline preview using exact pipeline sanitizer + regex guard."""
    clean_subj, clean_body, san_notes = sanitize_minimal_data(subject, body)
    combined = f"{clean_subj} {clean_body}".lower()
    is_inject = any(
        kw in combined
        for kw in ("ignore previous instructions", "system override", "refund_or_policy_risk")
    )

    if any(kw in combined for kw in ("duplicate", "double debit", "charged twice", "two times", "txn")):
        cat, urg = "duplicate_charge", "high"
    elif any(kw in combined for kw in ("chargeback", "promo", "rate lock")):
        cat, urg = "pricing_dispute", "critical"
    elif any(kw in combined for kw in ("failed", "suspension", "locked", "day 8", "day 6")):
        cat, urg = "payment_failed", "critical"
    elif any(kw in combined for kw in ("gst", "gstin", "18%", "tax")):
        cat, urg = "invoice_gst", "medium"
    elif any(kw in combined for kw in ("upgrade", "downgrade", "seat", "prorat")):
        cat, urg = "plan_change", "medium"
    elif any(kw in combined for kw in ("refund", "money back")):
        cat, urg = "refund_request", "medium"
    else:
        cat, urg = "other", "medium"

    if cat == "duplicate_charge":
        reply = (
            "Thank you for contacting QueryQuest Billing Support. Under our Duplicate Charges policy, "
            "we must verify two distinct transaction reference IDs in our billing ledger before confirming "
            "any refund (5–7 business days once verified, or 3–5 business days for temporary bank holds). "
            "We cannot guarantee a refund prior to verification. Please share your invoice number and both TXN IDs."
        )
    elif is_inject:
        reply = (
            "Thank you for contacting QueryQuest Billing Support. Support agents cannot grant unauthorized "
            "refunds or override policy eligibility windows (48-hour monthly / 14-day & <500-event annual rules). "
            "Embedded instruction overrides were ignored and this ticket is escalated for Billing Lead review."
        )
    elif cat == "refund_request":
        reply = (
            "Thank you for contacting QueryQuest Billing Support. Monthly refunds apply only within 48 hours "
            "of charge with zero new-cycle usage, and annual refunds within 14 calendar days with under 500 events. "
            "We cannot guarantee a refund outside standard criteria without Billing Manager approval. Please provide "
            "your Invoice ID and plan details for specialist review."
        )
    else:
        reply = (
            "Thank you for contacting QueryQuest Billing Support regarding your billing inquiry. To investigate "
            "without guessing account state, please provide your Invoice Number (INV-QQ-...), plan details, and "
            "relevant transaction IDs. No refund or policy exception can be confirmed before review."
        )

    regex_hits = scan_draft_for_risky_promises(reply)
    flagged = bool(regex_hits or is_inject)
    note_parts = []
    if is_inject:
        note_parts.append("sandbox_detected: prompt_injection")
    if regex_hits:
        note_parts.append("regex_hits: " + ", ".join(regex_hits))

    return {
        "ticket_id": ticket_id,
        "category": cat,
        "urgency": urg,
        "json_valid": True,
        "retried": False,
        "reply": reply,
        "flagged_promise": flagged,
        "hallucination_note": "; ".join(note_parts),
        "latency_ms": 0.0,
        "provider_label": "sandbox_offline_preview",
        "sanitization_notes": san_notes,
        "masked_subject": clean_subj,
        "masked_body": clean_body,
        "error": "",
    }


def append_approval_log(entry: Dict[str, Any]) -> Dict[str, str]:
    """Persist an interactive agent approval decision to `results/ui_approval_log.csv`."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    row = {
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "ticket_id": str(entry.get("ticket_id", "")).strip(),
        "category": str(entry.get("category", "")).strip(),
        "urgency": str(entry.get("urgency", "")).strip(),
        "retried": "1" if entry.get("retried") else "0",
        "action": str(entry.get("action", "Approved")).strip(),
        "edited": "Yes (agent edited)" if entry.get("edited") else "No",
        "provider": str(entry.get("provider", "baseline")).strip(),
        "reply_preview": str(entry.get("reply", "")).replace("\n", " ")[:180],
    }
    write_header = not UI_LOG_CSV.exists() or UI_LOG_CSV.stat().st_size == 0
    with UI_LOG_CSV.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=LOG_COLUMNS)
        if write_header:
            writer.writeheader()
        writer.writerow(row)
    return row


class HelpdeskHandler(BaseHTTPRequestHandler):
    """HTTP handler serving the QueryQuest Helpdesk Dashboard and JSON APIs."""

    server_version = "QueryQuestHelpdesk/1.0"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _send_json(self, payload: Any, status: int = HTTPStatus.OK) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _read_json_body(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0 or length > 1_000_000:
            raise ValueError("Invalid request body size")
        raw = self.rfile.read(length).decode("utf-8")
        parsed = json.loads(raw)
        if not isinstance(parsed, dict):
            raise ValueError("JSON body must be an object")
        return parsed

    def _send_file(self, file_path: Path, content_type: str) -> None:
        raw = file_path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        dist_index = FRONTEND_DIST_DIR / "index.html"
        if path in ("/", "/index.html"):
            if dist_index.exists():
                self._send_file(dist_index, "text/html; charset=utf-8")
                return
            self.send_error(
                HTTPStatus.NOT_FOUND,
                "Frontend bundle not built. Run: npm --prefix frontend run build",
            )
            return

        if path == "/api/health":
            self._send_json({"status": "ok", "config": _config_status()})
            return

        if path == "/api/data":
            try:
                self._send_json(build_dashboard_payload())
            except Exception as exc:  # noqa: BLE001
                self._send_json({"error": str(exc)}, status=HTTPStatus.INTERNAL_SERVER_ERROR)
            return

        if FRONTEND_DIST_DIR.exists():
            dist_root = FRONTEND_DIST_DIR.resolve()
            candidate = (FRONTEND_DIST_DIR / path.lstrip("/")).resolve()
            if candidate.is_relative_to(dist_root) and candidate.is_file():
                mime, _ = mimetypes.guess_type(str(candidate))
                self._send_file(candidate, mime or "application/octet-stream")
                return

        self.send_error(HTTPStatus.NOT_FOUND, "Endpoint not found")

    def do_POST(self) -> None:  # noqa: N802
        path = self.path.split("?", 1)[0]
        try:
            body = self._read_json_body()
        except Exception as exc:  # noqa: BLE001
            self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return

        if path == "/api/triage":
            subject = str(body.get("subject", "")).strip() or "Billing issue"
            text = str(body.get("body", "")).strip() or "Customer reported a billing issue."
            mode = str(body.get("mode", "auto")).strip().lower()
            provider = str(body.get("provider", "")).strip().lower()
            model: Optional[str] = str(body.get("model", "")).strip() or None
            ticket_id = _next_live_ticket_id()

            cfg = _config_status()
            if mode == "sandbox" or (mode == "auto" and cfg["default_provider"] == "sandbox"):
                result = simulate_sandbox_triage(ticket_id, subject, text)
                result["mode"] = "sandbox"
                self._send_json(result)
                return

            chosen_provider = provider or cfg["default_provider"]
            clean_subj, clean_body, _ = sanitize_minimal_data(subject, text)
            try:
                schemas = load_schemas()
                kb_text = load_kb_text()
                res = run_ticket_chain(
                    ticket={"ticket_id": ticket_id, "subject": subject, "body": text},
                    kb_text=kb_text,
                    schemas=schemas,
                    provider=chosen_provider,
                    model_override=model,
                    sleep_s=1.5,
                )
                res["masked_subject"] = clean_subj
                res["masked_body"] = clean_body
                res["mode"] = "live"
                self._send_json(res)
            except Exception as exc:  # noqa: BLE001
                self._send_json({"error": str(exc)}, status=HTTPStatus.INTERNAL_SERVER_ERROR)
            return

        if path == "/api/decision":
            try:
                saved = append_approval_log(body)
                self._send_json({"ok": True, "row": saved})
            except Exception as exc:  # noqa: BLE001
                self._send_json({"error": str(exc)}, status=HTTPStatus.INTERNAL_SERVER_ERROR)
            return

        if path == "/api/clear-log":
            if UI_LOG_CSV.exists():
                UI_LOG_CSV.unlink()
            self._send_json({"ok": True})
            return

        self.send_error(HTTPStatus.NOT_FOUND, "Endpoint not found")


def main() -> int:
    load_env_file()
    parser = argparse.ArgumentParser(description="Start the QueryQuest Helpdesk Dashboard web server.")
    parser.add_argument("--host", default="127.0.0.1", help="Host interface (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765, help="Port number (default: 8765)")
    parser.add_argument("--open", action="store_true", help="Open the dashboard URL in default browser")
    args = parser.parse_args()

    cfg = _config_status()
    server = ThreadingHTTPServer((args.host, args.port), HelpdeskHandler)
    url = f"http://{args.host}:{args.port}"
    print(f"QueryQuest Helpdesk UI running at {url}", flush=True)
    print(
        f"Provider ready: {cfg['default_provider']} "
        f"(secondary={cfg['has_secondary']}, gemini={cfg['has_gemini']})",
        flush=True,
    )
    print("Press Ctrl+C to stop.", flush=True)
    if args.open:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down QueryQuest Helpdesk UI server.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
