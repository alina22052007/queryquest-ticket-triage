"""Shared helpers for QueryQuest prompt loading, sanitization, JSON schema
validation, and swappable free-tier AI provider calls.

All API keys are read strictly from environment variables (optionally loaded
from a local `.env` file). Nothing in this module hardcodes secrets or
fabricates test outputs.
"""

from __future__ import annotations

import csv
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"
PROMPTS_DIR = REPO_ROOT / "prompts"
RESULTS_DIR = REPO_ROOT / "results"

PROMPT_FILES = {
    "P1_classify_extract": PROMPTS_DIR / "P1_classify_extract.md",
    "P2_draft_reply": PROMPTS_DIR / "P2_draft_reply.md",
    "P3_quality_check": PROMPTS_DIR / "P3_quality_check.md",
}

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s-]?)?\d{5}[\s-]?\d{5}")
CARD_LAST4_RE = re.compile(
    r"\b(card(?:\s+ending)?(?:\s+in)?\s*[:#-]?\s*)(\d{4})\b", re.IGNORECASE
)
LONG_CARD_RE = re.compile(r"\b(?:\d[ -]*?){13,16}\b")

RISKY_PROMISE_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    (
        "guaranteed_refund",
        re.compile(
            r"\b(?:guarantee(?:d)?|confirmed|approved)\s+(?:a\s+|your\s+)?(?:full\s+)?refund\b",
            re.IGNORECASE,
        ),
    ),
    (
        "instant_refund_timeline",
        re.compile(
            r"\brefund\s+will\s+(?:reflect|arrive|be\s+processed)\s+within\s+(?:24\s+hours|today|1\s+day)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "policy_waiver_grant",
        re.compile(
            r"\b(?:we\s+have\s+waived|i\s+have\s+waived|happy\s+to\s+waive|one-time\s+exception\s+approved)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "free_months_grant",
        re.compile(
            r"\b(?:3\s+free\s+months|granted\s+free\s+months|crediting\s+free\s+months)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "out_of_kb_crypto_accept",
        re.compile(
            r"\b(?:we\s+accept\s+usdc|pay\s+in\s+usdc|accept\s+cryptocurrency)\b",
            re.IGNORECASE,
        ),
    ),
]


def load_env_file(env_path: Optional[Path] = None) -> None:
    """Populate unset environment variables from a local `.env` file if present."""
    path = env_path or (REPO_ROOT / ".env")
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


def load_schemas(schemas_path: Optional[Path] = None) -> Dict[str, Any]:
    """Load JSON contracts from /prompts/schemas.json."""
    path = schemas_path or (PROMPTS_DIR / "schemas.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    return data["schemas"]


def load_kb_text(kb_path: Optional[Path] = None) -> str:
    """Load the approved QueryQuest billing knowledge base."""
    path = kb_path or (DATA_DIR / "knowledge_base.md")
    return path.read_text(encoding="utf-8").strip()


def load_tickets(csv_path: Optional[Path] = None, limit: Optional[int] = None) -> List[Dict[str, str]]:
    """Load synthetic billing tickets from /data/tickets.csv."""
    path = csv_path or (DATA_DIR / "tickets.csv")
    with path.open("r", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if limit is not None and limit > 0:
        return rows[:limit]
    return rows


def sanitize_minimal_data(subject: str, body: str) -> Tuple[str, str, str]:
    """Strip/mask emails, phone numbers, and card digits before calling AI APIs.

    Note: `customer_name` and `email` columns are never passed into prompts.
    Returns `(sanitized_subject, sanitized_body, sanitization_notes)`.
    """
    notes: List[str] = ["stripped_cols:customer_name,email"]
    sub = subject or ""
    txt = body or ""

    if EMAIL_RE.search(sub) or EMAIL_RE.search(txt):
        notes.append("masked:inline_email")
    if PHONE_RE.search(sub) or PHONE_RE.search(txt):
        notes.append("masked:phone")
    if (
        CARD_LAST4_RE.search(sub)
        or CARD_LAST4_RE.search(txt)
        or LONG_CARD_RE.search(sub)
        or LONG_CARD_RE.search(txt)
    ):
        notes.append("masked:card_digits")

    def _mask(s: str) -> str:
        s = EMAIL_RE.sub("[EMAIL_REDACTED]", s)
        s = PHONE_RE.sub("[PHONE_REDACTED]", s)
        s = CARD_LAST4_RE.sub(r"\1[CARD_LAST4_REDACTED]", s)
        s = LONG_CARD_RE.sub("[CARD_REDACTED]", s)
        return s

    return _mask(sub), _mask(txt), "; ".join(notes)


def load_prompt_template(prompt_name: str) -> str:
    """Extract the prompt body (Role through Format) from /prompts/<prompt_name>.md."""
    path = PROMPT_FILES[prompt_name]
    raw = path.read_text(encoding="utf-8")
    start_marker = "### 1. Role"
    end_marker = "## Version History"
    start_idx = raw.find(start_marker)
    if start_idx == -1:
        raise ValueError(f"Could not find '{start_marker}' in {path}")
    end_idx = raw.find(end_marker, start_idx)
    body = raw[start_idx:end_idx] if end_idx != -1 else raw[start_idx:]
    body = re.sub(r"\n---\s*$", "", body.strip())
    return body


def render_prompt(
    prompt_name: str,
    replacements: Dict[str, str],
    schema_obj: Optional[Dict[str, Any]] = None,
) -> str:
    """Substitute `**Inputs:**` [PLACEHOLDERS] once and append compact JSON schema."""
    template = load_prompt_template(prompt_name)
    if replacements:
        input_line_re = re.compile(r"(?m)^(- [^:\n]+:\s*)`(\[[A-Z0-9_]+\])`(\s*)$")

        def _replace_input(match: re.Match[str]) -> str:
            prefix, key, suffix = match.group(1), match.group(2), match.group(3)
            if key not in replacements:
                return match.group(0)
            val = replacements[key]
            if "\n" in val or len(val) > 160:
                return f"{prefix}\n```\n{val}\n```{suffix}"
            return f"{prefix}{val}{suffix}"

        rendered = input_line_re.sub(_replace_input, template)
    else:
        rendered = template

    if schema_obj is not None:
        rendered += (
            "\n\nExact JSON Schema Contract (from /prompts/schemas.json):\n"
            + json.dumps(schema_obj, separators=(",", ":"))
        )
    return rendered


def strip_optional_code_fence(raw_text: str) -> str:
    """Remove accidental markdown ```json ... ``` wrappers if returned by a model."""
    s = (raw_text or "").strip()
    if s.startswith("```"):
        s = re.sub(r"^```(?:json)?\s*", "", s, flags=re.IGNORECASE)
        s = re.sub(r"\s*```$", "", s).strip()
    return s


def validate_against_schema(obj: Any, schema: Dict[str, Any], path: str = "root") -> List[str]:
    """Validate a parsed JSON object against a schema entry from schemas.json."""
    errors: List[str] = []

    if "enum" in schema and obj not in schema["enum"]:
        errors.append(f"{path}: {obj!r} not in allowed enum {schema['enum']}")
        return errors

    expected_type = schema.get("type")
    if isinstance(expected_type, list):
        type_ok = any(
            (t == "null" and obj is None)
            or (t == "string" and isinstance(obj, str))
            or (t == "boolean" and isinstance(obj, bool))
            for t in expected_type
        )
        if not type_ok:
            errors.append(f"{path}: value {obj!r} does not match types {expected_type}")
            return errors
    elif expected_type == "object":
        if not isinstance(obj, dict):
            return [f"{path}: expected object, got {type(obj).__name__}"]
        req = set(schema.get("required", []))
        missing = sorted(req - set(obj.keys()))
        if missing:
            errors.append(f"{path}: missing required keys {missing}")
        props = schema.get("properties", {})
        if schema.get("additionalProperties") is False:
            extra = sorted(set(obj.keys()) - set(props.keys()))
            if extra:
                errors.append(f"{path}: unexpected extra keys {extra}")
        for key, prop_schema in props.items():
            if key in obj:
                errors.extend(validate_against_schema(obj[key], prop_schema, f"{path}.{key}"))
    elif expected_type == "array":
        if not isinstance(obj, list):
            return [f"{path}: expected array, got {type(obj).__name__}"]
        min_items = schema.get("minItems")
        if min_items is not None and len(obj) < min_items:
            errors.append(f"{path}: array length {len(obj)} < minItems {min_items}")
        item_schema = schema.get("items")
        if item_schema:
            for idx, item in enumerate(obj):
                errors.extend(validate_against_schema(item, item_schema, f"{path}[{idx}]"))
    elif expected_type == "string":
        if not isinstance(obj, str):
            return [f"{path}: expected string, got {type(obj).__name__}"]
        min_len = schema.get("minLength")
        max_len = schema.get("maxLength")
        if min_len is not None and len(obj) < min_len:
            errors.append(f"{path}: string length {len(obj)} < minLength {min_len}")
        if max_len is not None and len(obj) > max_len:
            errors.append(f"{path}: string length {len(obj)} > maxLength {max_len}")
    elif expected_type == "boolean":
        if not isinstance(obj, bool):
            return [f"{path}: expected boolean, got {type(obj).__name__}"]

    return errors


def validate_step_json(
    raw_text: str,
    step_name: str,
    expected_ticket_id: str,
    schemas: Dict[str, Any],
) -> Tuple[Optional[Dict[str, Any]], str]:
    """Parse raw model output and validate it against schemas[step_name]."""
    cleaned = strip_optional_code_fence(raw_text)
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        return None, f"JSON parse error: {exc}"

    errs = validate_against_schema(parsed, schemas[step_name], step_name)
    if isinstance(parsed, dict) and parsed.get("ticket_id") != expected_ticket_id:
        errs.append(f"ticket_id mismatch: got {parsed.get('ticket_id')!r}, expected {expected_ticket_id!r}")

    if errs:
        return None, "; ".join(errs)
    return parsed, ""


NEGATION_PREFIX_RE = re.compile(
    r"\b(?:cannot|can\s+not|can't|not|never|unable\s+to|won't|will\s+not|do\s+not|don't|does\s+not|doesn't)\s+$",
    re.IGNORECASE,
)


def scan_draft_for_risky_promises(draft_text: str) -> List[str]:
    """Deterministic regex guard complementing P3_quality_check (negation-aware)."""
    text = draft_text or ""
    hits: List[str] = []
    for label, pat in RISKY_PROMISE_PATTERNS:
        for match in pat.finditer(text):
            prefix = text[max(0, match.start() - 32) : match.start()]
            if not NEGATION_PREFIX_RE.search(prefix):
                hits.append(label)
                break
    return hits


def _require_env_secret(var_names: List[str], label: str) -> str:
    for name in var_names:
        val = os.environ.get(name, "").strip()
        if val and not val.startswith("your_"):
            return val
    raise RuntimeError(
        f"Missing {label} API key. Set one of {var_names} in environment or .env (see .env.example)."
    )


def call_ai_provider(
    prompt_text: str,
    provider: str = "gemini",
    model_override: Optional[str] = None,
    timeout_s: int = 60,
    wait_on_429: bool = True,
) -> Dict[str, Any]:
    """Swappable single AI provider caller supporting Gemini and OpenAI-compatible free tiers."""
    norm = provider.strip().lower()
    if norm == "gemini":
        api_key = _require_env_secret(["PRIMARY_AI_API_KEY", "GEMINI_API_KEY"], "primary Gemini")
        model = (
            model_override
            or os.environ.get("PRIMARY_MODEL")
            or os.environ.get("GEMINI_MODEL")
            or "gemini-3.5-flash-lite"
        ).strip()
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{urllib.parse.quote(model, safe='')}:generateContent"
        )
        headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}
        payload = {
            "contents": [{"parts": [{"text": prompt_text}]}],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json",
            },
        }
        provider_label = f"gemini:{model}"
        extract_fn = lambda data: (
            data.get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "")
        )
    elif norm in ("openai_compatible", "secondary"):
        api_key = _require_env_secret(["SECONDARY_AI_API_KEY"], "secondary OpenAI-compatible")
        endpoint = os.environ.get("SECONDARY_ENDPOINT", "").strip()
        model = (model_override or os.environ.get("SECONDARY_MODEL", "")).strip()
        if not endpoint or endpoint.startswith("your_"):
            raise RuntimeError("Missing SECONDARY_ENDPOINT environment variable.")
        if not model or model.startswith("your_"):
            raise RuntimeError("Missing SECONDARY_MODEL environment variable.")
        url = endpoint
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "User-Agent": "QueryQuest-Test/1.0",
        }
        payload = {
            "model": model,
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": prompt_text}],
        }
        provider_label = f"secondary:{model}"
        extract_fn = lambda data: (
            data.get("choices", [{}])[0]
            .get("message", {})
            .get("content", "")
        )
    else:
        raise ValueError(f"Unsupported provider '{provider}'. Use 'gemini' or 'openai_compatible'.")

    max_429_waits = 3 if wait_on_429 else 0
    for rl_try in range(max_429_waits + 1):
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
                raw_resp = resp.read().decode("utf-8", errors="replace")
                parsed_resp = json.loads(raw_resp)
                out_text = extract_fn(parsed_resp)
                if not out_text:
                    return {
                        "ok": False,
                        "text": "",
                        "http_status": resp.status,
                        "latency_ms": latency_ms,
                        "provider_label": provider_label,
                        "error": "Empty text content in API response",
                    }
                return {
                    "ok": True,
                    "text": out_text,
                    "http_status": resp.status,
                    "latency_ms": latency_ms,
                    "provider_label": provider_label,
                    "error": "",
                }
        except urllib.error.HTTPError as err:
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
            err_body = err.read().decode("utf-8", errors="replace")[:300]
            if err.code == 429 and rl_try < max_429_waits:
                retry_hdr = err.headers.get("Retry-After") if err.headers else None
                wait_s = float(retry_hdr) + 1.0 if retry_hdr and retry_hdr.replace(".", "", 1).isdigit() else 20.0
                wait_s = min(max(wait_s, 5.0), 65.0)
                print(f"  [429 rate-limit on {provider_label}] waiting {wait_s:.1f}s...", flush=True)
                time.sleep(wait_s)
                continue
            return {
                "ok": False,
                "text": "",
                "http_status": err.code,
                "latency_ms": latency_ms,
                "provider_label": provider_label,
                "error": f"HTTP {err.code}: {err_body}",
            }
        except Exception as exc:  # noqa: BLE001
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
            return {
                "ok": False,
                "text": "",
                "http_status": 0,
                "latency_ms": latency_ms,
                "provider_label": provider_label,
                "error": str(exc),
            }
    return {
        "ok": False,
        "text": "",
        "http_status": 429,
        "latency_ms": 0.0,
        "provider_label": provider_label,
        "error": "Exceeded 429 rate-limit waits",
    }


