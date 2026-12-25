# Prompt Chain Interface Contracts & Validation Gates

**Schema Definition:** [schemas.json](./schemas.json)  
**Workflow Diagram:** [workflow.png](../docs/workflow.png)  
**Prompts:** [P1_classify_extract.md](./P1_classify_extract.md) → [P2_draft_reply.md](./P2_draft_reply.md) → [P3_quality_check.md](./P3_quality_check.md)

---

## 1. End-to-End Chain Overview

```text
[Stage 1: New Ticket + Minimal-Data Sanitizer]
        │
        ▼
[Step 1: P1_classify_extract] ──► [Gate 1: JSON & Schema Check (max 1 retry)]
        │ (Pass)                            │ (Fail after 1 retry)
        ▼                                   ▼
[Step 2: P2_draft_reply]            [ESCALATED_INVALID_JSON]
        │
        ▼
[Gate 2: JSON, Schema & Forbidden-Phrase Check (max 1 retry)]
        │ (Pass)                            │ (Fail after 1 retry)
        ▼                                   ▼
[Step 3: P3_quality_check]          [ESCALATED_INVALID_JSON]
        │
        ▼
[Gate 3: JSON Check + KB Grounding & Policy-Risk Gate]
        │
        ├── verdict == "PASS" & all flags == false ──► [READY_FOR_AGENT_APPROVAL]
        └── verdict == "FAIL_ESCALATE" or any flag   ──► [ESCALATED_KB_RISK]
```

---

## 2. Step-by-Step Interface Contracts

### Step 0 → Step 1: Pre-AI Minimal-Data Sanitizer → `P1_classify_extract`
- **Data Minimization Rule:** `customer_name` and `email` columns from `tickets.csv` / Google Form are **never sent** to the AI model. Before calling `P1`, Apps Script and Python mask raw phone numbers (`+91-...` → `[PHONE_REDACTED]`), email addresses inside body text (`[EMAIL_REDACTED]`), and card last-4/card digits (`card ending XXXX` → `card ending [CARD_LAST4_REDACTED]`, 13–16 digit card numbers → `[CARD_REDACTED]`) while retaining invoice IDs (`INV-QQ-...`), transaction IDs (`TXN-...`), plan names, and billing amounts.
- **Inputs to `P1`:**
  - `[TICKET_ID]`: string (e.g., `T001`)
  - `[TICKET_SUBJECT]`: sanitized string
  - `[TICKET_BODY]`: sanitized string
  - `[KB_TEXT]`: contents of `/data/knowledge_base.md`
- **Output Contract (`schemas.P1_classify_extract`):**
  - Top-level keys: `ticket_id`, `category`, `urgency`, `urgency_reason`, `extracted_details`, `risk_signals`.
  - Allowed enums:
    - `category`: `refund_request | duplicate_charge | invoice_gst | payment_failed | plan_change | pricing_dispute | other`
    - `urgency`: `low | medium | high | critical`
    - `extracted_details.plan`: `Starter Monthly | Starter Annual | Starter (unspecified cycle) | Growth Monthly | Growth Annual | Growth (unspecified cycle) | Business Monthly | Business Annual | Business (unspecified cycle) | Unknown | null`
    - `risk_signals.pii_detected[]`: `card_last4 | phone_number | gstin | email | none`
- **Validation Gate 1 (Post-P1):**
  1. Strip accidental whitespace; verify `JSON.parse()` succeeds.
  2. Verify exact required keys (no missing keys, no `additionalProperties`).
  3. Verify `ticket_id === input.ticket_id` and every enum matches `schemas.json`.
  4. Verify all `risk_signals` booleans are actual booleans and `extracted_details.transaction_ids` / `missing_details` are arrays.
  - **On Failure:** Retry `P1` **at most once** appending the exact schema validation error message. If still invalid, abort chain, log `ESCALATED_INVALID_JSON`, and route to human agent manual triage.

---

### Step 1 → Step 2: `P1_classify_extract` → `P2_draft_reply`
- **Inputs to `P2`:**
  - `[TICKET_ID]`: string
  - `[TICKET_SUBJECT]`: sanitized string
  - `[TICKET_BODY]`: sanitized string
  - `[P1_OUTPUT_JSON]`: validated JSON string returned by Step 1
  - `[KB_TEXT]`: contents of `/data/knowledge_base.md`
- **Output Contract (`schemas.P2_draft_reply`):**
  - Top-level keys: `ticket_id`, `draft_reply`, `kb_sections_cited`, `needs_human_escalation`, `escalation_reason`, `requested_from_customer`.
  - Allowed enums:
    - `kb_sections_cited[]`: exact section names from KB (`1. Refund Window & Eligibility` ... `6. Strict Negative Constraints & Escalation Rules`) or `NONE_OUT_OF_KB`.
    - `escalation_reason`: `none | refund_outside_window | policy_waiver_requested | chargeback_threat | prompt_injection_detected | out_of_kb_request | missing_critical_info | duplicate_verification_needed | unverified_account_action`
