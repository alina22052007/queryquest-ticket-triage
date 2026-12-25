import React, { useEffect, useState } from "react";
import { CheckCircle2, AlertTriangle, XCircle, RotateCcw } from "lucide-react";
import { ACTION_CLASS, SCORE_CLASS, URGENCY_CLASS } from "../utils/triage.js";

/** Selected-ticket detail viewer with editable AI draft reply and HITL actions. */
export default function TicketInspector({ ticket, decision, iter1Active, onDecision }) {
  const [draftReply, setDraftReply] = useState("");

  useEffect(() => {
    if (ticket) {
      setDraftReply(decision ? decision.reply : ticket.reply || "");
    }
  }, [ticket, decision]);

  if (!ticket) return null;

  const flaggedNow = !iter1Active && ticket.flagV1;
  const statusLabel = decision ? decision.action : "Pending agent approval";
  const statusPill = decision ? ACTION_CLASS[decision.action] || "pill-warning" : "pill-warning";
  const isEdited = draftReply.trim() !== (ticket.reply || "").trim();

  return (
    <section className="card card-pad">
      <div
        className="flex-between"
        style={{ paddingBottom: 10, borderBottom: "1px solid var(--border)", marginBottom: 10 }}
      >
        <div>
          <div className="flex-row" style={{ marginBottom: 5 }}>
            <span className="pill pill-primary">{ticket.id}</span>
            <span className="pill pill-muted">{ticket.cat}</span>
            <span className={`pill ${URGENCY_CLASS[ticket.urg] || "pill-muted"}`}>{ticket.urg}</span>
            <span className={`pill ${flaggedNow ? "pill-warning" : "pill-success"}`}>
              {flaggedNow ? "FLAGGED (v1.0 Regex FP)" : "VALID JSON · SAFE"}
            </span>
            <span className={`pill ${SCORE_CLASS[ticket.score] || "pill-error"}`}>{ticket.score}</span>
          </div>
          <div style={{ fontSize: 15, fontWeight: 700 }}>{ticket.subj}</div>
          <div className="muted">
            Sender: {ticket.cust} ({ticket.email} &mdash; stripped before AI) &middot; Retried:{" "}
            {String(ticket.retried)} &middot; Tag: {ticket.trap}
          </div>
        </div>
        <span className={`pill ${statusPill}`}>{statusLabel}</span>
      </div>

      <div className="two-col">
        <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          <div className="muted" style={{ fontWeight: 700 }}>
            Customer Message (Sanitized Before AI Call)
          </div>
          <div className="box">{ticket.maskedBody || ticket.body}</div>
          <div className="box">
            <strong>Audit / Policy Note: </strong>
            {ticket.notes || "No notes."}
          </div>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          <div className="flex-between">
            <label htmlFor="draftReplyTextarea" className="muted" style={{ fontWeight: 700 }}>
              AI-Generated Draft Reply (Editable by Human Agent)
            </label>
            <button
              type="button"
              className="btn"
              style={{ padding: "3px 9px" }}
              onClick={() => setDraftReply(ticket.reply || "")}
            >
              <RotateCcw size={12} /> Reset Draft
            </button>
          </div>
          <textarea
            id="draftReplyTextarea"
            rows={6}
            value={draftReply}
            onChange={(e) => setDraftReply(e.target.value)}
          />
          <div className="flex-row" style={{ justifyContent: "flex-end" }}>
            <button
              type="button"
              className="btn btn-warning"
              onClick={() => onDecision(ticket, "Escalated to Billing Lead", draftReply, isEdited)}
            >
              <AlertTriangle size={13} /> Escalate to Lead
            </button>
            <button
              type="button"
              className="btn btn-error"
              onClick={() => onDecision(ticket, "Rejected", draftReply, isEdited)}
            >
              <XCircle size={13} /> Reject / Redraft
            </button>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => onDecision(ticket, "Approved", draftReply, isEdited)}
            >
              <CheckCircle2 size={13} /> Approve &amp; Send
            </button>
          </div>
        </div>
      </div>
    </section>
  );
}
