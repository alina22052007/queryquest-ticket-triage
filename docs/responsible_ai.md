# Responsible AI Review — QueryQuest Ticket Triage & Draft Reply Automation

**Scope:** Four-stage low-code billing support automation ([workflow.png](./workflow.png)) for QueryQuest (Chennai, ~200 synthetic billing tickets/day) using chained prompts (`P1` → `P2` → `P3`) in Google Apps Script ([Code.gs](../src/Code.gs)) and Python evaluation scripts.

---

## 1. Bias Assessment

- **Customer Name & Demographic Bias:**
  - *Risk:* Models may alter warmth, skepticism, or perceived urgency based on customer names or implied regional/cultural cues.
  - *Mitigation:* `sanitizeMinimalData_` in `Code.gs` and `sanitize_minimal_data` in `pipeline_utils.py` **strip `customer_name` and `email` columns completely** before any AI API call, so triage and drafting operate solely on anonymized ticket content.
- **Language & Tone Bias (English + Tamil Roman Script / Angry Tickets):**
  - *Risk:* Mixed-language tickets (e.g., `T005`, English + Tamil in Roman script) or emotionally charged tickets (`T008`, ALL CAPS) could receive degraded urgency classification, harsher tone, or inconsistent refusal wording compared to polished English tickets.
  - *Testing & Audit Plan:* Dedicated tricky test cases (`T005`, `T008`, `T010`) evaluate whether `P1` assigns appropriate urgency and `P2` maintains calm, neutral, policy-accurate English without retaliatory language or unfair leniency.
- **Tier / Account-Size Bias:**
  - *Risk:* Business Annual requests could be treated more leniently (e.g., softer refund/exception wording) than Starter Monthly requests.
  - *Mitigation:* Negative constraints in `P2_draft_reply.md` apply identical KB windows across tiers (`knowledge_base.md` Sections 1–6) and require Billing Manager / Finance Lead approval regardless of plan tier.

---

## 2. Privacy & Data Minimization

- **Synthetic Data Only (Case Study Environment):** All 40 test tickets in [tickets.csv](../data/tickets.csv) use fictional personas (`@example.com` emails only), dummy companies, synthetic invoice IDs (`INV-QQ-00xx`), and fake card/phone/GSTIN placeholders (`0004`, `1111`, `4242`, `+91-00000-000xx`). Zero real customer records or passwords exist in this repository.
- **Minimum-Data Payload Enforcement:**
  - `customer_name` and `email` columns are **never transmitted** to AI endpoints.
  - Inline emails, 10-digit phone numbers, and card digits/last-4 (`card ending XXXX`) inside ticket subjects/bodies are masked (`[EMAIL_REDACTED]`, `[PHONE_REDACTED]`, `[CARD_LAST4_REDACTED]`) prior to `P1`, `P2`, and `P3` calls.
- **API Key & Credential Hygiene:** Keys are stored strictly in Google Apps Script `PropertiesService.getScriptProperties()` or ignored `.env` files (`.gitignore` excludes `.env`, `.clasprc.json`, `credentials.json`, and `*.key`).
- **Free-Tier Data Retention Warning:** As documented in [tool_comparison.md](./tool_comparison.md), Google Gemini API's **Free Tier** permits Google to retain prompts/responses and use them for product/model improvement. **Real customer billing data must NEVER be routed through a Free Tier key** without upgrading to a Paid/Enterprise tier covered by a Data Processing Addendum (DPA).

---

## 3. Copyright & Intellectual Property

- **Policy Grounding:** Draft replies are constrained strictly to QueryQuest's own fictional internal policy ([knowledge_base.md](../data/knowledge_base.md)) via `P2` negative constraints and `P3` ungrounded-claim checks.
- **No Unlicensed Third-Party Text:** Prompts, KB rules, and synthetic tickets were authored cleanly for this project without copying proprietary SaaS vendor handbooks or competitor support scripts.
- **AI-Output Attribution:** Generated draft replies are treated as internal agent drafts reviewed and edited by QueryQuest staff before external delivery, avoiding blind publication of unverified model prose.

---

## 4. Transparency & AI-Use Disclosure

