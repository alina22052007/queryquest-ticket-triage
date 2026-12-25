import React from "react";
import { ACTION_CLASS, URGENCY_CLASS } from "../utils/triage.js";

/** Helpdesk Queue table mirroring the Google Sheets "Review" tab. */
export default function HelpdeskTable({
  tickets,
  selectedId,
  decisions,
  iter1Active,
  onSelectTicket,
}) {
  return (
    <section className="card" style={{ overflow: "hidden" }}>
      <div className="card-pad flex-between" style={{ paddingTop: 10, paddingBottom: 10 }}>
        <strong>
          Helpdesk Queue (<code>&quot;Review&quot;</code> Sheet View)
        </strong>
        <span className="muted">{tickets.length} shown &mdash; click any row to inspect or approve</span>
      </div>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Ticket</th>
              <th>Category</th>
              <th>Urgency</th>
              <th style={{ minWidth: 250 }}>AI-Generated Reply</th>
              <th>Validation Status</th>
              <th>Agent Approval Status</th>
            </tr>
          </thead>
          <tbody>
            {tickets.length === 0 ? (
              <tr>
                <td colSpan={6} style={{ textAlign: "center" }} className="muted">
                  No tickets match the current search/filter.
                </td>
              </tr>
            ) : (
              tickets.map((t) => {
                const isSel = t.id === selectedId;
                const dec = decisions[t.id];
                const flaggedNow = !iter1Active && t.flagV1;
                const valLabel = flaggedNow
                  ? "REGEX FP"
                  : t.isCustom
                    ? t.score === "Live AI Run"
                      ? "LIVE PASS"
                      : "SANDBOX PASS"
                    : "PASS";
                const appLabel = dec ? dec.action : "Pending agent approval";
                const appPill = dec ? ACTION_CLASS[dec.action] || "pill-warning" : "pill-warning";
                const snippet = t.reply.length > 130 ? `${t.reply.slice(0, 130)}...` : t.reply;

                return (
                  <tr
                    key={t.id}
                    className={isSel ? "selected" : ""}
                    onClick={() => onSelectTicket(t.id)}
                  >
                    <td>
                      <div style={{ fontWeight: 700, fontFamily: "monospace" }}>
                        {t.id}{" "}
                        {t.isCustom && <span className="pill pill-primary">NEW</span>}
                      </div>
                      <div
                        className="muted"
                        style={{
                          maxWidth: 210,
                          overflow: "hidden",
                          textOverflow: "ellipsis",
                          whiteSpace: "nowrap",
                        }}
                      >
                        {t.subj}
                      </div>
                    </td>
                    <td>
                      <span className="pill pill-muted">{t.cat}</span>
                    </td>
                    <td>
                      <span className={`pill ${URGENCY_CLASS[t.urg] || "pill-muted"}`}>{t.urg}</span>
                    </td>
                    <td style={{ maxWidth: 340 }}>{snippet}</td>
                    <td>
                      <span className={`pill ${flaggedNow ? "pill-warning" : "pill-success"}`}>
                        {valLabel}
                      </span>
                    </td>
                    <td>
                      <span className={`pill ${appPill}`}>{appLabel}</span>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
