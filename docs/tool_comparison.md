# Free-Tier AI Tool Comparison — QueryQuest

**Case Study Requirement:** Compare two free-tier AI options on the **same test inputs** (`T001`–`T030` via `python3 src/reliability.py --run-tools-compare` or swapped `AI_PROVIDER` in `src/Code.gs`), noting usage limits, accuracy, context window, speed & cost, privacy, and integration, then justify the final choice.

---

## 1. Platform Specs & Observed Free-Tier Limits

| Criterion | Tool 1: Google Gemini API (Free Tier) | Tool 2: Groq API (Free Tier) |
| :--- | :--- | :--- |
| **Provider / Tested Model IDs** | `gemini-3.5-flash-lite` *(plus `gemini-2.5-flash`, `gemini-2.5-flash-lite`, `gemini-flash-latest`, `gemma-4-31b-it` probed on `v1beta/models`)* | Active models verified via `/v1/models`: `qwen/qwen3.8-27b`, `openai/gpt-oss-20b`, `openai/gpt-oss-120b` *(note: `llama-3.3-70b-versatile` returned `404` on current endpoint)* |
| **Usage Limits (RPM / RPD / TPM / TPD)** | Evaluated simultaneously on **RPM**, **TPM**, and **RPD** (resets midnight PT); exact per-model free caps vary by project/tier — **`VERIFY`** in [Google AI Studio Rate Limits](https://ai.google.dev/gemini-api/docs/rate-limits).<br>**Live Test Result:** Configured project returned `HTTP 403` (*"The Gemini API free tier is not available for this project"*). | **Measured live from Groq HTTP headers & 429/413 responses:** **`1,000` RPD**, **`8,000` TPM** (`7,000` ITPM on `qwen/qwen3.8-27b`), and **`200,000` TPD** per model.<br>Source: [Groq Rate Limits Docs](https://console.groq.com/docs/rate-limits) |
| **Context Window** | Model-dependent — **`VERIFY`** exact token cap in [Gemini API Models](https://ai.google.dev/gemini-api/docs/models). | **131,072 tokens** for `openai/gpt-oss-20b` and `openai/gpt-oss-120b` (`VERIFY` `qwen/qwen3.8-27b` in console).<br>Source: [Groq Supported Models](https://console.groq.com/docs/models) |
| **Speed and Cost** | **$0** Free Tier (unavailable on tested project; latency unmeasured due to `403`). | **$0** Free Tier (no credit card). Measured latency below: `1.52s` avg (`gpt-oss-20b`) vs `2.40s` avg (`gpt-oss-120b`). |
| **Privacy & Data Handling** | On **Free Tier**, Google may retain API prompts/responses and use them (including human review) to improve Google products/models; Paid Tier disables training use.<br>Source: [Gemini API Terms](https://ai.google.dev/gemini-api/terms) | API inputs/outputs are governed as Customer Data under Groq Services Agreement / DPA; **`VERIFY`** exact Free Tier retention settings in console before non-synthetic traffic.<br>Source: [Groq Privacy Policy](https://groq.com/privacy-policy/) |
| **Integration (Low-Code & Python)** | REST `POST /v1beta/models/{model}:generateContent` with `x-goog-api-key` + `responseMimeType: "application/json"` (`AI_PROVIDER=GEMINI` in `Code.gs`). | OpenAI-compatible REST `POST /openai/v1/chat/completions` with `Authorization: Bearer` + `response_format: {type: "json_object"}` (`AI_PROVIDER=OPENAI_COMPATIBLE` in `Code.gs`). |

---

## 2. Measured Benchmark Results (Same 30 Tickets: `T001`–`T030`)

Because the configured Gemini Free Tier project returned `HTTP 403` across all probed Gemini models, the live 30-ticket side-by-side benchmark (`results/tool_comparison_runs.csv` & `results/tool_comparison_summary.md`, `scope=p1`) was executed comparing **two distinct Groq Free Tier model families** (`openai/gpt-oss-20b` vs. `openai/gpt-oss-120b`), alongside the full 40-ticket chain run led by `qwen/qwen3.8-27b`.

| Metric | Google Gemini (Free Tier) | Groq: `openai/gpt-oss-20b` (`P1`, 30 Tickets) | Groq: `openai/gpt-oss-120b` (`P1`, 30 Tickets) |
| :--- | :--- | :--- | :--- |
| **Exact Model Tested** | `gemini-3.5-flash-lite` *(probed)* | `secondary:openai/gpt-oss-20b` | `secondary:openai/gpt-oss-120b` |
| **Observed Free-Tier Caps** | Blocked (`HTTP 403`) | `1,000` RPD / `8,000` TPM *(per headers)* | `1,000` RPD / `8,000` TPM *(per headers)* |
| **Tickets Tested** | `0 / 30` *(smoke probe failed `403`)* | **30 / 30** (`T001`–`T030`) | **30 / 30** (`T001`–`T030`) |
| **Valid JSON Rate (%)** | N/A (`403`) | **30 / 30 (100.0%)** | **30 / 30 (100.0%)** |
| **Retries Triggered (Count)** | N/A | **0** | **0** |
| **Errors Observed** | `HTTP 403` (*Free tier not available for this project*) | **0** *(after 22s pacing + `429` waits)* | **0** *(after 22s pacing + `429` waits)* |
| **Avg Latency (ms)** | N/A | **1,517.7 ms** | **2,398.5 ms** |
| **Median Latency (ms)** | N/A | **1,472.2 ms** | **2,329.8 ms** |
| **P95 Latency (ms)** | N/A | **2,083.8 ms** | **3,089.5 ms** |
| **Cross-Model Agreement (`20b` vs. `120b`)** | N/A | **Category:** `30/30` (**100.0%**) | **Urgency:** `24/30` (**80.0%**) *(diffs on `T001, T004, T009, T014, T015, T019`)* |

*(Reference full-chain 40-ticket run: `qwen/qwen3.8-27b` completed `T001`–`T021` & `T029`–`T040` and `openai/gpt-oss-120b` completed `T022`–`T028` with **40/40 [100.0%] valid JSON**, **4 retries**, **28 Correct / 12 Partly correct / 0 Wrong**, and **10/10 [100.0%] 10-run reliability** on `T001` at `810.8 ms` mean latency.)*

---

## 3. Final Choice and Justification

- **Final Recommended Tool for Sandbox Prototype:** **Groq API Free Tier** — using **`qwen/qwen3.8-27b`** (fastest non-reasoning JSON output at `810.8 ms` mean latency on `P1` and fewer completion tokens) or **`openai/gpt-oss-20b`** (`1,517.7 ms` avg latency, `100%` valid JSON with `0` retries across 30 tickets). *(Note: `openai/gpt-oss-120b` matched `100%` category and `100%` valid JSON at `2,398.5 ms` avg latency, ~58% slower than `20b`.)*
- **Accuracy & JSON Reliability Evidence:** Both `openai/gpt-oss-20b` and `openai/gpt-oss-120b` achieved **30/30 (`100.0%`)** schema-valid JSON on first attempt (`0` retries, `0` errors) and **100% (`30/30`)** category agreement. On urgency, `20b` and `120b` agreed on `24/30` (`80.0%`), with `120b` scoring `T014` (`Day 3 payment failure`) `high` vs `20b`'s `medium`, while `20b` scored `T001` & `T004` `high` vs `120b`'s `medium`.
- **Speed & Scale Fit (~200 tickets/day ≈ 600 AI calls/day ≈ 1.8M tokens/day for 3-step chain):** Although `1,000` RPD handles 600 calls/day, Groq Free Tier's **`8,000` TPM** (~25s pacing per call) and **`200,000` TPD** ceiling (~21 full 3-step tickets/day per model) **cannot handle 200 tickets/day in production**. Free-tier usage is sufficient only for testing/demo; production requires upgrading to a Paid/Developer Tier (Groq Dev Tier or Gemini Paid Tier with billing/DPA enabled).
- **Privacy & Governance Fit:** Google Gemini's Free Tier permits training/human review on inputs, and Groq's Free Tier has strict daily token limits; therefore, **synthetic-only tickets** must remain enforced during prototyping and a **Paid/DPA-backed tier** is mandatory before live customer data.
- **Integration & Cost Trade-Off:** Both providers work cleanly through a single swappable `callAIProvider` / `call_ai_provider` function (`$0` prototype cost). Gemini Free Tier was blocked on the university/test project with `HTTP 403`, making Groq the working free-tier choice for live evaluation, while keeping `GEMINI` ready in `Code.gs` if an eligible personal `@gmail.com` or paid GCP project is linked later.
