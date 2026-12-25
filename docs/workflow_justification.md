# Workflow Justification — QueryQuest Ticket Triage & Draft Reply Automation

This document provides the stage-by-stage and human-checkpoint rationale for the four-stage automation mapped in [workflow.png](./workflow.png).

---

## Stage-by-Stage Justification

### Stage 1: New Ticket (Trigger)
- **What happens:** A newly submitted synthetic billing ticket (via Google Form / Google Sheets `On form submit` trigger) creates a unique `ticket_id` and forwards only the minimal required fields (`customer_tier`, `plan_name`, `ticket_subject`, `ticket_body`).
- **Justification:** Automating intake eliminates manual inbox sorting at ~200 tickets/day while enforcing data minimization before any prompt leaves Google Workspace.

### Stage 2: Classify & Draft (AI Step)
- **What happens:** A chained AI step classifies `category` and `urgency`, extracts structured billing details, drafts a reply anchored strictly to QueryQuest's Billing Knowledge Base, enforces negative constraints against unauthorized refund or policy promises, and outputs a JSON risk flag (`refund_or_policy_risk`).
- **Justification:** Combining structured triage with policy-constrained drafting stops urgent billing disruptions from waiting behind routine questions, standardizes reply quality across agents, and surfaces risky refund/policy requests immediately.

### Stage 3: Validate Output (Automated Gates & Capped Retry)
- **What happens:** Apps Script runs two deterministic checks:
  1. **JSON & Schema Gate:** Confirms parseable JSON and required fields. If invalid, the automation retries the AI step **at most once** with a schema error hint; if still invalid, it escalates to a human agent.
  2. **Knowledge-Base Grounding & Policy-Risk Gate:** Checks that draft claims match the KB text and do not violate negative constraints (promising refunds, fee waivers, or policy exceptions). Any contradiction or policy breach triggers immediate escalation.
- **Justification:** Capping retries at 1 prevents infinite API loops and wasted free-tier quota, while deterministic validation catches malformed outputs or ungrounded billing commitments before they reach the human approval queue.

### Stage 4: Agent Approves, Sends & Logs
- **What happens:** Once a human agent approves the reply (after optional edits), the reply is sent and the Audit Sheet logs the trigger timestamp, sanitized input reference, raw AI JSON, validation check outcome, escalation status, and final agent action.
- **Justification:** Logging every stage creates an end-to-end audit trail for measuring SLA gains, tracking hallucinations, and answering the case study business question (*"Which billing replies risk promising refunds or policy changes?"*).

---

## Human Checkpoint Justification

### Oversight Model: Human-in-the-Loop (HITL)
QueryQuest uses **Human-in-the-Loop (HITL)** rather than Human-on-the-Loop or Human-out-of-the-Loop because billing communications can create binding financial obligations (refunds, credits, subscription exceptions) and errors directly harm customer trust.

| Human Checkpoint | Symbol in `workflow.png` | Why Required |
| :--- | :--- | :--- |
| **1. Escalation: Invalid JSON After 1 Retry** | Hexagon (`EscalateJSON`) | Prevents broken/unparseable AI responses from silently dropping a customer ticket or triggering runaway retry costs; hands clean ownership to an agent for manual triage. |
| **2. Escalation: KB Contradiction / Refund or Policy Risk** | Hexagon (`EscalateKB`) | Ensures any draft that contradicts the Billing KB or risks promising an unauthorized refund/policy change is intercepted for specialist review instead of risking policy leakage. |
| **3. Pre-Send Agent Approval** | Hexagon (`AgentReview`) | Guarantees no AI-generated text is ever sent externally without a human agent confirming urgency, factual accuracy against the customer record, and appropriate empathy/tone. |
| **4. Reject → Edit / Redraft Loop** | Process + Return to `AgentReview` | Empowers agents to correct nuance, add verified account specifics, or rewrite rejected drafts while still requiring final sign-off before the send-and-log step executes. |
