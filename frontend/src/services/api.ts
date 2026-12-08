import type {
  ActionItem,
  DashboardStats,
  DemoSample,
  IncidentRecord,
  LocationInfo,
  SimulatorScenarioInfo,
  SimulatorSessionResponse,
  SourceConnectionInfo,
} from "../types/sahayak";

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");

export function apiUrl(path: string): string {
  return `${API_BASE}${path}`;
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(apiUrl(path), init);
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      if (err?.detail) {
        message = typeof err.detail === "string" ? err.detail : JSON.stringify(err.detail);
      }
    } catch {
      // Ignore parse error
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

export const sahayakApi = {
  getHealth: () =>
    requestJson<{ status: string; timestamp: string; sources: Record<string, SourceConnectionInfo> }>("/api/health"),

  getDashboardStats: () => requestJson<DashboardStats>("/api/dashboard/stats"),

  getSourcesStatus: () => requestJson<Record<string, SourceConnectionInfo>>("/api/sources/status"),

  getDemoSamples: () => requestJson<{ is_simulated: boolean; samples: DemoSample[] }>("/api/demo/samples"),

  listIncidents: (params?: { search?: string; priority?: string; status?: string }) => {
    const qs = new URLSearchParams();
    if (params?.search) qs.set("search", params.search);
    if (params?.priority && params.priority !== "all") qs.set("priority", params.priority);
    if (params?.status && params.status !== "all") qs.set("status", params.status);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return requestJson<IncidentRecord[]>(`/api/incidents${suffix}`);
  },

  getIncident: (incidentId: string) => requestJson<IncidentRecord>(`/api/incidents/${encodeURIComponent(incidentId)}`),

  regenerateActions: (incidentId: string, focus?: string) =>
    requestJson<ActionItem[]>(`/api/incidents/${encodeURIComponent(incidentId)}/actions`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ focus }),
    }),

  analyzeMultimodal: (formData: FormData) =>
    requestJson<IncidentRecord>("/api/incidents/analyze", {
      method: "POST",
      body: formData,
    }),

  transcribeAudio: (audioBlob: Blob, fileName: string, language: string) => {
    const fd = new FormData();
    fd.append("audio", audioBlob, fileName);
    fd.append("language", language);
    return requestJson<{ file_name: string; transcript: string; detected_language: string; mode: string }>(
      "/api/incidents/transcribe",
      { method: "POST", body: fd }
    );
  },

  updateIncident: (
    incidentId: string,
    payload: {
      clarifications?: Record<string, string>;
      additional_notes?: string;
      location?: LocationInfo;
      status?: string;
      reanalyze?: boolean;
    }
  ) =>
    requestJson<IncidentRecord>(`/api/incidents/${encodeURIComponent(incidentId)}/update`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  reviewAction: (actionId: string, reviewer_note?: string) =>
    requestJson<ActionItem>(`/api/actions/${encodeURIComponent(actionId)}/review`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reviewer_note }),
    }),

  approveAction: (actionId: string, reviewer_note?: string) =>
    requestJson<ActionItem>(`/api/actions/${encodeURIComponent(actionId)}/approve`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reviewer_note }),
    }),

  rejectAction: (actionId: string, reviewer_note?: string) =>
    requestJson<ActionItem>(`/api/actions/${encodeURIComponent(actionId)}/reject`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reviewer_note }),
    }),

  executeAction: (actionId: string, recipient?: string) =>
    requestJson<ActionItem>(`/api/actions/${encodeURIComponent(actionId)}/execute`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ recipient }),
    }),

  getSimulatorScenarios: () =>
    requestJson<{ scenarios: SimulatorScenarioInfo[] }>("/api/simulator/scenarios"),

  startSimulation: (scenario_id: string) =>
    requestJson<SimulatorSessionResponse>("/api/simulator/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ scenario_id }),
    }),

  nextSimulationEvent: (session_id: string) =>
    requestJson<SimulatorSessionResponse>("/api/simulator/next-event", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id }),
    }),

  resetSimulation: (session_id?: string, scenario_id?: string) =>
    requestJson<SimulatorSessionResponse>("/api/simulator/reset", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id, scenario_id }),
    }),
};
