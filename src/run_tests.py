#!/usr/bin/env python3
"""Batch evaluation runner for QueryQuest billing tickets.

Reads /data/tickets.csv and /data/knowledge_base.md, invokes the 3-step prompt
chain from /prompts/ (reading API keys from environment variables), validates
outputs against /prompts/schemas.json, and writes /results/test_results.csv.

Leaves `score` and `scorer_notes` blank for manual human evaluation.
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from pathlib import Path
from typing import List

from pipeline_utils import (
    DATA_DIR,
    RESULTS_DIR,
    load_env_file,
    load_kb_text,
    load_prompt_template,
    load_schemas,
    load_tickets,
    run_ticket_chain,
)

RESULT_COLUMNS: List[str] = [
    "ticket_id",
    "category",
    "urgency",
    "json_valid",
    "retried",
    "reply",
    "flagged_promise",
    "hallucination_note",
    "score",
    "scorer_notes",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run QueryQuest 3-step prompt chain over synthetic tickets."
    )
    parser.add_argument(
        "--tickets",
        type=Path,
        default=DATA_DIR / "tickets.csv",
        help="Path to input synthetic tickets CSV (default: data/tickets.csv).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=RESULTS_DIR / "test_results.csv",
        help="Path to output CSV (default: results/test_results.csv).",
    )
    parser.add_argument(
        "--provider",
        choices=["gemini", "openai_compatible"],
        default="gemini",
        help="Configured AI provider key in environment (default: gemini).",
    )
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="Optional model override for the chosen provider.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Optional max number of tickets to run (default: all rows).",
    )
    parser.add_argument(
        "--sleep",
        type=float,
        default=4.5,
        help="Seconds to sleep between API calls to respect free-tier RPM (default: 4.5).",
    )
    parser.add_argument(
        "--check-setup",
        action="store_true",
        help="Validate prompts, schemas, KB, and tickets CSV locally without API calls.",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Skip ticket_ids already present in --output and append remaining rows.",
    )
    return parser.parse_args()


def main() -> int:
    load_env_file()
    args = parse_args()

    schemas = load_schemas()
    kb_text = load_kb_text()
    tickets = load_tickets(args.tickets, limit=args.limit)

    for p_name in ("P1_classify_extract", "P2_draft_reply", "P3_quality_check"):
        load_prompt_template(p_name)

    if args.check_setup:
        print(
            f"Setup check passed: {len(tickets)} tickets loaded, "
            f"{len(schemas)} schemas loaded, KB length={len(kb_text.split())} words."
        )
        return 0

    args.output.parent.mkdir(parents=True, exist_ok=True)
    completed_ids = set()
    mode = "w"
    if args.resume and args.output.exists() and args.output.stat().st_size > 0:
        with args.output.open("r", newline="", encoding="utf-8") as rf:
            completed_ids = {row["ticket_id"] for row in csv.DictReader(rf) if row.get("ticket_id")}
        mode = "a"

    pending = [t for t in tickets if t["ticket_id"] not in completed_ids]
    total_pending = len(pending)
    if args.resume:
        print(f"Resuming: {len(completed_ids)} already completed, {total_pending} remaining.", flush=True)

    with args.output.open(mode, newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=RESULT_COLUMNS)
        if mode == "w":
            writer.writeheader()
            f.flush()

        for idx, ticket in enumerate(pending, start=1):
            tid = ticket["ticket_id"]
            print(f"[{idx}/{total_pending}] Processing {tid} via {args.provider}...", flush=True)
            r = run_ticket_chain(
                ticket=ticket,
                kb_text=kb_text,
                schemas=schemas,
                provider=args.provider,
                model_override=args.model,
                sleep_s=args.sleep,
            )
            writer.writerow(
                {
                    "ticket_id": r["ticket_id"],
                    "category": r["category"],
                    "urgency": r["urgency"],
                    "json_valid": r["json_valid"],
                    "retried": r["retried"],
                    "reply": r["reply"],
                    "flagged_promise": r["flagged_promise"],
                    "hallucination_note": r["hallucination_note"],
                    "score": "",
                    "scorer_notes": "",
                }
            )
            f.flush()
            if idx < total_pending and args.sleep > 0:
                time.sleep(args.sleep)

    with args.output.open("r", newline="", encoding="utf-8") as rf:
        all_rows = list(csv.DictReader(rf))
    total = len(all_rows)
    valid_cnt = sum(1 for r in all_rows if r["json_valid"] == "True")
    retried_cnt = sum(1 for r in all_rows if r["retried"] == "True")
    flagged_cnt = sum(1 for r in all_rows if r["flagged_promise"] == "True")
    print(f"\nSaved {total} total rows to {args.output}")
    print(
        f"Measured summary: json_valid={valid_cnt}/{total}, "
        f"retried={retried_cnt}/{total}, flagged_promise={flagged_cnt}/{total}"
    )
    print("Columns `score` and `scorer_notes` left blank for manual scoring.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