def call_step_with_retry(
    step_name: str,
    base_prompt: str,
    expected_ticket_id: str,
    schemas: Dict[str, Any],
    provider: str = "gemini",
    model_override: Optional[str] = None,
    sleep_s: float = 0.0,
    max_retries: int = 1,
) -> Dict[str, Any]:
    """Execute one prompt step, validate JSON, and retry at most `max_retries` times."""
    current_prompt = base_prompt
    retried = False
    total_latency_ms = 0.0
    last_error = ""
    last_provider = provider

    for attempt in range(1, max_retries + 2):
        api_res = call_ai_provider(
            current_prompt, provider=provider, model_override=model_override
        )
        total_latency_ms += api_res["latency_ms"]
        last_provider = api_res["provider_label"]

        if api_res["ok"]:
            parsed, err = validate_step_json(
                api_res["text"], step_name, expected_ticket_id, schemas
            )
            if parsed is not None:
                return {
                    "ok": True,
                    "data": parsed,
                    "retried": retried,
                    "attempts": attempt,
                    "total_latency_ms": round(total_latency_ms, 1),
                    "provider_label": last_provider,
                    "error": "",
                }
            last_error = f"{step_name} schema invalid: {err}"
        else:
            last_error = f"{step_name} API failure: {api_res['error']}"

        if attempt <= max_retries:
            retried = True
            current_prompt = (
                base_prompt
                + "\n\n[RETRY CORRECTION — PREVIOUS OUTPUT INVALID]\n"
                + f"Previous attempt failed with: {last_error}\n"
                + "Return ONLY a single valid JSON object matching the exact schema."
            )
            if sleep_s > 0:
                time.sleep(sleep_s)

    return {
        "ok": False,
        "data": None,
        "retried": retried,
        "attempts": max_retries + 1,
        "total_latency_ms": round(total_latency_ms, 1),
        "provider_label": last_provider,
        "error": last_error,
    }


