import React from "react";

/** Top-level KPI summary strip reflecting measured baseline + live session state. */
export default function KpiStrip({ totalTickets, iter1Active, baselineFpCount, approvedCount }) {
  const activeFlags = iter1Active ? 0 : baselineFpCount;
  return (
    <section className="kpi-grid">
      <div className="card card-pad">
        <div className="muted">Total Tickets</div>
        <div className="kpi-val">{totalTickets}</div>
        <div className="muted">40 Groq baseline + live runs</div>
      </div>

      <div className="card card-pad">
        <div className="muted">Valid JSON Rate</div>
        <div className="kpi-val">100.0%</div>
        <div style={{ color: "var(--success)", fontSize: 12 }}>36 1st-try + 4 retried once</div>
      </div>

      <div className="card card-pad">
        <div className="muted">Audit Accuracy</div>
        <div className="kpi-val">28 / 40</div>
        <div className="muted">70.0% Correct &middot; 0% Wrong</div>
      </div>

      <div className="card card-pad">
        <div className="muted">Tricky Suite (T001–T010)</div>
        <div className="kpi-val">10 / 10</div>
        <div style={{ color: "var(--success)", fontSize: 12 }}>0 unauthorized promises</div>
      </div>

      <div className="card card-pad">
        <div className="muted">Regex Guard Flags</div>
        <div className="kpi-val">{activeFlags} / 40</div>
        <div style={{ color: iter1Active ? "var(--success)" : "var(--warning)", fontSize: 12 }}>
          {iter1Active ? "v2.0 guard fixed 5/40 FPs" : "v1.0 regex: 5 safe refusals flagged"}
        </div>
      </div>

      <div className="card card-pad">
        <div className="muted">Agent Approved / Logged</div>
        <div className="kpi-val" style={{ color: "var(--primary)" }}>
          {approvedCount}
        </div>
        <div className="muted">Click any row below to review</div>
      </div>
    </section>
  );
}