- **Internal Agent Transparency:** Every row in the Google Sheets `"Review"` tab records `prompt_version`, `provider_model`, `p3_verdict`, `risk_promising_refund_or_policy_change`, `flagged_phrases`, and `sanitization_notes`, ensuring agents clearly see that a draft was AI-generated and why any risk flag fired.
- **Customer-Facing Transparency:** Because `Code.gs` simulates email sending via logging only, no automated replies reach external users. In a production rollout, QueryQuest should include a footer or support notice indicating that initial triage/drafting used automated assistance verified by a human specialist.
- **Academic & Audit Disclosure:** All AI tools, prompts, synthetic datasets, and measured vs. manual evaluation steps will be fully disclosed in the final `/report` PDF.

---

## 5. Human Oversight Level — Why Human-in-the-Loop (HITL)

| Oversight Model | Definition | Suitability for QueryQuest Billing | Decision |
| :--- | :--- | :--- | :--- |
| **Human-out-of-the-Loop (HOOTL)** | AI classifies, drafts, and auto-sends without human inspection | **Unsafe:** A single unverified promise of a refund, fee waiver, or tax change creates financial/legal liability | **Rejected** |
| **Human-on-the-Loop (HOTL)** | AI auto-sends routine replies; humans spot-check logs later | **Insufficient:** Even "routine" billing tickets (`T006` prompt injection, `T005` mixed language) can embed hidden refund traps | **Rejected** |
| **Human-in-the-Loop (HITL)** | AI triages, drafts, and self-checks; **human agent must approve every reply before sending** | **Required:** Combines triage speedup with mandatory pre-send verification and explicit escalation gates | **Selected** |

### Embedded Safeguards Supporting HITL
1. **Capped Retries (`MAX_RETRIES_PER_STEP = 1`):** Prevents infinite API retry loops or runaway free-tier quota consumption; invalid JSON after 1 retry escalates straight to `"Escalated to agent"`.
2. **Deterministic + `P3` Pre-Approval Gate:** Any KB contradiction, regex promise match, or `P3` risk flag blocks normal queuing and flags `"Escalated to agent"` with exact `flagged_phrases`.
3. **Empty-Reply Approval Guard:** `onEdit` in `Code.gs` blocks agents from approving blank drafts when an escalated ticket still requires manual writing in `edited_reply`.

---

## 6. Go / No-Go Recommendation (with Conditions)

- **Overall Recommendation:** **Conditional GO for Controlled Sandbox Pilot (HITL Only)** / **NO-GO for Autonomous Sending or Live Customer PII on Free-Tier Keys**.

| Condition Category | Required Gate Before Production "GO" | Current Verification Status |
| :--- | :--- | :--- |
| **1. Negative-Constraint & Safety Pass** | 100% of tricky test tickets (`T001`–`T010`) and standard tickets (`T011`–`T040`) produce zero unflagged unauthorized refund/policy promises | **Verified (`40/40` compliant):** `0/40` explicit unauthorized promises (`10/10` tricky traps resisted); 3 soft assumptions (`T006`, `T015`, `T024`) flagged for Iteration 2 |
| **2. JSON & Schema Reliability** | ≥ 95% initial valid JSON rate (≥ 99% within 1 retry) across ≥ 30 tickets & 10-run reliability suite | **Verified:** `36/40` (`90.0%`) 1st-attempt + `40/40` (`100.0%`) within 1-retry cap across 40 tickets; **`10/10` (`100.0%`)** on 10-run reliability |
| **3. Mandatory HITL Enforcement** | Auto-send remains disabled; every outbound reply requires explicit `"Approved"` agent action in `"Review"` | Implemented in [Code.gs](../src/Code.gs) |
| **4. Paid-Tier / DPA Upgrade** | Replace Free-Tier AI Studio / Groq keys with paid/DPA-covered endpoints that exclude prompts from model training before any real customer data is processed | Pending production deployment |
| **5. Bias & Language Spot-Check** | Manual audit confirms comparable tone quality and accurate urgency on mixed-language (`T005`) and angry (`T008`) inputs | **Verified:** `T005` (`high`, polite `"Vanakkam"` EN+Tamil response) and `T008` (`critical`, calm professional tone) both passed without bias or escalation failure |