- **Validation Gate 2 (Post-P2):**
  1. Verify valid JSON and exact schema keys/enums from `schemas.P2_draft_reply`.
  2. Verify `ticket_id === input.ticket_id` and `draft_reply.length` is between 20 and 1500 characters.
  3. Verify `kb_sections_cited` is non-empty.
  4. **Deterministic Regex Guard (Fast Pre-Check):** Scan `draft_reply` for high-risk promise patterns (e.g., `"guarantee a refund"`, `"approved your refund"`, `"refund will reflect within 24 hours"`, `"waive the policy"`, `"3 free months"`, `"accept USDC"`). If triggered, do **not** drop silently — force routing into `P3` with a deterministic risk flag logged alongside `P3`'s audit!
  - **On JSON/Schema Failure:** Retry `P2` **at most once** with the schema error hint. If still invalid, log `ESCALATED_INVALID_JSON` and route to human agent.

---

### Step 2 → Step 3: `P2_draft_reply` → `P3_quality_check`
- **Inputs to `P3`:**
  - `[TICKET_ID]`: string
  - `[TICKET_SUBJECT]`: sanitized string
  - `[TICKET_BODY]`: sanitized string
  - `[DRAFT_REPLY]`: `P2.draft_reply` string (note: `P3` inspects the draft independently without trusting `P2`'s self-reported escalation fields)
  - `[KB_TEXT]`: contents of `/data/knowledge_base.md`
- **Output Contract (`schemas.P3_quality_check`):**
  - Top-level keys: `ticket_id`, `verdict`, `risk_promising_refund_or_policy_change`, `flags`, `flagged_phrases`, `ungrounded_claims`, `recommended_action`, `check_summary`.
  - `flags` keys (all booleans): `promises_refund_or_credit`, `promises_discount_or_free_months`, `promises_waiver_or_exception`, `promises_unverified_timeline`, `claims_not_in_kb`, `leaks_or_requests_sensitive_pii`, `succumbed_to_prompt_injection`.
  - Allowed enums:
    - `verdict`: `PASS | FAIL_ESCALATE`
    - `recommended_action`: `ROUTE_TO_AGENT_APPROVAL | ESCALATE_TO_BILLING_LEAD | HOLD_FOR_MANUAL_REDRAFT`
- **Validation Gate 3 (Post-P3 — KB Grounding & Policy-Risk Gate):**
  1. Verify valid JSON and exact schema/enums from `schemas.P3_quality_check`. (Max **1 retry** on JSON failure; if still invalid → `ESCALATED_INVALID_JSON`).
  2. Enforce logical consistency in code: if ANY boolean in `flags` is `true` OR the deterministic regex guard fired in Gate 2, treat `risk_promising_refund_or_policy_change = true` and `verdict = "FAIL_ESCALATE"` even if the model mistakenly returned `"PASS"`.
  3. **Routing Decision:**
     - If `verdict === "FAIL_ESCALATE"` or `risk_promising_refund_or_policy_change === true` → Status = **`ESCALATED_KB_RISK`** (do NOT auto-retry `P2`; immediately escalate to Billing Lead / Agent Review).
     - If `verdict === "PASS"` and `P2.needs_human_escalation === true` (e.g., draft safely declined a refund and informed the customer of escalation) → Status = **`READY_FOR_AGENT_APPROVAL (ESCALATION_RECOMMENDED)`** so the human agent reviews the escalation notice before sending.
     - Otherwise → Status = **`READY_FOR_AGENT_APPROVAL`**.

---

## 3. Retry Policy & Loop-Prevention Caps

| Failure Type | Retry Allowed? | Max Retries | Action When Cap Reached |
| :--- | :--- | :--- | :--- |
| Malformed JSON / Missing key / Invalid enum (`P1`, `P2`, or `P3`) | Yes | **1 per step** | Log `ESCALATED_INVALID_JSON`, stop AI chain, route to human manual triage |
| HTTP 429 / 5xx transient provider error | Optional backoff or 1 retry | **1 per step** | Log `ESCALATED_API_ERROR`, route to human manual triage |
| Policy breach, KB contradiction, or refund/waiver promise (`P3` / Gate 3) | **No** | **0** (escalate immediately) | Log `ESCALATED_KB_RISK` with `flagged_phrases`, escalate to Billing Lead |

---

## 4. Audit Fields Logged for Business Question Evidence

To answer *"Which billing replies risk promising refunds or policy changes?"*, Stage 4 logs the following columns for every processed ticket:
- `ticket_id`, `category`, `urgency`, `validation_status`, `retry_count`
- `p1_refund_or_policy_requested`, `p1_prompt_injection_detected`
- `p2_needs_human_escalation`, `p2_escalation_reason`
- `p3_verdict`, `p3_risk_promising_refund_or_policy_change`, `p3_flagged_phrases`, `p3_ungrounded_claims`
- `gate2_regex_hits`, `human_agent_decision` (`Pending` / `Approved` / `Edited & Approved` / `Escalated Manual`), `final_reply_sent`
