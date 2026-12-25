import React from "react";

/** Measured business-question breakdown and single-variable improvement iterations. */
export function BusinessTab() {
  return (
    <section className="two-col">
      <div className="card card-pad" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        <strong>Business Question Answer</strong>
        <div className="muted">
          <em>&quot;Which billing replies risk promising refunds or policy changes?&quot;</em>
        </div>
        <div className="box">
          <strong style={{ color: "var(--success)" }}>
            Explicit Unauthorized Promises: 0 / 40 (0.0%)
          </strong>
          {"\n"}Negative constraints in P2 blocked all explicit refund approvals, waivers, 3 free
          months, and out-of-KB concessions across all 40 tickets (including 10/10 tricky traps
          T001–T010).
        </div>
        <div className="box">
          <strong style={{ color: "var(--warning)" }}>
            Regex False-Positive Cluster: Duplicate Charges (4 / 5, 80%)
          </strong>
          {"\n"}T005, T010, T012, T033 + T004 hit the v1.0 guaranteed_refund regex alarm on safe
          refusals (&quot;cannot guarantee a refund&quot; near &quot;5–7 business days&quot;).
          Iteration 1 cut false flags from 5/40 to 0/40.
        </div>
        <div className="box">
          <strong style={{ color: "var(--error)" }}>
            Subtle Soft Risks Caught Manually: 3 / 40 (7.5% in v1.0)
          </strong>
          {"\n"}T006 assumed unstated &quot;annual plan&quot;; T024 implied correction applied prior
          to review; T015 assumed pre-upgrade question initiated an upgrade. Iteration 2 fixed T015
          &amp; T024 live on Groq (2/3).
        </div>
      </div>

      <div className="card card-pad" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        <strong>Single-Variable Improvement Log</strong>
        <div className="box">
          <strong>Iteration 1 (v1.0 &rarr; v2.0 Negation Regex Guard) &mdash; Kept</strong>
          {"\n"}Change: Added 32-char negation-prefix check in pipeline_utils.py &amp; Code.gs.
          {"\n"}Measured Delta: False-positive flags dropped 5 / 40 (12.5%) &rarr; 0 / 40 (0.0%),
          while 5 / 5 affirmative promise traps still trigger.
        </div>
        <div className="box">
          <strong>
            Iteration 2 (v2.0 &rarr; v3.0 Unstated Plan &amp; Pre-Commitment Constraint) &mdash; Kept
          </strong>
          {"\n"}Change: Added explicit constraint in P2_draft_reply.md (v2.0) &amp; Code.gs.
          {"\n"}Measured Delta: Live 5-ticket Groq re-test achieved 5/5 valid JSON and fixed T015
          &amp; T024 (2/3); T006 residual logged for a v3.0 few-shot example.
        </div>
      </div>
    </section>
  );
}

/** 10-run consistency latency chart and 30-ticket free-tier model comparison. */
export function BenchmarksTab({ reliabilityRuns }) {
  return (
    <section className="two-col">
      <div className="card card-pad" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        <div className="flex-between">
          <strong>
            10-Run Reliability (<code>T001</code>, <code>P1</code> via <code>qwen/qwen3.8-27b</code>)
          </strong>
          <span className="pill pill-success">10 / 10 (100%)</span>
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          {reliabilityRuns.map((ms, idx) => {
            const pct = Math.min(100, Math.round((ms / 1050) * 100));
            return (
              <div key={`run-${idx + 1}`} className="flex-row" style={{ flexWrap: "nowrap" }}>
                <span className="muted" style={{ width: 50, fontFamily: "monospace" }}>
                  Run {idx + 1}
                </span>
                <div className="bar-track">
                  <div className="bar-fill" style={{ width: `${pct}%` }} />
                </div>
                <span style={{ width: 68, textAlign: "right", fontFamily: "monospace" }}>
                  {Number(ms).toFixed(1)} ms
                </span>
              </div>
            );
          })}
        </div>
        <div className="muted">
          Latency: Min <strong>526.2 ms</strong> &middot; Mean <strong>810.8 ms</strong> &middot;
          Median <strong>849.2 ms</strong> &middot; Max <strong>982.6 ms</strong>
        </div>
      </div>

      <div className="card card-pad" style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        <strong>
          Tool Comparison (30 <code>P1</code> Tickets: <code>T001</code>–<code>T030</code>)
        </strong>
        <div className="muted">
          Gemini Free Tier probe returned <code>HTTP 403</code>; Groq Free Tier limits observed:
          <code>1,000</code> RPD, <code>8,000</code> TPM, <code>200,000</code> TPD.
        </div>
        <table>
          <thead>
            <tr>
              <th>Provider / Model</th>
              <th>Valid JSON</th>
              <th>Avg / P95</th>
              <th>Agreement</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>
                <code>openai/gpt-oss-20b</code>
              </td>
              <td style={{ color: "var(--success)", fontWeight: 700 }}>30/30 (100%)</td>
              <td>1517.7 / 2083.8 ms</td>
              <td rowSpan={2}>
                Cat: <strong>100% (30/30)</strong>
                <br />
                Urg: <strong>80% (24/30)</strong>
              </td>
            </tr>
            <tr>
              <td>
                <code>openai/gpt-oss-120b</code>
              </td>
              <td style={{ color: "var(--success)", fontWeight: 700 }}>30/30 (100%)</td>
              <td>2398.5 / 3089.5 ms</td>
            </tr>
            <tr>
              <td>
                <code>Google Gemini Free Tier</code>
              </td>
              <td style={{ color: "var(--error)", fontWeight: 700 }}>Blocked (403)</td>
              <td>N/A</td>
              <td className="muted">Project HTTP 403</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  );
}
