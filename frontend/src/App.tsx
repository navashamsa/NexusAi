import { useCallback, useEffect, useMemo, useState } from "react";
import {
  api,
  AuditEvent,
  Incident,
  KnowledgeResult,
  lifecycleStageForIncident,
  Service,
  Summary,
} from "./api";

const emptySummary: Summary = { total_services: 0, healthy: 0, degraded: 0, failed: 0, recovering: 0 };
const lifecycle = [
  ["healthy", "Healthy"], ["failed", "Failure detected"], ["investigating", "Investigating"],
  ["approval", "Approval required"], ["recovering", "Recovery"], ["validating", "Validation"], ["resolved", "Resolved"],
] as const;

function App() {
  const [services, setServices] = useState<Service[]>([]);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [summary, setSummary] = useState(emptySummary);
  const [selectedIncident, setSelectedIncident] = useState<Incident | null>(null);
  const [knowledge, setKnowledge] = useState<KnowledgeResult[]>([]);
  const [audit, setAudit] = useState<AuditEvent[]>([]);
  const [busyAction, setBusyAction] = useState("");
  const [message, setMessage] = useState("Ready");
  const [error, setError] = useState("");
  const [autoRefresh, setAutoRefresh] = useState(true);

  const loadIncident = useCallback(async (incidentId: string) => {
    const [incident, context, auditData] = await Promise.all([api.incident(incidentId), api.knowledge(incidentId), api.audit(incidentId)]);
    setSelectedIncident(incident); setKnowledge(context.results); setAudit(auditData.events);
  }, []);

  const refresh = useCallback(async () => {
    setError("");
    try {
      const [serviceData, summaryData, incidentData] = await Promise.all([api.services(), api.summary(), api.incidents()]);
      setServices(serviceData.services); setSummary(summaryData); setIncidents(incidentData.incidents);
      if (selectedIncident && incidentData.incidents.some((item) => item.incident_id === selectedIncident.incident_id)) await loadIncident(selectedIncident.incident_id);
      setMessage(`Last synchronized ${new Date().toLocaleTimeString()}`);
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Unable to reach the backend"); }
  }, [loadIncident, selectedIncident]);

  useEffect(() => { void refresh(); }, [refresh]);
  useEffect(() => { if (!autoRefresh) return undefined; const timer = window.setInterval(() => void refresh(), 3500); return () => window.clearInterval(timer); }, [autoRefresh, refresh]);

  async function perform(label: string, action: () => Promise<void>) {
    setBusyAction(label); setError("");
    try { await action(); } catch (cause) { setError(cause instanceof Error ? cause.message : `${label} failed`); } finally { setBusyAction(""); }
  }

  async function simulateFailure(service: Service) {
    await perform("simulate", async () => {
      setMessage(`Simulating failure in ${service.service_name}...`); await api.injectFailure(service.service_id);
      const scan = await api.scan(); const incident = scan.incidents.find((item) => item.service_id === service.service_id) || scan.incidents[0];
      await refresh(); if (incident) await loadIncident(incident.incident_id); setMessage("Safe simulator failure created; incident detected");
    });
  }

  async function startGuidedFlow() { if (!selectedIncident) return; await perform("investigate", async () => { setMessage("Investigation and governance are running..."); await api.orchestration(selectedIncident.incident_id); await refresh(); }); }
  async function decideApproval(approved: boolean) { if (!selectedIncident) return; await perform(approved ? "approve" : "reject", async () => { await api.approval(selectedIncident.incident_id, approved, "demo-operator"); await refresh(); setMessage(approved ? "Approval recorded; recovery is ready" : "Approval rejected; incident escalated"); }); }
  async function continueRecovery() { if (!selectedIncident) return; await perform("recover", async () => { setMessage("Recovery and validation are running..."); await api.orchestration(selectedIncident.incident_id); await refresh(); setMessage("Recovery and validation completed"); }); }
  async function inspectIncident(incident: Incident) { await perform("inspect", async () => loadIncident(incident.incident_id)); }

  const activeService = useMemo(() => services.find((service) => service.service_id === selectedIncident?.service_id), [services, selectedIncident]);

  return <main className="shell">
    <header className="topbar"><div><p className="eyebrow">AUTONOMOUS ENTERPRISE OPERATIONS</p><h1>NEXUS <span>AI</span></h1></div><div className="header-actions"><span className="mode-pill"><i /> DEMO MODE</span><label className="poll-toggle"><input type="checkbox" checked={autoRefresh} onChange={(event) => setAutoRefresh(event.target.checked)} /> Auto-refresh</label><button className="secondary" onClick={() => void refresh()} disabled={Boolean(busyAction)}>↻ Refresh</button></div></header>
    <section className="hero"><div><p className="eyebrow">OPERATIONS COMMAND CENTER</p><h2>See the system.<br /><em>Move with confidence.</em></h2><p className="hero-copy">A guided, governed view of detection, investigation, approval, recovery, and validation.</p></div><button className="primary" onClick={() => void api.scan().then(refresh)} disabled={Boolean(busyAction)}>Run monitoring scan <span>→</span></button></section>
    {error && <div className="alert error">{error}</div>}<div className="status-line"><span className="live-dot" /> {message}</div>
    <section className="metrics"><Metric label="Services" value={summary.total_services} tone="blue" /><Metric label="Healthy" value={summary.healthy} tone="green" /><Metric label="Degraded" value={summary.degraded} tone="amber" /><Metric label="Failed" value={summary.failed} tone="red" /></section>
    <section className="grid"><article className="panel services-panel"><div className="panel-heading"><div><p className="eyebrow">ENVIRONMENT</p><h3>Service health</h3></div><span className="count">{services.length} tracked</span></div><div className="service-list">{services.map((service) => <div className="service-row" key={service.service_id}><span className={`service-icon ${service.status}`} /><div className="service-info"><strong>{service.service_name}</strong><small>{service.service_id} · {service.response_time_ms} ms</small></div><span className={`status ${service.status}`}>{service.status}</span>{service.status === "healthy" && <button className="simulate" onClick={() => void simulateFailure(service)} disabled={Boolean(busyAction)}>Simulate failure</button>}</div>)}</div></article>
      <article className="panel incidents-panel"><div className="panel-heading"><div><p className="eyebrow">WORK QUEUE</p><h3>Active incidents</h3></div><span className="count">{incidents.length} total</span></div>{incidents.length === 0 ? <div className="empty">No active incidents. Use Simulate failure to begin the safe demo.</div> : <div className="incident-list">{incidents.map((incident) => <button className="incident-row" key={incident.incident_id} onClick={() => void inspectIncident(incident)}><span className={`severity ${incident.severity}`} /><div><strong>{incident.title}</strong><small>{incident.incident_id} · {incident.error_code || "unclassified"}</small></div><span className={`status ${incident.status}`}>{incident.status.replace("_", " ")}</span></button>)}</div>}</article></section>
    {selectedIncident && <GuidedIncident incident={selectedIncident} service={activeService} knowledge={knowledge} audit={audit} busy={Boolean(busyAction)} onStart={() => void startGuidedFlow()} onApprove={() => void decideApproval(true)} onReject={() => void decideApproval(false)} onContinue={() => void continueRecovery()} onClose={() => setSelectedIncident(null)} />}
    <footer><span>NEXUS AI · GOVERNED OPERATIONS</span><span>Backend API · 127.0.0.1:8000</span></footer>
  </main>;
}

function GuidedIncident({ incident, service, knowledge, audit, busy, onStart, onApprove, onReject, onContinue, onClose }: { incident: Incident; service?: Service; knowledge: KnowledgeResult[]; audit: AuditEvent[]; busy: boolean; onStart: () => void; onApprove: () => void; onReject: () => void; onContinue: () => void; onClose: () => void }) {
  const currentStage = lifecycleStageForIncident(incident); const currentIndex = lifecycle.findIndex(([key]) => key === currentStage);
  const awaitingApproval = incident.status === "awaiting_approval"; const canStart = incident.status === "open"; const canContinue = incident.status === "investigating" && incident.approval_status === "approved";
  return <section className="panel guided-panel"><div className="panel-heading"><div><p className="eyebrow">GUIDED INCIDENT JOURNEY</p><h3>{incident.title}</h3><small>{incident.incident_id} · {service?.service_name || incident.service_name}</small></div><button className="close" onClick={onClose}>×</button></div>
    <div className="journey">{lifecycle.map(([key, label], index) => <div className={`journey-step ${index < currentIndex ? "done" : ""} ${index === currentIndex ? "active" : ""}`} key={key}><span>{index < currentIndex ? "✓" : index + 1}</span><small>{label}</small></div>)}</div>
    <div className="guided-grid"><div className="finding-card"><p className="eyebrow">INVESTIGATION FINDINGS</p><h4>{incident.root_cause || "Awaiting investigation"}</h4><p>{incident.investigation_rationale || "The orchestrator will collect evidence and identify a probable cause."}</p><div className="finding-meta"><span>Confidence: {incident.investigation_confidence ? `${Math.round(incident.investigation_confidence * 100)}%` : "—"}</span><span>Action: {incident.recommended_action || "—"}</span></div></div><div className="finding-card"><p className="eyebrow">RUNBOOK EVIDENCE</p>{knowledge.length === 0 ? <p>No grounded context loaded.</p> : knowledge.map((item) => <div className="knowledge-item" key={item.document_id}><strong>{item.title}</strong><span>{item.snippet}</span></div>)}</div></div>
    {awaitingApproval && <div className="approval-card"><div><p className="eyebrow">GOVERNANCE GATE</p><h4>Approval required</h4><p>High-risk action: <strong>{incident.approval_action || incident.recommended_action}</strong></p></div><div className="approval-actions"><button className="primary" onClick={onApprove} disabled={busy}>Approve</button><button className="danger" onClick={onReject} disabled={busy}>Reject</button></div></div>}
    {canStart && <button className="primary compact" onClick={onStart} disabled={busy}>Start guided investigation <span>→</span></button>}{canContinue && <button className="primary compact" onClick={onContinue} disabled={busy}>Run recovery and validation <span>→</span></button>}
    {(incident.status === "recovering" || incident.status === "validating" || incident.status === "resolved") && <div className="validation-card"><p className="eyebrow">RECOVERY & VALIDATION</p><h4>{incident.validation_message || incident.recovery_outcome || "Checking service health..."}</h4><p>Service status: <strong>{service?.status || "refreshing"}</strong></p></div>}{incident.status === "escalated" && <div className="alert error">This incident was escalated. No automated recovery was performed.</div>}
    <div className="audit-card"><div className="panel-heading"><div><p className="eyebrow">AUDIT TIMELINE</p><h4>Every lifecycle transition</h4></div><span className="count">{audit.length} events</span></div>{audit.map((event) => <div className="audit-row" key={event.event_id}><span className="audit-dot" /><div><strong>{event.action.replaceAll("_", " ")}</strong><small>{new Date(event.timestamp).toLocaleTimeString()}</small></div></div>)}</div>
  </section>;
}

function Metric({ label, value, tone }: { label: string; value: number; tone: string }) { return <div className="metric"><span className={`metric-icon ${tone}`} /><div><strong>{value}</strong><small>{label}</small></div></div>; }

export default App;
