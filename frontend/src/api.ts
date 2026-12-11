export type Service = {
  service_id: string;
  service_name: string;
  status: string;
  response_time_ms: number;
};

export type Incident = {
  incident_id: string;
  service_name: string;
  title: string;
  severity: string;
  status: string;
  error_code?: string;
  recommended_action?: string;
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
  scan: () => request<unknown>("/agents/monitoring/scan", { method: "POST" }),
  investigate: (incidentId: string) => request<unknown>(`/incidents/${incidentId}/investigate`, {
    method: "POST",
    body: JSON.stringify({ mode: "demo" }),
  }),
  knowledge: (incidentId: string) => request<{ results: KnowledgeResult[] }>(`/incidents/${incidentId}/knowledge`),
};
