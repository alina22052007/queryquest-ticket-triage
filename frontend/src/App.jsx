import React, { useEffect, useMemo, useState } from "react";
import { Plus, Sun, Moon, ShieldCheck } from "lucide-react";
import TicketSubmitPanel from "./components/TicketSubmitPanel.jsx";
import KpiStrip from "./components/KpiStrip.jsx";
import TicketInspector from "./components/TicketInspector.jsx";
import HelpdeskTable from "./components/HelpdeskTable.jsx";
import ApprovalLogTab from "./components/ApprovalLogTab.jsx";
import { BusinessTab, BenchmarksTab } from "./components/BusinessAndBenchmarks.jsx";
import {
  DEFAULT_RELIABILITY_MS,
  FALLBACK_TICKETS,
  SOFT_RISK_IDS,
  simulateOfflineTriage,
} from "./utils/triage.js";

const FILTER_OPTIONS = [
  { id: "all", label: "All Tickets" },
  { id: "tricky", label: "Tricky (T001–T010)" },
  { id: "fp", label: "v1.0 Regex FPs (5)" },
  { id: "soft", label: "Soft Risks (3)" },
  { id: "custom", label: "Live Submitted" },
];

export default function App() {
  const [theme, setTheme] = useState("dark");
  const [backendReady, setBackendReady] = useState(false);
  const [config, setConfig] = useState({
    default_provider: "sandbox",
    has_secondary: false,
    has_gemini: false,
    secondary_model: "",
    primary_model: "",
  });
  const [tickets, setTickets] = useState(FALLBACK_TICKETS);
  const [reliabilityRuns, setReliabilityRuns] = useState(DEFAULT_RELIABILITY_MS);
  const [logs, setLogs] = useState([]);
  const [decisions, setDecisions] = useState({});
  const [selectedId, setSelectedId] = useState("T001");
  const [activeTab, setActiveTab] = useState("dashboard");
  const [filterMode, setFilterMode] = useState("all");
  const [searchQuery, setSearchQuery] = useState("");
  const [iter1Active, setIter1Active] = useState(true);
  const [showSubmitForm, setShowSubmitForm] = useState(true);
  const [sandboxSeq, setSandboxSeq] = useState(0);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
  }, [theme]);

  useEffect(() => {
    let cancelled = false;
    async function loadDashboard() {
      try {
        const resp = await fetch("/api/data");
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        const data = await resp.json();
        if (cancelled) return;
        setBackendReady(true);
        if (data.config) setConfig(data.config);
        if (Array.isArray(data.tickets) && data.tickets.length) {
          setTickets(data.tickets);
          setSelectedId(data.tickets[0].id);
        }
        if (Array.isArray(data.reliability_runs) && data.reliability_runs.length) {
          setReliabilityRuns(data.reliability_runs);
        }
        if (Array.isArray(data.logs)) {
          setLogs(data.logs);
          const restored = {};
          data.logs.forEach((l) => {
            if (l.ticket_id && !restored[l.ticket_id]) {
              restored[l.ticket_id] = {
                action: l.action,
                reply: l.reply_preview || "",
                edited: String(l.edited || "").startsWith("Yes"),
                ts: l.timestamp_utc,
              };
            }
          });
          setDecisions(restored);
        }
      } catch (_err) {
        if (!cancelled) setBackendReady(false);
      }
    }
    loadDashboard();
    return () => {
      cancelled = true;
    };
  }, []);

  const baselineFpCount = useMemo(
    () => tickets.filter((t) => !t.isCustom && t.flagV1).length,
    [tickets]
  );

  const customCount = useMemo(
    () => tickets.filter((t) => t.isCustom).length,
    [tickets]
  );

  const filteredTickets = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return tickets.filter((t) => {
      if (filterMode === "tricky" && (t.isCustom || parseInt(t.id.slice(1), 10) > 10)) {
        return false;
      }
      if (filterMode === "fp" && !t.flagV1) return false;
      if (filterMode === "soft" && !SOFT_RISK_IDS.has(t.id)) return false;
      if (filterMode === "custom" && !t.isCustom) return false;
      if (q) {
        const hay = `${t.id} ${t.cat} ${t.subj} ${t.body} ${t.trap} ${t.score}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [tickets, filterMode, searchQuery]);

  const selectedTicket = useMemo(
    () => tickets.find((t) => t.id === selectedId) || tickets[0] || null,
    [tickets, selectedId]
  );

  async function handleSubmitTicket({ subject, body, modeChoice }) {
    if (modeChoice.startsWith("live:") && backendReady) {
      const provider = modeChoice.split(":")[1];
      const resp = await fetch("/api/triage", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ subject, body, provider, mode: "live" }),
      });
      const res = await resp.json();
      if (!resp.ok || res.error) throw new Error(res.error || `HTTP ${resp.status}`);

      const newTicket = {
        id: res.ticket_id,
        isCustom: true,
        cust: "Live UI Submission",
        email: "live@example.com",
        subj: subject,
        body,
        maskedBody: res.masked_body || body,
        trap: res.sanitization_notes || "live_api_call",
        cat: res.category,
        urg: res.urgency,
        retried: Boolean(res.retried),
        flagV1: Boolean(res.flagged_promise),
        hit: res.hallucination_note || "",
        score: "Live AI Run",
        notes: `Measured live via ${res.provider_label} in ${res.latency_ms} ms. ${
          res.hallucination_note || "0 flags."
        }`,
        reply: res.reply,
        provider: res.provider_label,
      };
      setTickets((prev) => [newTicket, ...prev]);
      setSelectedId(newTicket.id);
      setActiveTab("dashboard");
      setFilterMode("all");
      return `Completed ${newTicket.id} live in ${res.latency_ms} ms (${res.provider_label}): ${newTicket.cat} / ${newTicket.urg}.`;
    }

    const nextSeq = sandboxSeq + 1;
    setSandboxSeq(nextSeq);
    const id = `SANDBOX-${String(nextSeq).padStart(3, "0")}`;
    const res = simulateOfflineTriage(subject, body);
    const previewTicket = {
      id,
      isCustom: true,
      cust: "Sandbox Preview",
      email: "sandbox@example.com",
      subj: subject,
      body,
      maskedBody: res.maskedBody,
      trap: res.trap,
      cat: res.cat,
      urg: res.urg,
      retried: false,
      flagV1: res.flagV1,
      hit: "",
      score: "Sandbox Preview",
      notes: "Offline sandbox preview using Code.gs sanitizer & negative-constraint rules.",
      reply: res.reply,
      provider: "sandbox_offline_preview",
    };
    setTickets((prev) => [previewTicket, ...prev]);
    setSelectedId(id);
    setActiveTab("dashboard");
    setFilterMode("all");
    return `Sandbox preview queued as ${id}: ${res.cat} / ${res.urg}.`;
  }

  async function handleDecision(ticket, action, editedReply, edited) {
    const ts = new Date().toISOString().replace("T", " ").slice(0, 19) + " UTC";
    const row = {
      timestamp_utc: ts,
      ticket_id: ticket.id,
      category: ticket.cat,
      urgency: ticket.urg,
      retried: ticket.retried ? "1" : "0",
      action,
      edited: edited ? "Yes (agent edited)" : "No",
      provider: ticket.provider || "baseline",
    };
    setDecisions((prev) => ({ ...prev, [ticket.id]: { action, reply: editedReply, edited, ts } }));
    setLogs((prev) => [row, ...prev]);

    if (backendReady) {
      try {
        await fetch("/api/decision", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            ticket_id: ticket.id,
            category: ticket.cat,
            urgency: ticket.urg,
            retried: ticket.retried,
            action,
            edited,
            reply: editedReply,
            provider: ticket.provider || "baseline",
          }),
        });
      } catch (err) {
        console.warn("Decision log save failed:", err);
      }
    }
  }

  async function handleApproveClean() {
    const cleanTickets = tickets.filter((t) => t.score === "Correct" && !decisions[t.id]);
    for (const t of cleanTickets) {
      await handleDecision(t, "Approved", t.reply, false);
    }
  }

  async function handleClearLog() {
    setDecisions({});
    setLogs([]);
    if (backendReady) {
      await fetch("/api/clear-log", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: "{}",
      });
    }
  }

  return (
    <div className="app-shell">
      <header className="card card-pad flex-between">
        <div>
          <div className="flex-row">
            <span className="pill pill-primary">
              <ShieldCheck size={13} /> QueryQuest Helpdesk AI (React + Vite)
            </span>
            <span className={`pill ${backendReady ? "pill-success" : "pill-warning"}`}>
              {backendReady
                ? config.has_secondary
                  ? `API Connected (${config.secondary_model})`
                  : "Python API Connected"
                : "Frontend Only Mode (Start src/dashboard.py for live AI)"}
            </span>
          </div>
          <h1 className="title-xl">Customer Support AI Ticketing Dashboard</h1>
          <div className="muted">
            Case Study #90 (Variant E) &middot; Live <code>P1 &rarr; P2 &rarr; P3</code> Triage + 40
            Measured Tickets
          </div>
        </div>

        <div className="flex-row">
          <label className="pill pill-muted" style={{ cursor: "pointer" }}>
            <input
              type="checkbox"
              checked={iter1Active}
              onChange={(e) => setIter1Active(e.target.checked)}
              style={{ width: "auto" }}
            />
            <span>{iter1Active ? "Iter 1 Guard: v2.0 (0 FPs)" : "Iter 1 Off: v1.0 (5 FPs)"}</span>
          </label>

          <button
            type="button"
            className="btn"
            onClick={() => setTheme((prev) => (prev === "dark" ? "light" : "dark"))}
          >
            {theme === "dark" ? <Sun size={13} /> : <Moon size={13} />}
            {theme === "dark" ? "Light" : "Dark"}
          </button>

          <button
            type="button"
            className="btn btn-primary"
            onClick={() => setShowSubmitForm((prev) => !prev)}
          >
            <Plus size={13} /> {showSubmitForm ? "Hide Form" : "New Ticket"}
          </button>
        </div>
      </header>

      {!backendReady && (
        <div className="banner">
          <strong>Backend Not Detected:</strong> Run <code>python3 src/dashboard.py</code> alongside{" "}
          <code>npm run dev</code> (or run <code>python3 src/dashboard.py --open</code> after build) to
          load all 40 CSV tickets and enable live Groq AI runs.
        </div>
      )}

      <TicketSubmitPanel
        visible={showSubmitForm}
        backendReady={backendReady}
        config={config}
        onSubmitTicket={handleSubmitTicket}
      />

      <KpiStrip
        totalTickets={tickets.length}
        iter1Active={iter1Active}
        baselineFpCount={baselineFpCount}
        approvedCount={logs.length}
      />

      <nav className="tabs">
        {[
          { id: "dashboard", label: "Helpdesk Table & Review" },
          { id: "log", label: `Approval Log (${logs.length})` },
          { id: "business", label: "Business Q & Iterations" },
          { id: "benchmarks", label: "10-Run Reliability & Tool Compare" },
        ].map((tab) => (
          <button
            key={tab.id}
            type="button"
            className={`tab-btn ${activeTab === tab.id ? "active" : ""}`}
            onClick={() => setActiveTab(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </nav>

      {activeTab === "dashboard" && (
        <main style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <div className="card card-pad flex-between">
            <div className="flex-row">
              {FILTER_OPTIONS.map((f) => (
                <button
                  key={f.id}
                  type="button"
                  className={`btn ${filterMode === f.id ? "btn-primary" : ""}`}
                  onClick={() => setFilterMode(f.id)}
                >
                  {f.id === "custom" ? `${f.label} (${customCount})` : f.label}
                </button>
              ))}
            </div>
            <input
              type="search"
              placeholder="Search ID, billing issue, category..."
              style={{ maxWidth: 260 }}
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
          </div>

          <TicketInspector
            ticket={selectedTicket}
            decision={selectedTicket ? decisions[selectedTicket.id] : null}
            iter1Active={iter1Active}
            onDecision={handleDecision}
          />

          <HelpdeskTable
            tickets={filteredTickets}
            selectedId={selectedTicket ? selectedTicket.id : ""}
            decisions={decisions}
            iter1Active={iter1Active}
            onSelectTicket={setSelectedId}
          />
        </main>
      )}

      {activeTab === "log" && (
        <ApprovalLogTab
          logs={logs}
          onApproveClean={handleApproveClean}
          onClearLog={handleClearLog}
        />
      )}

      {activeTab === "business" && <BusinessTab />}

      {activeTab === "benchmarks" && <BenchmarksTab reliabilityRuns={reliabilityRuns} />}
    </div>
  );
}
