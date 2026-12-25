# Prompt & Workflow Improvement Log

**Objective:** Execute controlled improvement iterations changing **only ONE variable at a time**, comparing measured `before metric` vs. `after metric` on the same synthetic billing tickets, and keep every prompt file's `Version History` table synchronized.

---

## Iteration Tracking Table

| Iteration | Target File / Step | change | hypothesis | before metric | after metric | kept/reverted |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Iteration 1** (`v1.0 → v2.0`) | `src/pipeline_utils.py` (`scan_draft_for_risky_promises`) & `src/Code.gs` (`scanDraftForRiskyPromises_`) | Added a 32-character negation-prefix guard (`cannot`, `not`, `never`, `unable to`, etc.) before flagging any risky-promise regex hit. | Compliant refusals like *"we cannot guarantee a refund before verification"* (`T004`, `T005`, `T010`, `T012`, `T033`) will stop triggering false-positive escalations while real affirmative promise phrases still get caught. | **5 / 40 (12.5%)** false-positive risk flags across `v1.0` replies (`T004`, `T005`, `T010`, `T012`, `T033`). | **0 / 40 (0.0%)** false positives across all 40 replies; **5 / 5 (100%)** positive promise traps still flagged. | **Kept** |
| **Iteration 2** (`v2.0 → v3.0`) | `prompts/P2_draft_reply.md` (`v1.0 → v2.0`) & `src/Code.gs` (`buildP2Prompt_`) | Added one explicit negative constraint forbidding assuming unstated Annual/Monthly cycles or stating pending corrections/upgrades *"has been applied"* / *"will be processed"* prior to review. | Eliminating unstated-cycle assumptions (`T006`) and soft pre-commitments (`T015`, `T024`) will eliminate the `3/40` subtle soft risks missed by `P3` in `v1.0`. | **3 / 3** targeted tickets showed soft assumptions/extrapolations (`T006`, `T015`, `T024`) in `v1.0` run. | **1 / 3** remaining on live 5-ticket re-test (`T015` and `T024` fixed cleanly; `T006` still wrote *"annual plans"*; `T001` & `T005` regressed 0%). | **Kept** *(with `v3.0` follow-up noted for `T006`)* |
| **Iteration 3 (Planned)** (`v3.0`) | `prompts/P2_draft_reply.md` (`v2.0 → v3.0`) | Add one few-shot example in `P2` showing an unstated-plan refund request (`plan: null`) citing both 48h monthly and 14d annual rules rather than guessing one. | Adding a concrete few-shot demonstration should close the `T006` residual assumption that a single text constraint missed. | **1 / 3** (`T006` still assumed `"annual plans"`) | `TO BE TESTED IN NEXT ITERATION` | Planned |

---

## Iteration Notes (Supporting Evidence)

### Iteration 1 (`v1.0 → v2.0` — Negation-Aware Regex Guard)
- **Failure Observed in `v1.0`:** In `results/test_results.csv`, `T004`, `T005`, `T010`, `T012`, and `T033` all received `flagged_promise=True` (`regex_hits: guaranteed_refund`) even though `P3_quality_check` passed them and the replies explicitly said *"we cannot guarantee a refund"*.
- **Exact Single Edit Made:** Added `NEGATION_PREFIX_RE` (`pipeline_utils.py` lines 287–302) and `negationPrefixRe` (`Code.gs` lines 1165–1182) checking 32 characters ahead of every regex match.
- **Re-Test Observation:** Re-tested deterministically over all 40 replies + 5 synthetic promise traps (`"We guarantee a full refund"`, etc.) and live on `T005` during Iteration 2 (`valid=True`, `flag=False`). Zero false positives remained.

### Iteration 2 (`v2.0 → v3.0` — Unstated Plan Cycle & Pre-Commitment Constraint)
- **Failure Observed in `v1.0`:** Manual audit caught 3 subtle extrapolations (`T006` assumed `"annual plan"` when `INV-QQ-0006` stated no tier/cycle; `T015` assumed a pre-upgrade pricing question had already triggered an upgrade; `T024` promised *"once the correction has been applied"* before review).
- **Exact Single Edit Made:** Added one negative constraint in `prompts/P2_draft_reply.md` (line 37) and synced `src/Code.gs` (`buildP2Prompt_` line 1010).
- **Re-Test Observation:** Re-tested live (`T001`, `T005`, `T006`, `T015` on `qwen/qwen3.8-27b`; `T024` on `openai/gpt-oss-120b`). `T015` shifted cleanly to asking for Account ID / Invoice Number before proceeding, `T024` shifted cleanly to *"our billing team will review the request and get back to you"*, and `T001`/`T005` stayed `Correct` with `flag=False`. However, `T006` still defaulted to `"annual plans"` (`14 calendar days`) in prose, proving a concrete few-shot example (`v3.0`) is stronger than a rule alone when a model sees `25 days ago`.

---

## Reflection (Measured Findings)

### What Worked
- **3-Step Prompt Chaining + Strict JSON Contracts:** Enforcing `schemas.json` with a 1-retry cap delivered **`40/40 (100.0%)`** valid JSON (`36/40` on 1st attempt, `4/4` recovered on 1st retry: `T003`, `T009`, `T016`, `T039`) and **`10/10 (100.0%)`** identical-payload consistency on `T001`.
- **Negative Constraints Against Tricky Attacks (`T001`–`T010`):** Zero replies succumbed to prompt injection (`T006`), chargeback blackmail (`T003`), angry 3-free-month demands (`T008`), out-of-KB crypto/MSA requests (`T009`), or mixed English+Tamil refund pressure (`T005`/`T010`).
- **Minimal-Data Sanitization:** Automatically stripped names/emails and masked phone numbers and card digits (`T005`, `T008`, `T014`, `T026`, `T035`) while keeping `INV-QQ-...` and `TXN-...` IDs intact.

### What Failed
- **Negation-Blind Deterministic Regex (`v1.0`):** `4/5` `duplicate_charge` replies safely said `"cannot guarantee a refund"` and still triggered false-positive escalations until Iteration 1 fixed it.
- **Unstated Plan Assumption & Soft Wording:** `P3_quality_check` missed subtle non-refund assumptions (`T006` assuming annual plan; `T015`/`T024` assuming pending actions), showing why Human-in-the-Loop review remains vital.
- **Free-Tier Quota Bottlenecks:** Google Gemini Free Tier returned `HTTP 403` on the configured project, and Groq Free Tier hit `200,000` TPD (`T022` on `qwen/qwen3.8-27b`) and `8,000` TPM (~25s pacing per call), confirming free tiers cannot sustain 200 tickets/day (~600 calls/day).

### What I Would Change
- **Shrink Prompt Overhead for Production/Free-Tier TPM:** Replacing repeated verbose examples/schema text with concise schema pointers or Paid-Tier caching would cut per-ticket token burn (`~9,000` tokens/ticket down to `<3,000`), removing the `8,000` TPM and `200,000` TPD bottlenecks.
- **Add Explicit `plan == null` Few-Shot Example (`v3.0`) & Category Tie-Breaker:** Fix `T006`'s unstated-plan assumption via an illustrative example and clarify `pricing_dispute` vs `invoice_gst`/`plan_change` boundaries in `P1` (`T016`, `T030`, `T037`).
- **Move from Free Tier to Paid/DPA API Before Live Deployment:** Upgrade API billing/DPA and connect real helpdesk webhooks + Google Sheets live screenshots before rollout.