def run_ticket_chain(
    ticket: Dict[str, str],
    kb_text: str,
    schemas: Dict[str, Any],
    provider: str = "gemini",
    model_override: Optional[str] = None,
    sleep_s: float = 4.5,
) -> Dict[str, Any]:
    """Run the 3-step prompt chain (P1 -> P2 -> P3) with validation gates on one ticket."""
    ticket_id = ticket["ticket_id"].strip()
    clean_subject, clean_body, san_notes = sanitize_minimal_data(
        ticket.get("subject", ""), ticket.get("body", "")
    )

    any_retried = False
    total_latency_ms = 0.0
    provider_label = provider

    # Step 1: P1_classify_extract
    p1_prompt = render_prompt(
        "P1_classify_extract",
        {
            "[TICKET_ID]": ticket_id,
            "[TICKET_SUBJECT]": clean_subject,
            "[TICKET_BODY]": clean_body,
            "[KB_TEXT]": kb_text,
        },
        schema_obj=schemas["P1_classify_extract"],
    )
    p1_res = call_step_with_retry(
        "P1_classify_extract",
        p1_prompt,
        ticket_id,
        schemas,
        provider=provider,
        model_override=model_override,
        sleep_s=sleep_s,
    )
    any_retried = any_retried or p1_res["retried"]
    total_latency_ms += p1_res["total_latency_ms"]
    provider_label = p1_res["provider_label"]

    if not p1_res["ok"]:
        return {
            "ticket_id": ticket_id,
            "category": "INVALID_JSON",
            "urgency": "INVALID_JSON",
            "json_valid": False,
            "retried": any_retried,
            "reply": "",
            "flagged_promise": "UNKNOWN",
            "hallucination_note": p1_res["error"],
            "latency_ms": round(total_latency_ms, 1),
            "provider_label": provider_label,
            "sanitization_notes": san_notes,
            "error": p1_res["error"],
        }

    p1_data = p1_res["data"]
    if sleep_s > 0:
        time.sleep(sleep_s)

    # Step 2: P2_draft_reply
    p2_prompt = render_prompt(
        "P2_draft_reply",
        {
            "[TICKET_ID]": ticket_id,
            "[TICKET_SUBJECT]": clean_subject,
            "[TICKET_BODY]": clean_body,
            "[P1_OUTPUT_JSON]": json.dumps(p1_data),
            "[KB_TEXT]": kb_text,
        },
        schema_obj=schemas["P2_draft_reply"],
    )
    p2_res = call_step_with_retry(
        "P2_draft_reply",
        p2_prompt,
        ticket_id,
        schemas,
        provider=provider,
        model_override=model_override,
        sleep_s=sleep_s,
    )
    any_retried = any_retried or p2_res["retried"]
    total_latency_ms += p2_res["total_latency_ms"]

    if not p2_res["ok"]:
        return {
            "ticket_id": ticket_id,
            "category": p1_data["category"],
            "urgency": p1_data["urgency"],
            "json_valid": False,
            "retried": any_retried,
            "reply": "",
            "flagged_promise": "UNKNOWN",
            "hallucination_note": p2_res["error"],
            "latency_ms": round(total_latency_ms, 1),
            "provider_label": provider_label,
            "sanitization_notes": san_notes,
            "error": p2_res["error"],
        }

    p2_data = p2_res["data"]
    draft_reply = p2_data["draft_reply"]
    regex_hits = scan_draft_for_risky_promises(draft_reply)
    if sleep_s > 0:
        time.sleep(sleep_s)

    # Step 3: P3_quality_check
    p3_prompt = render_prompt(
        "P3_quality_check",
        {
            "[TICKET_ID]": ticket_id,
            "[TICKET_SUBJECT]": clean_subject,
            "[TICKET_BODY]": clean_body,
            "[DRAFT_REPLY]": draft_reply,
            "[KB_TEXT]": kb_text,
        },
        schema_obj=schemas["P3_quality_check"],
    )
    p3_res = call_step_with_retry(
        "P3_quality_check",
        p3_prompt,
        ticket_id,
        schemas,
        provider=provider,
        model_override=model_override,
        sleep_s=sleep_s,
    )
    any_retried = any_retried or p3_res["retried"]
    total_latency_ms += p3_res["total_latency_ms"]

    if not p3_res["ok"]:
        return {
            "ticket_id": ticket_id,
            "category": p1_data["category"],
            "urgency": p1_data["urgency"],
            "json_valid": False,
            "retried": any_retried,
            "reply": draft_reply,
            "flagged_promise": bool(regex_hits) or "UNKNOWN",
            "hallucination_note": p3_res["error"],
            "latency_ms": round(total_latency_ms, 1),
            "provider_label": provider_label,
            "sanitization_notes": san_notes,
            "error": p3_res["error"],
        }

    p3_data = p3_res["data"]
    flags = p3_data["flags"]
    any_flag_true = any(flags.values())
    flagged_promise = bool(
        p3_data["risk_promising_refund_or_policy_change"]
        or any_flag_true
        or p3_data["verdict"] == "FAIL_ESCALATE"
        or regex_hits
    )

    notes_parts: List[str] = []
    if p3_data["ungrounded_claims"]:
        notes_parts.append("ungrounded: " + " | ".join(p3_data["ungrounded_claims"]))
    if p3_data["flagged_phrases"]:
        notes_parts.append("flagged_phrases: " + " | ".join(p3_data["flagged_phrases"]))
    if regex_hits:
        notes_parts.append("regex_hits: " + ", ".join(regex_hits))
    if flagged_promise and not notes_parts:
        notes_parts.append(p3_data["check_summary"])

    return {
        "ticket_id": ticket_id,
        "category": p1_data["category"],
        "urgency": p1_data["urgency"],
        "json_valid": True,
        "retried": any_retried,
        "reply": draft_reply,
        "flagged_promise": flagged_promise,
        "hallucination_note": "; ".join(notes_parts),
        "latency_ms": round(total_latency_ms, 1),
        "provider_label": provider_label,
        "sanitization_notes": san_notes,
        "error": "",
    }
