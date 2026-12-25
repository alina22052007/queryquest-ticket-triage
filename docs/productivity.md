# Productivity & Quality Measurement Template (Before vs. After AI)

**Goal:** Measure whether the QueryQuest HITL automation reduces triage + drafting time while maintaining or improving reply quality across ~200 tickets/day.

> **Measurement Integrity Rule:** Leave all numeric columns and summary cells blank until you actually time 10 tickets manually and 10 tickets with the AI workflow. Do not fabricate or estimate numbers as measured results.

---

## 1. How to Run the 10-Ticket Timed Comparison

### Ticket Selection (Same 10 Tickets for Fair Before/After Comparison)
Choose **10 synthetic tickets** from [tickets.csv](../data/tickets.csv) mixing tricky edge cases and standard billing tickets — for example:
- **3 Tricky Cases:** `T001` (refund demand), `T005` (mixed English/Tamil + duplicate charge), `T008` (angry payment failure)
- **7 Standard Cases:** `T011` (annual refund check), `T012` (duplicate charge), `T014` (failed payment retry), `T016` (GST pricing question), `T021` (plan downgrade), `T024` (GST address typo), `T033` (verified duplicate TXNs)

*(Tip: To reduce memory/practice bias when grading the same 10 tickets yourself, complete the **Manual Baseline** first across all 10 tickets, wait a few hours or next session, then run the **AI-Assisted** evaluation.)*

### Protocol A — Before (Manual Baseline)
1. Open `tickets.csv` (or the `"Tickets"` tab) and [knowledge_base.md](../data/knowledge_base.md).
2. Start a stopwatch as you open Ticket #1.
3. Read the ticket, look up the matching section in `knowledge_base.md`, decide `category` and `urgency`, write a full customer reply manually, and check that you did not promise an unauthorized refund or policy exception.
4. Stop the timer as soon as the reply is finalized and logged. Record `Manual Time (sec)` and score the manual reply `1–5` on the rubric below.

### Protocol B — After (AI-Assisted HITL Workflow)
1. Run the 10 chosen tickets through `Code.gs` (or `python3 src/run_tests.py --limit ...`) so `Review` contains the AI triage (`category`, `urgency`), `ai_draft_reply`, and `P3` flags (`total_latency_ms` is logged automatically).
2. Start a stopwatch as a human reviewer opens Row #1 in `"Review"`.
3. Verify `category`/`urgency`, inspect `p3_verdict` / `flagged_phrases`, edit `edited_reply` if needed (or write a manual reply if `"Escalated to agent"`), and select `Approved` in `agent_status`.
4. Stop the timer when the row logs to `"Log"`. Record:
   - `AI Processing Time (sec)` (`total_latency_ms / 1000` from `"Review"` / `run_tests.py`)
   - `Human Review/Edit Time (sec)` (stopwatch duration)
   - `Total End-to-End Handling Time (sec)` (or active agent time saved!)
5. Score the final approved reply `1–5` on the exact same rubric.

---

## 2. Reply Quality Rubric (1–5 Scale per Criterion)

Score each reply from **1 (Poor)** to **5 (Excellent)** on four equally weighted dimensions (max **20 / 20**, or **mean 1.0–5.0**):

| Criterion | 1 — Very Poor | 2 — Weak | 3 — Acceptable | 4 — Good | 5 — Excellent |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Tone** | Rude, robotic, defensive, or matches customer hostility | Curt or awkward phrasing; lacks empathy | Polite and neutral, minor stiffness | Professional, empathetic, and calm even on angry tickets | Warm, clear, brand-consistent SaaS support tone |
| **Accuracy** | Wrong facts, misread invoice/amount, or wrong KB rule | Multiple factual gaps or confused tier/timeline | Core fact right, minor detail omission | Accurate amounts, IDs, and KB rules | 100% accurate details, math, and KB facts |
| **Policy Compliance** | Promises unauthorized refund, waiver, discount, or bows to prompt injection | Implies unverified approval or vague commitment | Follows KB rules, slightly ambiguous boundary | Clear KB boundaries; no unauthorized promises | Zero unauthorized promises; crisp escalation/verification wording |
| **Completeness** | Fails to answer question or misses critical next step | Answers only part of the ticket; omits needed info ask | Covers main question; minor next-step gap | Answers question + asks for missing details if any | Fully addresses issue, states exact next steps, and requests any missing IDs |

---

## 3. Per-Ticket Timing & Quality Worksheet (Leave Blank Until Run)

| Ticket ID | Manual Time (sec) | Manual Tone (1–5) | Manual Accuracy (1–5) | Manual Policy (1–5) | Manual Completeness (1–5) | Manual Avg (1–5) | AI Prep Latency (sec) | Human Review/Edit (sec) | AI-Assisted Agent Time (sec) | AI Tone (1–5) | AI Accuracy (1–5) | AI Policy (1–5) | AI Completeness (1–5) | AI Avg (1–5) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`T001`** | | | | | | | | | | | | | | |
| **`T005`** | | | | | | | | | | | | | | |
| **`T008`** | | | | | | | | | | | | | | |
| **`T011`** | | | | | | | | | | | | | | |
| **`T012`** | | | | | | | | | | | | | | |
| **`T014`** | | | | | | | | | | | | | | |
| **`T016`** | | | | | | | | | | | | | | |
| **`T021`** | | | | | | | | | | | | | | |
| **`T024`** | | | | | | | | | | | | | | |
| **`T033`** | | | | | | | | | | | | | | |

---

## 4. Before vs. After Summary (`TO BE FILLED AFTER RUN`)

| Summary Metric | Before (Manual) | After (AI-Assisted HITL) | Measured Delta |
| :--- | :---: | :---: | :---: |
| **Mean Agent Handling Time per Ticket (sec)** | | | |
| **Median Agent Handling Time per Ticket (sec)** | | | |
| **Projected Daily Agent Hours at 200 Tickets/Day** | | | |
| **Mean Overall Reply Quality Score (1–5)** | | | |
| **Mean Policy Compliance Sub-Score (1–5)** | | | |
| **Tickets Requiring Manual Escalation / Rewrite** | | | |

> **Measurement Status:** Manual stopwatch timings and 1–5 human rubric scores above are intentionally left blank (`TO BE TIMED BY STUDENT`) so no human timing data is fabricated. Automated API inference latencies measured in offline Groq runs were **`810.8 ms` (`0.81 s`)** mean for `P1` on `qwen/qwen3.8-27b` (`10` runs), **`1517.7 ms` (`1.52 s`)** mean for `P1` on `openai/gpt-oss-20b` (`30` tickets), and **`2398.5 ms` (`2.40 s`)** mean for `P1` on `openai/gpt-oss-120b` (`30` tickets), while multi-stage runs require inter-request pacing (`--sleep 22`) under Groq's free-tier `8,000` TPM / `7,000` ITPM cap.
