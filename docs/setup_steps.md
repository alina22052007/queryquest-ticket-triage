# Setup Guide — Google Forms, Sheets & Apps Script Automation

> **Status Note:** This setup guide documents how to deploy and run `/src/Code.gs`. **Nothing has been executed in Google Workspace yet**—once you follow these steps and run the pipeline on the synthetic tickets, record the observed results in `/results`.

---

## Step 1: Create the Google Form (Synthetic Intake Trigger)

1. Go to [Google Forms](https://forms.google.com) and click **Blank form**.
2. Title the form: `QueryQuest Synthetic Billing Ticket Intake (Demo)`.
3. Add the following **Short answer / Paragraph** questions (leave all inputs strictly fictional/synthetic—never enter real customer records):
   - **Question 1:** `ticket_id` *(Short answer, optional — e.g., `FORM-001`; auto-generated if left blank)*
   - **Question 2:** `customer_name` *(Short answer — synthetic name only)*
   - **Question 3:** `email` *(Short answer — `@example.com` only)*
   - **Question 4:** `subject` *(Short answer, Required)*
   - **Question 5:** `body` *(Paragraph, Required)*
4. Click the **Responses** tab at the top of the Form → click **Link to Sheets** → select **Create a new spreadsheet** → name it `QueryQuest_Ticket_Automation` → click **Create**.
5. Google Sheets opens automatically with a linked response tab (typically named `Form Responses 1`).

---

## Step 2: Paste `Code.gs` and Initialize Sheet Tabs & Columns

1. In the open Google Sheet, click **Extensions → Apps Script** in the top menu.
2. In the Apps Script editor, delete any starter `myFunction()` inside `Code.gs`.
3. Open [Code.gs](../src/Code.gs) from this repo, copy the entire file, paste it into `Code.gs`, and click the **Save** icon (or press `Cmd+S` / `Ctrl+S`).
4. Reload your Google Sheet browser tab (`Cmd+R` / `F5`). After ~3–5 seconds, a custom menu **`QueryQuest Automation`** appears in the top Sheet toolbar.
5. Click **`QueryQuest Automation` → `Setup Sheets & Headers`** (grant script permission when prompted—see Step 5 for first-time Google verification screen).
   - This automatically creates the 5 tabs below with frozen bold headers and the `Review` status dropdown.

### Tab & Column Reference (for manual verification or viva inspection)

| Tab Name | Exact Columns (Row 1 Headers) |
| :--- | :--- |
| **`Tickets`** | `ticket_id`, `customer_name`, `email`, `subject`, `body`, `planted_trap` |
| **`KnowledgeBase`** | `kb_text` *(paste the full text of `/data/knowledge_base.md` into cell `A2`)* |
| **`Review`** | `processed_at`, `ticket_id`, `prompt_version`, `provider_model`, `category`, `urgency`, `urgency_reason`, `extracted_details_json`, `ai_draft_reply`, `edited_reply`, `p3_verdict`, `risk_promising_refund_or_policy_change`, `flagged_phrases`, `ungrounded_claims`, `gate2_regex_hits`, `sanitization_notes`, `retries_total`, `total_latency_ms`, `validation_status`, `agent_status`, `agent_notes` |
| **`Log`** | `timestamp`, `ticket_id`, `prompt_version`, `provider_model`, `retries`, `category`, `urgency`, `risk_promising_refund_or_policy_change`, `validation_status`, `final_status`, `simulated_send_status`, `total_latency_ms`, `final_reply_text` |
| **`AttemptLog`** | `timestamp`, `ticket_id`, `step_name`, `attempt_number`, `provider_model`, `http_status`, `latency_ms`, `schema_valid`, `error_detail` |

### Manual Dropdown Check on `Review` (`agent_status` — Column T)
`setupWorkbookSheets()` applies this automatically, or you can set/verify it manually:
1. Open the **`Review`** tab and select cells **`T2:T500`**.
2. Click **Data → Data validation → + Add rule**.
3. Under **Criteria**, select **Dropdown**.
4. Add the exact 4 options:
   - `Pending agent approval`
   - `Approved`
   - `Rejected`
   - `Escalated to agent`
5. Under **Advanced options**, choose **Reject the input** and click **Done**.

---

## Step 3: Load the Knowledge Base & Synthetic Tickets

1. Open [knowledge_base.md](../data/knowledge_base.md), copy all text, switch to the **`KnowledgeBase`** tab in Google Sheets, double-click cell **`A2`**, paste the text, and press **Enter**.
2. Switch to the **`Tickets`** tab → click cell **`A1`** → go to **File → Import → Upload** → select [tickets.csv](../data/tickets.csv).
3. Under **Import location**, select **Replace current sheet** (or **Replace data at selected cell** starting at `A1`), keep **Separator type: Detect automatically**, and click **Import data**.
4. Verify `Tickets` has **41 rows** (1 header row + `T001` through `T040`).

---

## Step 4: Set API Keys in Script Properties (Never Hardcode!)

1. Obtain a free-tier Gemini API key from [Google AI Studio](https://aistudio.google.com) (verify active free-tier model IDs and RPM/RPD limits in your AI Studio Rate Limit dashboard).
2. In Apps Script (`Extensions → Apps Script`), click the **Project Settings** (gear icon on the left sidebar).
3. Scroll down to **Script Properties** and click **Add script property** for each row below:

| Property Name | Example / Required Value | Purpose |
| :--- | :--- | :--- |
| `AI_PROVIDER` | `GEMINI` | Active tool (`GEMINI` or `OPENAI_COMPATIBLE`) |
| `GEMINI_API_KEY` | `your_google_ai_studio_api_key` | Secret key read by `PropertiesService` |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Free-tier Gemini model ID (verify active model in AI Studio) |
| `RATE_LIMIT_SLEEP_MS` | `4500` | Pause in ms between API calls (`Utilities.sleep`) |
| `MAX_BATCH_SIZE` | `10` | Tickets processed per batch click (prevents 6-min Apps Script timeout) |

4. *(Optional — for your two-tool comparison)* Add your second free-tier tool's credentials in Script Properties:
   - `SECONDARY_API_KEY` = `(your secondary provider key, e.g., Groq or OpenRouter free tier)`
   - `SECONDARY_ENDPOINT` = `(e.g., https://api.groq.com/openai/v1/chat/completions)`
   - `SECONDARY_MODEL` = `(chosen secondary free-tier model ID)`
   - When ready to benchmark the second tool on the same tickets, change `AI_PROVIDER` from `GEMINI` to `OPENAI_COMPATIBLE` and click **Save script properties**.

---

## Step 5: Add the Form Submit Trigger

1. In the Apps Script editor, click **Triggers** (alarm-clock icon on the left sidebar).
2. Click **+ Add Trigger** (bottom right) and configure:
   - **Choose which function to run:** `onFormSubmitTrigger`
   - **Choose which deployment should run:** `Head`
   - **Select event source:** `From spreadsheet`
   - **Select event type:** `On form submit`
3. Click **Save**.
4. When Google shows *"Google hasn't verified this app"*, click **Advanced → Go to [Project Name] (unsafe) → Allow** (standard for personal Apps Script projects).
5. *(Note on `onEdit`:)* The `onEdit(e)` dropdown logger in `Code.gs` runs automatically as a Google Sheets simple trigger—you do **not** need to register a separate installable trigger for it because logging to the `"Log"` tab uses only Spreadsheet permissions.

---

## Step 6: How to Run & Test (Once Configured)

1. **Single-Row Smoke Test:**
   - Open `Tickets`, click row `2` (`T001`), and select **`QueryQuest Automation → Process Active Row in Tickets`**.
   - Confirm:
     - `AttemptLog` records Step 1 (`P1`), Step 2 (`P2`), and Step 3 (`P3`) attempts with HTTP status & latency.
     - `Review` receives the row with `sanitization_notes` showing stripped/masked PII and status `Pending agent approval` or `Escalated to agent`.
2. **Batch Processing All 40 Tickets (`T001`–`T040`):**
   - With `MAX_BATCH_SIZE = 10` and `RATE_LIMIT_SLEEP_MS = 4500`, run **`QueryQuest Automation → Process Pending Tickets (Batch)`** four times (already-processed `ticket_id`s in `Review` are automatically skipped, avoiding duplicates and keeping each run well within Apps Script's 6-minute execution limit).
3. **Human Approval & Rejection Workflow Test:**
   - In **`Review`**, change one pending row's `agent_status` (Col T) to **`Approved`** → verify **`Log`** records a new row with `timestamp`, `ticket_id`, `prompt_version`, `retries`, and `Approved & Sent (Simulated)`.
   - On another row, select **`Rejected`**, enter a revised draft in **`edited_reply`** (Col J), and switch `agent_status` to **`Approved`** → verify both the rejection audit row and the `Edited, Approved & Sent (Simulated)` row appear in **`Log`**.
4. **Live Form Trigger Test:**
   - Submit 1 fictional test ticket through your linked Google Form and verify `onFormSubmitTrigger` copies it into `Tickets` and creates its `Review` entry automatically.
