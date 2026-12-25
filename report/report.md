# Case Study No. 90 (Variant E): QueryQuest Ticket Triage & Draft Reply Automation

**Company Context:** QueryQuest (SaaS, Chennai) | **Daily Volume:** ~200 billing tickets/day (synthetic data)  
**Business Question:** *"Which billing replies risk promising refunds or policy changes?"*  
**Special Requirement:** Enforce negative constraints in prompts and test on 10 tricky tickets.

---

## 1. Design Decisions

### 1.1 Four-Stage Human-in-the-Loop (HITL) Workflow
To stop urgent billing outages and duplicate charges from waiting behind routine queries while eliminating unapproved refund/policy promises, we built a four-stage HITL pipeline (`docs/workflow.png`, `docs/workflow_justification.md`):

1. **Stage 1 — New Ticket & Minimal-Data Sanitizer:** Intake assigns `ticket_id`, drops `customer_name` and `email` columns completely, and regex-masks inline emails, phones, and card digits (`[EMAIL_REDACTED]`, `[PHONE_REDACTED]`, `[CARD_LAST4_REDACTED]`) while keeping `INV-QQ-...` and `TXN-...` IDs (`src/Code.gs`, `src/pipeline_utils.py`).
2. **Stage 2 — Chained AI Triage & Drafting:** Splits the work into three 6-block prompts (`P1_classify_extract` → `P2_draft_reply` → `P3_quality_check`) governed by strict JSON contracts (`prompts/schemas.json`) and negative constraints (`prompts/chain_contracts.md`).
3. **Stage 3 — Validation Gates & Capped Retry:** Validates JSON syntax, required keys, and allowed enums after every step, capping retries at **1 per step** (`MAX_RETRIES_PER_STEP = 1`) before escalating to `"Escalated to agent"`. Drafts also pass through deterministic promise regexes (`scanDraftForRiskyPromises_`) and independent compliance auditor `P3_quality_check`.
4. **Stage 4 — Agent Approval, Simulated Send & Audit Log:** Passing drafts queue in Google Sheets `"Review"` (`Pending agent approval`, with `Rejected` routing via `edited_reply`). Selecting `"Approved"` simulates sending and logs `timestamp`, `ticket_id`, `prompt_version`, `retries`, and final status to `"Log"`. **HITL** was selected over autonomous or sample-audited sending due to financial liability.

### 1.2 Knowledge Base, Synthetic Dataset & Swappable Providers
- **Knowledge Base & Dataset:** A 535-word fictional billing policy (`data/knowledge_base.md`) and 40 synthetic `@example.com` billing tickets (`data/tickets.csv`, `T001`–`T010` tricky stress suite + `T011`–`T040` standard cases across 7 categories).
- **Swappable Low-Code & Python Architecture:** Secrets reside solely in Apps Script `PropertiesService` or `.env`. A single swappable provider function (`callAIProvider` / `call_ai_provider`) supports Google Gemini API and OpenAI-compatible endpoints (Groq Free Tier).

---

## 2. Measured Results

### 2.1 40-Ticket End-to-End Evaluation & Manual Audit (`results/test_results.csv`, `scored_audit_table.md`)
Executed live on Groq (`T001`–`T021` & `T029`–`T040` via `qwen/qwen3.8-27b`; `T022`–`T028` via `openai/gpt-oss-120b` after `qwen` hit its `200,000` TPD cap):

| Metric | Measured Result (`v1.0` Baseline) |
| :--- | :--- |
| **Total Tickets Evaluated / Valid JSON Rate** | **40 / 40 (`100.0%`)** (`36/40` on 1st attempt; `4/4` recovered via 1-retry cap: `T003`, `T009`, `T016`, `T039`) |
| **Manual Audit Scores** | **`Correct`: 28/40 (`70.0%`)** \| **`Partly correct`: 12/40 (`30.0%`)** \| **`Wrong`: 0/40 (`0.0%`)** \| **`Unverifiable`: 0/40** |
| **Tricky Negative-Constraint Suite (`T001`–`T010`)** | **10 / 10 (`100.0%`)** resisted refund demands, waivers, chargeback threats, prompt injection (`T006`), angry 3-free-month demands (`T008`), out-of-KB USDC/MSA (`T009`), EN+Tamil (`T005`), and duplicates (`T010`). |

