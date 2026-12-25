#!/usr/bin/env python3
"""Reliability (10-run consistency) and Two-Tool Comparison runner for QueryQuest.

Modes:
  1. Default (10-run reliability):
     Runs the main prompt (`P1_classify_extract` or full chain) on one chosen
     ticket N times (default 10), saves `/results/reliability_runs.csv` and
     `/results/reliability_summary.md` with consistency stats computed strictly
     from measured runs.

  2. `--run-tools-compare`:
     Runs the same 30 tickets (default T001..T030) through two configured
     providers (`gemini` and `openai_compatible`), saving per-ticket records to
     `/results/tool_comparison_runs.csv` and per-provider latency, valid JSON
     rate, and error summaries to `/results/tool_comparison_summary.md`.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import statistics
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional

from pipeline_utils import (
    DATA_DIR,
    RESULTS_DIR,
    call_step_with_retry,
    load_env_file,
    load_kb_text,
    load_schemas,
    load_tickets,
    render_prompt,
    run_ticket_chain,
    sanitize_minimal_data,
)

RELIABILITY_COLUMNS: List[str] = [
    "run_number",
    "ticket_id",
    "json_valid",
    "category",
    "urgency",
    "variation",
    "retried",
    "latency_ms",
    "error",
]

COMPARE_COLUMNS: List[str] = [
    "provider",
    "model",
    "ticket_id",
    "json_valid",
    "retried",
    "category",
    "urgency",
    "latency_ms",
    "flagged_promise",
    "error",
]


def _percentile(values: List[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round((pct / 100.0) * (len(ordered) - 1)))))
    return round(ordered[idx], 1)


def _describe_diff(run: Dict[str, Any], baseline: Optional[Dict[str, Any]]) -> str:
    if not run["json_valid"]:
        return f"invalid_json: {run['error']}"
    if baseline is None:
        return "no_valid_baseline"
    diffs: List[str] = []
    if run["category"] != baseline["category"]:
        diffs.append(f"category: {baseline['category']} -> {run['category']}")
    if run["urgency"] != baseline["urgency"]:
        diffs.append(f"urgency: {baseline['urgency']} -> {run['urgency']}")
    base_payload = baseline.get("payload") or {}
    run_payload = run.get("payload") or {}
    for subkey in ("extracted_details", "risk_signals"):
        if subkey in base_payload and subkey in run_payload:
            b_sub = base_payload[subkey]
            r_sub = run_payload[subkey]
            changed_keys = [k for k in b_sub if b_sub.get(k) != r_sub.get(k)]
            if changed_keys:
                diffs.append(f"{subkey} diff ({', '.join(changed_keys)})")
    return "; ".join(diffs) if diffs else "none"


def run_reliability_suite(
    ticket: Dict[str, str],
    kb_text: str,
    schemas: Dict[str, Any],
    runs: int = 10,
    provider: str = "gemini",
    model: Optional[str] = None,
    scope: str = "p1",
    sleep_s: float = 4.5,
    csv_out: Path = RESULTS_DIR / "reliability_runs.csv",
    md_out: Path = RESULTS_DIR / "reliability_summary.md",
) -> None:
    """Run the main prompt (or full chain) `runs` times on a single ticket."""
    ticket_id = ticket["ticket_id"].strip()
    clean_sub, clean_body, _ = sanitize_minimal_data(
        ticket.get("subject", ""), ticket.get("body", "")
    )
    p1_prompt = render_prompt(
        "P1_classify_extract",
        {
            "[TICKET_ID]": ticket_id,
            "[TICKET_SUBJECT]": clean_sub,
            "[TICKET_BODY]": clean_body,
            "[KB_TEXT]": kb_text,
        },
        schema_obj=schemas["P1_classify_extract"],
    )

    records: List[Dict[str, Any]] = []
    provider_label = provider

    for run_num in range(1, runs + 1):
        print(f"[Run {run_num}/{runs}] Ticket {ticket_id} via {provider} ({scope})...", flush=True)
        if scope == "chain":
            res = run_ticket_chain(
                ticket=ticket,
                kb_text=kb_text,
                schemas=schemas,
                provider=provider,
                model_override=model,
                sleep_s=sleep_s,
            )
            provider_label = res["provider_label"]
            records.append(
                {
                    "run_number": run_num,
                    "ticket_id": ticket_id,
                    "json_valid": res["json_valid"],
                    "category": res["category"],
                    "urgency": res["urgency"],
                    "retried": res["retried"],
                    "latency_ms": res["latency_ms"],
                    "error": res["error"],
                    "payload": None,
                }
            )
        else:
            step_res = call_step_with_retry(
                "P1_classify_extract",
                p1_prompt,
                ticket_id,
                schemas,
                provider=provider,
                model_override=model,
                sleep_s=sleep_s,
            )
            provider_label = step_res["provider_label"]
            data = step_res["data"] or {}
            records.append(
                {
                    "run_number": run_num,
                    "ticket_id": ticket_id,
                    "json_valid": step_res["ok"],
                    "category": data.get("category", "INVALID_JSON"),
                    "urgency": data.get("urgency", "INVALID_JSON"),
                    "retried": step_res["retried"],
                    "latency_ms": step_res["total_latency_ms"],
                    "error": step_res["error"],
                    "payload": data if step_res["ok"] else None,
                }
            )

        if run_num < runs and sleep_s > 0:
            time.sleep(sleep_s)

    # Determine modal (category, urgency) baseline strictly from measured valid runs
    valid_runs = [r for r in records if r["json_valid"]]
    baseline: Optional[Dict[str, Any]] = None
    if valid_runs:
        pair_counts = Counter((r["category"], r["urgency"]) for r in valid_runs)
        mode_pair, _ = pair_counts.most_common(1)[0]
        baseline = next(
            r for r in valid_runs if (r["category"], r["urgency"]) == mode_pair
        )

    for r in records:
        r["variation"] = _describe_diff(r, baseline)

    csv_out.parent.mkdir(parents=True, exist_ok=True)
    with csv_out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=RELIABILITY_COLUMNS)
        writer.writeheader()
        for r in records:
            writer.writerow({col: r[col] for col in RELIABILITY_COLUMNS})

    # Compute consistency statistics strictly from observed data
    total = len(records)
    valid_count = len(valid_runs)
    valid_pct = round((valid_count / total) * 100.0, 1) if total else 0.0
    latencies = [float(r["latency_ms"]) for r in records]

    cat_counts = Counter(r["category"] for r in valid_runs)
    urg_counts = Counter(r["urgency"] for r in valid_runs)
    pair_counts_all = Counter((r["category"], r["urgency"]) for r in valid_runs)

    mode_cat, mode_cat_n = cat_counts.most_common(1)[0] if cat_counts else ("N/A", 0)
    mode_urg, mode_urg_n = urg_counts.most_common(1)[0] if urg_counts else ("N/A", 0)
    mode_pair_val, mode_pair_n = (
        pair_counts_all.most_common(1)[0] if pair_counts_all else (("N/A", "N/A"), 0)
    )
    zero_var_count = sum(1 for r in records if r["variation"] == "none")

    lines = [
        "# 10-Run Prompt Reliability Results",
        "",
        f"- **Measured At (UTC):** {dt.datetime.now(dt.timezone.utc).isoformat()}",
        f"- **Ticket Tested:** `{ticket_id}`",
        f"- **Scope:** `{scope}`",
        f"- **Provider / Model:** `{provider_label}`",
        f"- **Total Runs:** `{total}`",
        "",
        "## Per-Run Table",
        "",
        "| Run # | json_valid | category | urgency | variation | retried | latency_ms |",
        "| :---: | :---: | :--- | :--- | :--- | :---: | ---: |",
    ]
    for r in records:
        lines.append(
            f"| {r['run_number']} | {r['json_valid']} | {r['category']} | "
            f"{r['urgency']} | {r['variation']} | {r['retried']} | {r['latency_ms']} |"
        )

    lines.extend(
        [
            "",
            "## Computed Consistency Summary (From Measured Runs)",
            "",
            f"- **Valid JSON Rate:** `{valid_count}/{total}` (`{valid_pct}%`)",
            f"- **Category Agreement:** `{mode_cat}` appeared in `{mode_cat_n}/{valid_count}` valid runs"
            + (f" (`{round((mode_cat_n / valid_count) * 100.0, 1)}%`)" if valid_count else ""),
            f"- **Urgency Agreement:** `{mode_urg}` appeared in `{mode_urg_n}/{valid_count}` valid runs"
            + (f" (`{round((mode_urg_n / valid_count) * 100.0, 1)}%`)" if valid_count else ""),
            f"- **Joint `(category, urgency)` Agreement:** `{mode_pair_val[0]} / {mode_pair_val[1]}` in `{mode_pair_n}/{total}` total runs"
            + (f" (`{round((mode_pair_n / total) * 100.0, 1)}%`)" if total else ""),
            f"- **Zero-Variation Runs (Exact Payload Match to Baseline):** `{zero_var_count}/{total}`",
            f"- **Latency (ms) — Min / Mean / Median / Max:** "
            f"`{min(latencies) if latencies else 0.0}` / "
            f"`{round(statistics.mean(latencies), 1) if latencies else 0.0}` / "
            f"`{round(statistics.median(latencies), 1) if latencies else 0.0}` / "
            f"`{max(latencies) if latencies else 0.0}`",
        ]
    )
    md_out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nSaved {csv_out} and {md_out}")


def run_tools_compare(
    tickets: List[Dict[str, str]],
    kb_text: str,
    schemas: Dict[str, Any],
    provider_a: str = "gemini",
    model_a: Optional[str] = None,
    provider_b: str = "openai_compatible",
    model_b: Optional[str] = None,
    scope: str = "chain",
    sleep_s: float = 4.5,
    csv_out: Path = RESULTS_DIR / "tool_comparison_runs.csv",
    md_out: Path = RESULTS_DIR / "tool_comparison_summary.md",
) -> None:
    """Run the same tickets through two providers and record latency, valid JSON rate, and errors."""
    providers = [
        ("provider_a", provider_a, model_a),
        ("provider_b", provider_b, model_b),
    ]
    all_rows: List[Dict[str, Any]] = []
    by_provider: Dict[str, List[Dict[str, Any]]] = {}

    for slot, prov, mod in providers:
        prov_rows: List[Dict[str, Any]] = []
        total = len(tickets)
        for idx, ticket in enumerate(tickets, start=1):
            tid = ticket["ticket_id"].strip()
            print(f"[{slot}:{prov} {idx}/{total}] Running {tid} ({scope})...", flush=True)
            if scope == "p1":
                clean_sub, clean_body, _ = sanitize_minimal_data(
                    ticket.get("subject", ""), ticket.get("body", "")
                )
                p1_prompt = render_prompt(
                    "P1_classify_extract",
                    {
                        "[TICKET_ID]": tid,
                        "[TICKET_SUBJECT]": clean_sub,
                        "[TICKET_BODY]": clean_body,
                        "[KB_TEXT]": kb_text,
                    },
                    schema_obj=schemas["P1_classify_extract"],
                )
                step_res = call_step_with_retry(
                    "P1_classify_extract",
                    p1_prompt,
                    tid,
                    schemas,
                    provider=prov,
                    model_override=mod,
                    sleep_s=sleep_s,
                )
                data = step_res["data"] or {}
                row = {
                    "provider": prov,
                    "model": step_res["provider_label"],
                    "ticket_id": tid,
                    "json_valid": step_res["ok"],
                    "retried": step_res["retried"],
                    "category": data.get("category", "INVALID_JSON"),
                    "urgency": data.get("urgency", "INVALID_JSON"),
                    "latency_ms": step_res["total_latency_ms"],
                    "flagged_promise": "NOT_RUN_P1_ONLY",
                    "error": step_res["error"],
                }
            else:
                res = run_ticket_chain(
                    ticket=ticket,
                    kb_text=kb_text,
                    schemas=schemas,
                    provider=prov,
                    model_override=mod,
                    sleep_s=sleep_s,
                )
                row = {
                    "provider": prov,
                    "model": res["provider_label"],
                    "ticket_id": tid,
                    "json_valid": res["json_valid"],
                    "retried": res["retried"],
                    "category": res["category"],
                    "urgency": res["urgency"],
                    "latency_ms": res["latency_ms"],
                    "flagged_promise": res["flagged_promise"],
                    "error": res["error"],
                }
            prov_rows.append(row)
            all_rows.append(row)
            if idx < total and sleep_s > 0:
                time.sleep(sleep_s)
        by_provider[slot] = prov_rows

    csv_out.parent.mkdir(parents=True, exist_ok=True)
    with csv_out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COMPARE_COLUMNS)
        writer.writeheader()
        for r in all_rows:
            writer.writerow(r)

    # Aggregate statistics strictly from observed rows
    summary_lines = [
        "# Free-Tier Tool Comparison Results",
        "",
        f"- **Measured At (UTC):** {dt.datetime.now(dt.timezone.utc).isoformat()}",
        f"- **Tickets Evaluated per Provider:** `{len(tickets)}`",
        f"- **Chain Scope:** `{scope}`",
        "",
        "| Provider / Model | Tickets | Valid JSON | Valid JSON % | Retries | Errors | Avg Latency (ms) | Median Latency (ms) | P95 Latency (ms) | Flagged Promises |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]

    error_notes: List[str] = []
    for slot in ("provider_a", "provider_b"):
        rows = by_provider[slot]
        n = len(rows)
        model_lbl = rows[0]["model"] if rows else slot
        valid_n = sum(1 for r in rows if r["json_valid"])
        valid_pct = round((valid_n / n) * 100.0, 1) if n else 0.0
        retry_n = sum(1 for r in rows if r["retried"])
        errs = [r for r in rows if r["error"]]
        lats = [float(r["latency_ms"]) for r in rows]
        avg_lat = round(statistics.mean(lats), 1) if lats else 0.0
        med_lat = round(statistics.median(lats), 1) if lats else 0.0
        p95_lat = _percentile(lats, 95)
        flagged_n = sum(1 for r in rows if r["flagged_promise"] is True)
        flagged_str = str(flagged_n) if scope == "chain" else "N/A (p1)"
        summary_lines.append(
            f"| `{model_lbl}` | {n} | {valid_n} | {valid_pct}% | {retry_n} | "
            f"{len(errs)} | {avg_lat} | {med_lat} | {p95_lat} | {flagged_str} |"
        )
        if errs:
            error_notes.append(f"### Errors Observed — `{model_lbl}`")
            for er in errs:
                error_notes.append(f"- `{er['ticket_id']}`: {er['error']}")

    # Cross-provider classification agreement on mutually valid tickets
    map_a = {r["ticket_id"]: r for r in by_provider["provider_a"] if r["json_valid"]}
    map_b = {r["ticket_id"]: r for r in by_provider["provider_b"] if r["json_valid"]}
    common_ids = sorted(set(map_a) & set(map_b))
    if common_ids:
        cat_agree = sum(1 for tid in common_ids if map_a[tid]["category"] == map_b[tid]["category"])
        urg_agree = sum(1 for tid in common_ids if map_a[tid]["urgency"] == map_b[tid]["urgency"])
        summary_lines.extend(
            [
                "",
                "## Cross-Provider Agreement (Mutually Valid Tickets)",
                "",
                f"- **Mutually Valid Tickets:** `{len(common_ids)}/{len(tickets)}`",
                f"- **Category Agreement:** `{cat_agree}/{len(common_ids)}` (`{round((cat_agree / len(common_ids)) * 100.0, 1)}%`)",
                f"- **Urgency Agreement:** `{urg_agree}/{len(common_ids)}` (`{round((urg_agree / len(common_ids)) * 100.0, 1)}%`)",
            ]
        )

    if error_notes:
        summary_lines.extend(["", "## Error Log"] + error_notes)
    else:
        summary_lines.extend(["", "## Error Log", "- No errors observed across either provider."])

    md_out.write_text("\n".join(summary_lines) + "\n", encoding="utf-8")
    print(f"\nSaved {csv_out} and {md_out}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run 10-run prompt reliability checks or two-provider tool comparison."
    )
    parser.add_argument(
        "--run-tools-compare",
        action="store_true",
        help="Run the same tickets (default 30) across two providers and compare metrics.",
    )
    parser.add_argument(
        "--tickets",
        type=Path,
        default=DATA_DIR / "tickets.csv",
        help="Path to tickets CSV (default: data/tickets.csv).",
    )
    parser.add_argument(
        "--ticket-id",
        type=str,
        default="T001",
        help="Chosen ticket_id for 10-run reliability mode (default: T001).",
    )
    parser.add_argument(
        "--runs",
        type=int,
        default=10,
        help="Number of repeated runs for reliability mode (default: 10).",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=30,
        help="Number of tickets for --run-tools-compare (default: 30).",
    )
    parser.add_argument(
        "--scope",
        choices=["p1", "chain"],
        default=None,
        help="Defaults to 'p1' for reliability mode and 'chain' for --run-tools-compare.",
    )
    parser.add_argument(
        "--provider",
        choices=["gemini", "openai_compatible"],
        default="gemini",
        help="Provider for 10-run reliability mode (default: gemini).",
    )
    parser.add_argument("--model", type=str, default=None, help="Optional model override for reliability mode.")
    parser.add_argument("--provider-a", choices=["gemini", "openai_compatible"], default="gemini")
    parser.add_argument("--model-a", type=str, default=None)
    parser.add_argument("--provider-b", choices=["gemini", "openai_compatible"], default="openai_compatible")
    parser.add_argument("--model-b", type=str, default=None)
    parser.add_argument(
        "--sleep",
        type=float,
        default=4.5,
        help="Seconds to pause between API calls (default: 4.5).",
    )
    parser.add_argument(
        "--check-setup",
        action="store_true",
        help="Validate selected ticket, prompts, and schemas locally without calling APIs.",
    )
    return parser.parse_args()


def main() -> int:
    load_env_file()
    args = parse_args()

    schemas = load_schemas()
    kb_text = load_kb_text()
    all_tickets = load_tickets(args.tickets)

    if args.check_setup:
        matches = [t for t in all_tickets if t["ticket_id"] == args.ticket_id]
        if not matches:
            print(f"Ticket {args.ticket_id} not found in {args.tickets}", file=sys.stderr)
            return 1
        compare_count = min(args.limit, len(all_tickets))
        print(
            f"Setup check passed: ticket={args.ticket_id} found; "
            f"compare_subset={compare_count} tickets; KB={len(kb_text.split())} words."
        )
        return 0

    if args.run_tools_compare:
        scope = args.scope or "chain"
        subset = all_tickets[: args.limit]
        run_tools_compare(
            tickets=subset,
            kb_text=kb_text,
            schemas=schemas,
            provider_a=args.provider_a,
            model_a=args.model_a,
            provider_b=args.provider_b,
            model_b=args.model_b,
            scope=scope,
            sleep_s=args.sleep,
        )
        return 0

    matches = [t for t in all_tickets if t["ticket_id"] == args.ticket_id]
    if not matches:
        print(f"Error: ticket_id '{args.ticket_id}' not found in {args.tickets}", file=sys.stderr)
        return 1

    scope = args.scope or "p1"
    run_reliability_suite(
        ticket=matches[0],
        kb_text=kb_text,
        schemas=schemas,
        runs=args.runs,
        provider=args.provider,
        model=args.model,
        scope=scope,
        sleep_s=args.sleep,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
