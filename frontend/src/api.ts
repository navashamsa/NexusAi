export type Service = {
  service_id: string;
  service_name: string;
  status: string;
  response_time_ms: number;
  error_count?: number;
  restart_count?: number;
  last_error?: string | null;
};

export type IncidentStatus =
  | "open"
  | "investigating"
  | "awaiting_approval"
  | "recovering"
  | "validating"
  | "resolved"
  | "escalated";

export type LifecycleStage =
  | "healthy"
  | "failed"
  | "investigating"
  | "approval"
  | "recovering"
  | "validating"
  | "resolved"
  | "escalated";

export type Incident = {
  incident_id: string;
  service_id?: string;
  service_name: string;
  title: string;
  description?: string;
  severity: string;
  status: IncidentStatus;
  error_code?: string;
  failure_type?: string;
  root_cause?: string | null;
  recommended_action?: string;
  recovery_action?: string | null;
  investigation_mode?: string | null;
  investigation_confidence?: number | null;
  investigation_uncertainty?: string | null;
  investigation_rationale?: string | null;
  recovery_outcome?: string | null;
  validation_status?: string | null;
  validation_message?: string | null;
  validation_checks?: Record<string, boolean>;
  approval_action?: string | null;
  approval_status?: string | null;
  updated_at: string;
};

export type Summary = {
  total_services: number;
  healthy: number;
  degraded: number;
  failed: number;
  recovering: number;
};

export type KnowledgeResult = {
  document_id: string;
  title: string;
  source: string;
  snippet: string;
  score: number;
};

export type InvestigationResult = {
  incident_id: string;
  mode: "demo" | "ai";
  status: string;
  probable_root_cause: string;
  confidence: number;
  uncertainty: string;
  recommended_action: string;
  rationale: string;
  knowledge_context: KnowledgeResult[];
};

export type ApprovalResult = {
  incident_id: string;
  incident_status: IncidentStatus;
  approval: {
    approval_id: string;
    action: string;
    status: "pending" | "approved" | "rejected";
    approver?: string | null;
    reason?: string | null;
  };
  message: string;
};

export type OrchestrationResult = {
  orchestration_id: string;
  status: string;
  incident_id?: string | null;
  incident_status?: IncidentStatus | null;
  stages: string[];
  investigation?: InvestigationResult | null;
  recovery?: Record<string, unknown> | null;
  validation?: Record<string, unknown> | null;
  governance?: ApprovalResult | null;
  message: string;
};

export type AuditEvent = {
  event_id: string;
  incident_id: string;
  action: string;
  details: Record<string, unknown>;
  timestamp: string;
};

export type AuditResponse = {
  incident_id: string;
  total_events: number;
  events: AuditEvent[];
};

export function lifecycleStageForIncident(incident: Incident): LifecycleStage {
  if (incident.status === "open") return "failed";
  if (incident.status === "awaiting_approval") return "approval";
  return incident.status;
}

const apiBase = import.meta.env.VITE_API_BASE_URL || "/api";

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${apiBase}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || `Request failed with ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export const api = {
  services: () => request<{ services: Service[]; total_services: number }>("/services"),
  summary: () => request<Summary>("/services/summary"),
  incidents: () => request<{ incidents: Incident[] }>("/incidents"),
  incident: (incidentId: string) => request<Incident>(`/incidents/${incidentId}`),
  scan: () => request<{ incidents: Incident[] }>("/agents/monitoring/scan", { method: "POST" }),
  injectFailure: (serviceId: string, failureType = "service_unavailable") => request<Record<string, unknown>>(
    `/services/${serviceId}/inject-failure`,
    { method: "POST", body: JSON.stringify({ failure_type: failureType }) },
  ),
  investigate: (incidentId: string) => request<InvestigationResult>(`/incidents/${incidentId}/investigate`, {
    method: "POST",
    body: JSON.stringify({ mode: "demo" }),
  }),
  knowledge: (incidentId: string) => request<{ results: KnowledgeResult[] }>(`/incidents/${incidentId}/knowledge`),
  orchestration: (incidentId?: string) => request<OrchestrationResult>("/agents/orchestration/run", {
    method: "POST",
    body: JSON.stringify(incidentId ? { incident_id: incidentId } : {}),
  }),
  approval: (incidentId: string, approved: boolean, approver: string, reason?: string) => request<ApprovalResult>(
    `/incidents/${incidentId}/approval`,
    {
      method: "POST",
      body: JSON.stringify({ approved, approver, reason }),
    },
  ),
  audit: (incidentId: string) => request<AuditResponse>(`/incidents/${incidentId}/audit`),
};