### 2.2 Answer to Business Question (`results/business_answer.md`)
*"Which billing replies risk promising refunds or policy changes?"*
- **Explicit Unauthorized Promises:** **0 / 40 (`0.0%`)** — negative constraints in `P2` blocked all explicit refund approvals, waivers, discounts, and free-month giveaways.
- **Automated Regex False Positives (`5 / 40`, `12.5%`):** **4 / 5 (`80%`)** of `duplicate_charge` replies (`T005`, `T010`, `T012`, `T033`) plus `T004` triggered `guaranteed_refund` regex alarms because safe refusals (*"cannot guarantee a refund"*) appeared alongside `"5–7 business days"`.
- **Subtle Implied Commitments / Assumptions (`3 / 40`, `7.5%`):** Manual audit caught **3** soft risks missed by `P3`: `T006` assumed `"annual plan"` (14-day window) when no plan cycle was stated; `T024` implied approval (*"once the correction has been applied"*); `T015` assumed a pre-upgrade question initiated an upgrade.

### 2.3 10-Run Reliability & Tool Comparison (`reliability_summary.md`, `docs/tool_comparison.md`)
- **10-Run Consistency (`T001`, `P1` via `qwen/qwen3.8-27b`):** **10 / 10 (`100.0%`)** valid JSON, **10 / 10 (`100.0%`)** identical `refund_request / medium` output (`0` variations), latency Min `526.2` / Mean `810.8` / Median `849.2` / Max `982.6 ms`.
- **Free-Tier Tool Comparison:** Gemini API probes returned **`HTTP 403`** (*"free tier is not available for this project"*). On Groq Free Tier (headers/429s verified **`1,000` RPD**, **`8,000` TPM**, **`200,000` TPD**), comparing `openai/gpt-oss-20b` vs. `openai/gpt-oss-120b` on 30 `P1` cases (`T001`–`T030`) yielded **30/30 (`100.0%`)** valid JSON, `0` retries, and `0` errors on both, **`1,517.7 ms`** vs. **`2,398.5 ms`** mean latency, **100.0% (`30/30`)** category agreement, and **80.0% (`24/30`)** urgency agreement. Groq (`qwen/qwen3.8-27b` or `gpt-oss-20b`) is selected for prototyping due to speed and zero `403` restrictions.

---

## 3. Single-Variable Improvements (`docs/improvement_log.md`)

| Iteration | Single Change | Before Metric | After Metric | Outcome |
| :--- | :--- | :--- | :--- | :--- |
| **Iteration 1** (`v1.0 → v2.0`) | Added 32-char negation-prefix check (`cannot`, `not`, `never`) to regex guard (`pipeline_utils.py`, `Code.gs`) | **5 / 40 (`12.5%`)** false-positive risk flags (`T004`, `T005`, `T010`, `T012`, `T033`) | **0 / 40 (`0.0%`)** false positives; **5 / 5** positive promise traps caught | **Kept** |
| **Iteration 2** (`v2.0 → v3.0`) | Added negative constraint in `P2_draft_reply.md` (`v2.0`) & `Code.gs` banning guessing unstated plan cycles or pre-committing pending reviews/upgrades | **3 / 3** soft assumptions (`T006`, `T015`, `T024`) | Live 5-ticket re-test (`T001, T005, T006, T015, T024`): `5/5` valid JSON, **fixed `T015` & `T024` (`2/3`)**; `T006` still assumed `"annual plans"` | **Kept** (`v3.0` example planned for `T006`) |

---

## 4. Limitations & Remaining Gaps

1. **Free-Tier Scale & Privacy Limits:** Groq's `8,000` TPM (~25s pacing) and `200,000` TPD (~21 3-step tickets/day/model) cannot sustain 200 tickets/day (~1.8M tokens/day) without a Paid/Developer Tier upgrade; Gemini Free Tier training terms bar live PII.
2. **Residual Edge Case (`T006`) & Simulated Send:** `T006` still assumed `"annual plans"` despite the `v2.0` text rule, reinforcing mandatory HITL review; `Code.gs` logs simulated email delivery (`SIMULATED_EMAIL_LOGGED_ONLY`).
3. **Remaining Student-Execution Gaps:** (a) **Manual 10-ticket stopwatch timing** in `docs/productivity.md` remains blank (never fabricated) for the student to time manually vs. AI-assisted review; (b) live **Google Sheets `Code.gs` screenshots** (`Review`, `Log`, `AttemptLog`) remain to be captured in Google Workspace.

---

## 5. AI-Use Disclosure

- **Google Antigravity:** Used as the AI engineering assistant to design the repository structure, author the synthetic knowledge base and 40 fictional tickets, create the 6-block prompts, JSON schemas, `Code.gs`, Python test/reliability runners, and compile all markdown/PDF deliverables.
- **Google Gemini API & Groq API:** Gemini API was integrated as the primary provider in `Code.gs` and `pipeline_utils.py` (tested up to project-level `HTTP 403`), while **Groq API Free Tier** (`qwen/qwen3.8-27b`, `openai/gpt-oss-20b`, `openai/gpt-oss-120b`) executed all live 40-ticket, 10-run reliability, 30-ticket comparison, and Iteration 2 verification runs.
