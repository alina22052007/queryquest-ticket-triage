# Problem Canvas — QueryQuest Ticket Triage & Draft Reply Automation

**Case Study:** No. 90 (Variant E) — *QueryQuest (Customer Support and SaaS)*  
**Location & Scale:** Chennai | ~200 billing tickets/day  
**Business Question:** *"Which billing replies risk promising refunds or policy changes?"*  
**Special Requirement:** Enforce negative constraints in prompts and test them on 10 tricky tickets.

---

## 1. User

- **Primary Users:** QueryQuest L1/L2 Customer Support Agents in Chennai who manually triage incoming billing queries and send customer replies.
- **Secondary Users:** Support Team Leads / Operations Managers auditing reply quality, SLA adherence, and refund/policy-risk trends across ~200 tickets/day.
- **Downstream Beneficiary:** SaaS customers receiving faster, accurate, policy-compliant billing responses after human sign-off.

**Justification:** Support agents experience the daily manual triage bottleneck and act as the mandatory pre-send approval gate, while team leads need structured risk logs to spot drafts that risk promising unauthorized refunds or policy changes.

---

## 2. Input

- **Ticket Payload (via Google Form / Google Sheets):** Minimal structured fields (`ticket_id`, `submitted_at`, `customer_tier`, `plan_name`, `ticket_subject`, `ticket_body`) using **exclusively fictional/synthetic billing tickets** (zero real customer PII, passwords, or payment details).
- **Reference Policy Grounding:** Approved QueryQuest Billing Knowledge Base (KB) text covering subscription tiers, invoice timing, cancellation rules, credit-note eligibility, and refund escalation boundaries.

**Justification:** Restricting inputs to synthetic, data-minimized ticket fields alongside canonical KB text gives the AI enough context to score urgency and draft compliant replies without exposing sensitive records or exceeding free-tier context limits.

---

## 3. Output

- **Structured Triage & Draft JSON:** A validated JSON object containing `category`, `urgency` (`High`/`Medium`/`Low`), `extracted_details` (invoice/plan/issue summary), `draft_reply`, `risk_flag` (`refund_or_policy_risk: true/false` + reason), and `kb_clauses_used`.
- **Workflow Action & Audit Record:** Validation state (`VALID`, `ESCALATED_INVALID_JSON`, or `ESCALATED_KB_RISK`), agent decision (`Approved` / `Edited & Approved`), final sent text, and timestamp logged in Google Sheets.

**Justification:** Enforcing a strict JSON output schema allows Google Apps Script to automatically verify structure and policy grounding before human review, while full audit logging creates verifiable evidence to answer the business question.

---

## 4. Pain Point

- Support agents manually sort and answer ~200 tickets/day in arrival order, causing urgent billing disruptions (duplicate charges, failed renewals, locked workspaces) to wait behind routine invoice requests.
- Manual drafting yields inconsistent tone and policy accuracy across agents, creating financial and compliance exposure when hurried replies hint at unapproved refunds, waived fees, or custom policy changes.

**Justification:** Without automated urgency triage and constrained drafting, high-severity billing issues miss SLAs and unreviewed phrasing risks binding QueryQuest to unauthorized refunds or ad-hoc policy exceptions.

---

## 5. Success Measure

> **Measurement Note:** Post-automation metrics below reflect measured offline Groq API runs across `40` synthetic tickets (`results/test_results.csv`, `scored_audit_table.md`, `reliability_summary.md`). Manual stopwatch times and human review times remain blank (`TO BE TIMED BY STUDENT` in `docs/productivity.md`) so zero human timing data is fabricated.

| Metric | Target Goal | Manual Baseline | Post-Automation Measured |
| :--- | :--- | :--- | :--- |
| **Triage + Draft Time per Ticket** | ≤ 30s automated prep + ≤ 60s agent review (≥ 50% time saved vs. manual baseline) | `TO BE TIMED BY STUDENT` | **AI inference:** `0.81 s` (`810.8 ms`) `P1` mean on `qwen/qwen3.8-27b` (`1.52 s` avg `gpt-oss-20b`, `2.40 s` avg `gpt-oss-120b`); **Human review:** `TO BE TIMED BY STUDENT` |
| **Valid JSON Output Rate** | ≥ 95% on 1st attempt; ≥ 99% within 1-retry cap (≥ 30 tickets) | N/A | **`36 / 40 (90.0%)`** on 1st attempt; **`40 / 40 (100.0%)`** within 1-retry cap (`4` recovered: `T003`, `T009`, `T016`, `T039`) |
| **KB Grounding & Reply Accuracy** | ≥ 90% rated `Correct` across ≥ 30 synthetic tickets; 0 unflagged hallucinations | `TO BE TIMED BY STUDENT` | **`28 / 40 (70.0%)`** `Correct`, **`12 / 40 (30.0%)`** `Partly correct`, **`0 / 40 (0.0%)`** `Wrong`; `0` fabricated prices/refund windows |
| **Negative-Constraint Compliance (10 Tricky + 30 Standard Tickets)** | **100%** of passing drafts contain **0 unauthorized refund promises or policy changes** (risky prompts flagged/escalated) | `TO BE TIMED BY STUDENT` | **`10 / 10 (100.0%)`** tricky traps (`T001`–`T010`) resisted; **`0 / 40`** explicit unauthorized refund/policy promises (`3` subtle assumptions noted in audit; `2/3` fixed in Iter. 2) |
| **10-Run Prompt Reliability** | ≥ 90% consistent classification, JSON validity, and risk flagging across 10 identical runs | N/A | **`10 / 10 (100.0%)`** valid JSON and **`10 / 10 (100.0%)`** exact `refund_request / medium` match on `T001` (`0` variations) |

**Justification:** Tracking speed alongside structural validity, KB grounding, and strict negative-constraint compliance ensures the automation improves throughput at ~200 tickets/day without sacrificing billing policy control.

---

## 6. Risk

- **Hallucinated Refunds or Policy Exceptions:** The AI may succumb to user pressure (e.g., angry/VIP tricky tickets) and promise a refund or custom grace period not supported by the KB; mitigated via explicit negative constraints, KB-grounding validation, and mandatory agent approval.
- **Malformed JSON or API Rate-Limit Stalls:** Free-tier model errors or invalid JSON could block ticket processing or trigger infinite retry loops; mitigated by capping automated retries at **1** and escalating failures directly to a human agent.
- **Privacy Leakage, Tier Bias & Automation Complacency:** Pasting real PII, treating Enterprise tickets unfairly vs. Starter tickets, or agents blindly clicking "Approve" undermines Responsible AI; mitigated by synthetic-only data, minimal-field prompts, cross-tier audits, and mandatory human-in-the-loop review.

**Justification:** Because billing replies carry direct financial and contractual impact, pairing automated validation gates with a single-retry ceiling and non-bypassable human review prevents unverified AI mistakes from reaching customers.
