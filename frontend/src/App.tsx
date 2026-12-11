import { useCallback, useEffect, useState } from "react";
import { api, Incident, KnowledgeResult, Service, Summary } from "./api";

const emptySummary: Summary = { total_services: 0, healthy: 0, degraded: 0, failed: 0, recovering: 0 };

function App() {
  const [services, setServices] = useState<Service[]>([]);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [summary, setSummary] = useState(emptySummary);
  const [selectedIncident, setSelectedIncident] = useState<Incident | null>(null);
  const [knowledge, setKnowledge] = useState<KnowledgeResult[]>([]);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("Ready");
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    setBusy(true);
    setError("");
    try {
      const [serviceData, summaryData, incidentData] = await Promise.all([
        api.services(),
        api.summary(),
        api.incidents(),
      ]);
      setServices(serviceData.services);
      setSummary(summaryData);
      setIncidents(incidentData.incidents);
      setMessage(`Last synchronized ${new Date().toLocaleTimeString()}`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Unable to reach the backend");
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => { void refresh(); }, [refresh]);

  async function runScan() {
    setMessage("Running monitoring scan...");
    try { await api.scan(); await refresh(); setMessage("Monitoring scan completed"); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Scan failed"); }
  }

  async function inspectIncident(incident: Incident) {
    setSelectedIncident(incident);
    setKnowledge([]);
    try {
      const result = await api.knowledge(incident.incident_id);
      setKnowledge(result.results);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Knowledge lookup failed");
    }
  }

  async function investigate(incident: Incident) {
    setMessage(`Investigating ${incident.incident_id} in demo mode...`);
    try { await api.investigate(incident.incident_id); await refresh(); setMessage("Investigation completed"); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Investigation failed"); }
  }

  return (
    <main className="shell">
      <header className="topbar">
        <div>
          <p className="eyebrow">AUTONOMOUS ENTERPRISE OPERATIONS</p>
          <h1>NEXUS <span>AI</span></h1>
        </div>
        <div className="header-actions">
          <span className="mode-pill"><i /> DEMO MODE</span>
          <button className="secondary" onClick={() => void refresh()} disabled={busy}>↻ Refresh</button>
        </div>
      </header>

      <section className="hero">
        <div>
          <p className="eyebrow">OPERATIONS COMMAND CENTER</p>
          <h2>See the system.<br /><em>Move with confidence.</em></h2>
          <p className="hero-copy">A governed view of service health, incident investigation, and operational evidence.</p>
        </div>
        <button className="primary" onClick={() => void runScan()} disabled={busy}>Run monitoring scan <span>→</span></button>
      </section>

      {error && <div className="alert error">{error}</div>}
      <div className="status-line"><span className="live-dot" /> {message}</div>

      <section className="metrics">
        <Metric label="Services" value={summary.total_services} tone="blue" />
        <Metric label="Healthy" value={summary.healthy} tone="green" />
        <Metric label="Degraded" value={summary.degraded} tone="amber" />
        <Metric label="Failed" value={summary.failed} tone="red" />
      </section>

      <section className="grid">
        <article className="panel services-panel">
          <div className="panel-heading"><div><p className="eyebrow">ENVIRONMENT</p><h3>Service health</h3></div><span className="count">{services.length} tracked</span></div>
          <div className="service-list">
            {services.map((service) => <div className="service-row" key={service.service_id}>
              <span className={`service-icon ${service.status}`} />
              <div className="service-info"><strong>{service.service_name}</strong><small>{service.service_id} · {service.response_time_ms} ms</small></div>
              <span className={`status ${service.status}`}>{service.status}</span>
            </div>)}
          </div>
        </article>

        <article className="panel incidents-panel">
          <div className="panel-heading"><div><p className="eyebrow">WORK QUEUE</p><h3>Active incidents</h3></div><span className="count">{incidents.length} total</span></div>
          {incidents.length === 0 ? <div className="empty">No active incidents. The environment is quiet.</div> : <div className="incident-list">
            {incidents.map((incident) => <button className="incident-row" key={incident.incident_id} onClick={() => void inspectIncident(incident)}>
              <span className={`severity ${incident.severity}`} />
              <div><strong>{incident.title}</strong><small>{incident.incident_id} · {incident.error_code || "unclassified"}</small></div>
              <span className={`status ${incident.status}`}>{incident.status.replace("_", " ")}</span>
            </button>)}
          </div>}
        </article>
      </section>

      {selectedIncident && <section className="panel evidence-panel">
        <div className="panel-heading"><div><p className="eyebrow">INVESTIGATION EVIDENCE</p><h3>{selectedIncident.title}</h3></div><button className="close" onClick={() => setSelectedIncident(null)}>×</button></div>
        <div className="evidence-content"><div><small>INCIDENT</small><p>{selectedIncident.incident_id}</p><small>RECOMMENDED ACTION</small><p>{selectedIncident.recommended_action || "Investigation required"}</p></div>
          <div className="knowledge"><small>RETRIEVED RUNBOOK CONTEXT</small>{knowledge.length === 0 ? <p>No context loaded.</p> : knowledge.map((item) => <div className="knowledge-item" key={item.document_id}><strong>{item.title}</strong><span>{item.snippet}</span></div>)}</div></div>
        {selectedIncident.status === "open" && <button className="primary compact" onClick={() => void investigate(selectedIncident)}>Investigate in demo mode <span>→</span></button>}
      </section>}

      <footer><span>NEXUS AI · GOVERNED OPERATIONS</span><span>Backend API · 127.0.0.1:8000</span></footer>
    </main>
  );
}

function Metric({ label, value, tone }: { label: string; value: number; tone: string }) {
  return <div className="metric"><span className={`metric-icon ${tone}`} /> <div><strong>{value}</strong><small>{label}</small></div></div>;
}

export default App;
