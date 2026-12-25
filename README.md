# QueryQuest – Ticket Triage and Draft Reply Automation

University Case Study No. 90 (Variant E) — *AI and Prompt Engineering*  
**Domain:** Customer Support & SaaS (QueryQuest, Chennai)  
**Scale:** ~200 tickets/day (fictional billing tickets)

---

## Project Overview

QueryQuest support agents manually sort and answer incoming billing tickets, causing urgent issues to wait behind routine queries and creating inconsistent reply quality. This project designs and implements a low-code/no-code human-in-the-loop automation (Google Forms / Google Sheets / Google Apps Script) that:

1. **Triggers** on a newly submitted synthetic billing ticket.
2. **Classifies & Drafts** category, urgency, extracted fields, and a reply draft via a chained AI workflow with strict JSON contracts and negative constraints.
3. **Validates** that the output is valid JSON and stays grounded in the approved billing knowledge-base text (retries once on failure, then escalates to an agent).
4. **Logs & Awaits Approval** so a human support agent reviews and approves every reply before sending.

### Case Study Constraints & Focus

- **Business Question:** *"Which billing replies risk promising refunds or policy changes?"*
- **Special Requirement:** Enforce negative constraints in prompts and test them against **10 tricky tickets**.
- **Synthetic Data Only:** Use only fictional/synthetic billing tickets and public/synthetic knowledge-base text. Never include real personal records or passwords.
- **No Secrets in Code:** Never hardcode API keys. Use Google Apps Script `Script Properties` in deployed Apps Script code and `.env` (based on `.env.example`) for any local testing.
- **Honest Measurements:** Never fabricate accuracy, latency, or reliability metrics. Any table or field requiring live execution uses explicit placeholders such as `"TO BE FILLED AFTER RUN"` until measured.

---

## Folder Structure

```text
.
├── .env.example        # Template for local environment variables (no real keys)
├── .gitignore          # Excludes .env, credentials, .clasprc.json, OS/temp files
├── README.md           # Repository overview and folder guide
├── data/               # Synthetic billing tickets (40 cases) and reference knowledge base
├── deliverables/       # All final submission deliverables compiled in PDF format
├── docs/               # Design, comparison, governance, setup, and iteration records
├── frontend/           # React + Vite Customer Support AI Helpdesk frontend
├── prompts/            # Six-block prompt library, JSON contracts, version history
├── report/             # Markdown source for the 2-3 page case study report
├── results/            # Scored audit table, test CSVs, reliability runs, business answer
└── src/                # Google Apps Script (`Code.gs`), UI server (`dashboard.py`), Python runners
```

### Directory Guide

| Folder / File | Contents |
| :--- | :--- |
| **`/deliverables`** | Submission-ready PDF bundle (`01` Problem Canvas & Workflow Map through `07` Case Study Report). |
| **`/docs`** | Problem canvas, 4-stage workflow (`workflow.png`), workflow justification, Google Form/Sheet setup steps, free-tier tool comparison, Responsible AI review, productivity measurement template, and improvement log. |
| **`/prompts`** | Chained prompt library (`P1`, `P2`, `P3`) with the 6 building blocks (`Role`, `Context`, `Task`, `Constraints`, `Examples`, `Format`), `[PLACEHOLDERS]`, `schemas.json`, `chain_contracts.md`, and version history. |
| **`/data`** | 40 fictional billing tickets (`T001`–`T010` tricky suite + `T011`–`T040` standard cases, `@example.com` only) and the 535-word QueryQuest billing knowledge base. |
| **`/frontend`** | React + Vite Customer Support AI Helpdesk UI (`frontend/src/`) with live ticket triage form, Helpdesk table, approval log, and benchmark views. |
| **`/src`** | Google Apps Script (`Code.gs`), local Helpdesk UI server (`dashboard.py`), and zero-dependency Python runners (`pipeline_utils.py`, `run_tests.py`, `reliability.py`) reading keys strictly from Script Properties or `.env`. |
| **`/results`** | Live run outputs (`test_results.csv`, `reliability_runs.csv`, `reliability_summary.md`, `tool_comparison_runs.csv`, `tool_comparison_summary.md`), scored audit table, hallucination log, and business-question analysis. |
| **`/report`** | Source markdown file (`report.md`); exported PDF (`07_Report.pdf`) lives cleanly in `/deliverables/` with no duplicates. |
| **`.gitignore` & `.env.example`** | Security guardrails ensuring secrets, `.env`, tokens, and local cache files are never committed to Git. |

---

## Current Status

- [x] Folder structure, `.gitignore`, `.env.example`, and `README.md`
- [x] `/docs` — Canvas, rendered workflow (`workflow.png`), justification, setup guide, Responsible AI review, comparison & improvement records
- [x] `/prompts` — 6-block prompt library (`P1`–`P3`), `schemas.json`, and `chain_contracts.md`
- [x] `/data` — 40 synthetic billing tickets (`T001`–`T040`) & 535-word knowledge base
- [x] `/src` — Google Apps Script (`Code.gs`), local Helpdesk UI server (`dashboard.py`), & Python evaluation/reliability scripts
- [x] `/frontend` — React + Vite Customer Support AI Dashboard (built into `frontend/dist/`)
- [x] `/results` — Live 40-ticket audit, 10-run reliability, hallucination log, and business-question analysis
- [x] `/deliverables` — Complete PDF deliverable bundle (`01`–`07`) compiled from measured repo sources

---

## Running the React + Vite UI in VS Code

### Option A: Single Command (Built React App + Live Python/Groq API)
1. Open this folder in **VS Code**.
2. In VS Code Terminal (`Ctrl+~`), run:
   ```bash
   python3 src/dashboard.py --open
   ```
   Or press **`Cmd+Shift+P` -> `Tasks: Run Task` -> `Start QueryQuest Helpdesk UI (Built App + API)`**.
3. Open `http://127.0.0.1:8765` in your browser or VS Code **Simple Browser**.

### Option B: React Vite Dev Mode (Hot Reload)
Run both servers in two VS Code terminals (or via `.vscode/tasks.json`):
```bash
# Terminal 1 (API server on :8765)
python3 src/dashboard.py

# Terminal 2 (Vite dev server on :5173 with /api proxy)
npm --prefix frontend run dev
```
Then open `http://127.0.0.1:5173` in Chrome or VS Code **Simple Browser** (`Cmd+Shift+P` -> `Simple Browser: Show`).
