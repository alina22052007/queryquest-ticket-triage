import React from "react";
import { ACTION_CLASS } from "../utils/triage.js";

/** Simulated Google Sheets "Log" tab backed by results/ui_approval_log.csv. */
export default function ApprovalLogTab({ logs, onApproveClean, onClearLog }) {
  return (
    <section className="card card-pad">
      <div className="flex-between" style={{ marginBottom: 10 }}>
        <div>
          <strong>
            Human Approval Log (<code>&quot;Log&quot;</code> Sheet Simulation)
          </strong>
          <div className="muted">
            When connected to <code>src/dashboard.py</code>, every decision also appends to{" "}
            <code>results/ui_approval_log.csv</code>.
          </div>
        </div>
        <div className="flex-row">
          <button type="button" className="btn btn-primary" onClick={onApproveClean}>
            Approve Clean &quot;Correct&quot; (28)
          </button>
          <button type="button" className="btn" onClick={onClearLog}>
            Clear Log
          </button>
        </div>
      </div>

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Timestamp</th>
              <th>Ticket ID</th>
              <th>Category / Urgency</th>
              <th>Retries</th>
              <th>Final Status</th>
              <th>Edited?</th>
            </tr>
          </thead>
          <tbody>
            {logs.length === 0 ? (
              <tr>
                <td colSpan={6} style={{ textAlign: "center" }} className="muted">
                  No decisions logged yet. Select any row in Helpdesk Table and click Approve,
                  Reject, or Escalate.
                </td>
              </tr>
            ) : (
              logs.map((row, idx) => (
                <tr key={`${row.ticket_id}-${row.timestamp_utc}-${idx}`}>
                  <td className="muted" style={{ fontFamily: "monospace" }}>
                    {row.timestamp_utc}
                  </td>
                  <td style={{ fontFamily: "monospace", fontWeight: 700 }}>{row.ticket_id}</td>
                  <td>
                    {row.category} / {row.urgency}
                  </td>
                  <td>{row.retried}</td>
                  <td>
                    <span className={`pill ${ACTION_CLASS[row.action] || "pill-warning"}`}>
                      {row.action}
                    </span>
                  </td>
                  <td>{row.edited}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
