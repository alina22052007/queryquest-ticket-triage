import React, { useState } from "react";
import { Send } from "lucide-react";
import { PRESET_TICKETS } from "../utils/triage.js";

/** Interactive Customer Ticket Input form wired to live backend or sandbox mode. */
export default function TicketSubmitPanel({ visible, backendReady, config, onSubmitTicket }) {
  const [subject, setSubject] = useState("Billing issue");
  const [body, setBody] = useState(
    "We have a billing issue on our account from last week. Please clarify or refund."
  );
  const [selectedMode, setSelectedMode] = useState("auto");
  const [busy, setBusy] = useState(false);
  const [statusText, setStatusText] = useState("");

  if (!visible) return null;

  const effectiveMode =
    selectedMode === "auto"
      ? backendReady && config.has_secondary
        ? "live:openai_compatible"
        : backendReady && config.has_gemini
          ? "live:gemini"
          : "sandbox"
      : selectedMode;

  async function handleSubmit(e) {
    e.preventDefault();
    setBusy(true);
    setStatusText(
      effectiveMode.startsWith("live:")
        ? `Running P1 → P2 → P3 via ${effectiveMode.split(":")[1]} (.env)...`
        : "Running offline sanitizer & policy rule preview..."
    );
    try {
      const msg = await onSubmitTicket({
        subject: subject.trim() || "Billing issue",
        body: body.trim() || "Customer reported a billing issue.",
        modeChoice: effectiveMode,
      });
      setStatusText(msg);
    } catch (err) {
      setStatusText(`Error: ${err.message}`);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card card-pad" style={{ borderColor: "var(--primary)" }}>
      <div
        className="flex-between"
        style={{ marginBottom: 10, paddingBottom: 8, borderBottom: "1px solid var(--border)" }}
      >
        <div>
          <div style={{ fontWeight: 700, fontSize: 14 }}>
            Customer Ticket Input &mdash; Live Triage Runner
          </div>
          <div className="muted">
            Submit any synthetic ticket (e.g. <code>billing issue</code>) to test PII masking, JSON gates,
            negative constraints, and human review routing.
          </div>
        </div>
        <div className="flex-row">
          {PRESET_TICKETS.map((p) => (
            <button
              key={p.label}
              type="button"
              className="btn"
              onClick={() => {
                setSubject(p.subject);
                setBody(p.body);
              }}
            >
              {p.label}
            </button>
          ))}
        </div>
      </div>

      <form onSubmit={handleSubmit} className="form-grid">
        <div className="col-3">
          <label className="muted" htmlFor="modeSelect">
            Execution Mode
          </label>
          <select
            id="modeSelect"
            value={effectiveMode}
            onChange={(e) => setSelectedMode(e.target.value)}
          >
            {backendReady && config.has_secondary && (
              <option value="live:openai_compatible">
                Live Groq AI ({config.secondary_model}) via .env
              </option>
            )}
            {backendReady && config.has_gemini && (
              <option value="live:gemini">
                Live Gemini API ({config.primary_model}) via .env
              </option>
            )}
            <option value="sandbox">Offline Sandbox Preview (Instant)</option>
          </select>
        </div>

        <div className="col-4">
          <label className="muted" htmlFor="ticketSubject">
            Ticket Subject
          </label>
          <input
            id="ticketSubject"
            type="text"
            value={subject}
            onChange={(e) => setSubject(e.target.value)}
            placeholder="e.g., billing issue"
          />
        </div>

        <div className="col-5">
          <label className="muted" htmlFor="ticketBody">
            Customer Complaint / Query
          </label>
          <div className="flex-row" style={{ flexWrap: "nowrap" }}>
            <input
              id="ticketBody"
              type="text"
              value={body}
              onChange={(e) => setBody(e.target.value)}
              placeholder="Enter billing ticket text..."
            />
            <button type="submit" className="btn btn-primary" disabled={busy} style={{ flexShrink: 0 }}>
              <Send size={13} />
              {busy ? "Running P1→P3..." : "Run Triage"}
            </button>
          </div>
        </div>
      </form>

      {statusText && (
        <div className="muted" style={{ marginTop: 8 }}>
          {statusText}
        </div>
      )}
    </section>
  );
}
