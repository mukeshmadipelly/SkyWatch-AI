import type {
  AnalystAnswer,
  Catalog,
  CoverageInfo,
  EventItem,
  FrameDetail,
  FrameSummary,
  IncidentBundle,
  IncidentItem,
  NotificationItem,
  RunListItem,
  RunReport,
  RunSnapshot,
  VisitItem,
} from "./types";

let csrfToken = "";

export function setCsrfToken(token: string) {
  csrfToken = token;
}

async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(init.headers as Record<string, string> | undefined),
  };
  if (csrfToken && init.method && init.method !== "GET") {
    headers["X-CSRF-Token"] = csrfToken;
  }
  const resp = await fetch(path, {
    ...init,
    headers,
    credentials: "include",
  });
  if (!resp.ok) {
    let msg = `Request failed (${resp.status})`;
    try {
      const err = await resp.json();
      msg = err?.detail?.message || err?.message || msg;
    } catch {
      // ignore json parse error
    }
    throw new Error(msg);
  }
  return resp.json() as Promise<T>;
}

export async function bootstrapSession(): Promise<{ session_id: string; csrf_token: string }> {
  const res = await apiFetch<{ session_id: string; csrf_token: string }>("/api/v1/sessions", {
    method: "POST",
    body: JSON.stringify({}),
  });
  setCsrfToken(res.csrf_token);
  return res;
}

export function fetchCatalog(): Promise<Catalog> {
  return apiFetch("/api/v1/catalog");
}

export function fetchRuns(): Promise<{ items: RunListItem[] }> {
  return apiFetch("/api/v1/runs");
}

export function createRun(payload: {
  mode?: "simulation" | "recorded";
  template_id: string;
  start_at?: string;
  seed?: number;
  parameters?: Record<string, unknown>;
}): Promise<{ run_id: string; snapshot: RunSnapshot }> {
  return apiFetch("/api/v1/runs", { method: "POST", body: JSON.stringify(payload) });
}

export function fetchSnapshot(runId: string): Promise<RunSnapshot> {
  return apiFetch(`/api/v1/runs/${runId}/snapshot`);
}

export function controlRun(
  runId: string,
  action: "play" | "pause" | "set_speed",
  speed?: 1 | 10 | 30
): Promise<{ run_id: string; revision: number; snapshot: RunSnapshot }> {
  return apiFetch(`/api/v1/runs/${runId}/controls`, {
    method: "POST",
    body: JSON.stringify(speed ? { action, speed } : { action }),
  });
}

export function stepRun(runId: string, steps = 1): Promise<{ processed: number; snapshot: RunSnapshot }> {
  return apiFetch(`/api/v1/runs/${runId}/step?steps=${steps}`, { method: "POST" });
}

export function fetchFrames(
  runId: string,
  params: Record<string, string | number | undefined> = {}
): Promise<{ items: FrameSummary[]; total: number; limit: number; offset: number }> {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== "") qs.set(k, String(v));
  });
  return apiFetch(`/api/v1/runs/${runId}/frames?${qs.toString()}`);
}

export function fetchFrameDetail(runId: string, frameId: string): Promise<FrameDetail> {
  return apiFetch(`/api/v1/runs/${runId}/frames/${frameId}`);
}

export function fetchEvents(
  runId: string,
  params: Record<string, string | number | undefined> = {}
): Promise<{ items: EventItem[]; total: number }> {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== "") qs.set(k, String(v));
  });
  return apiFetch(`/api/v1/runs/${runId}/events?${qs.toString()}`);
}

export function fetchIncidents(
  runId: string,
  params: Record<string, string | undefined> = {}
): Promise<{ items: IncidentItem[]; total: number }> {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v) qs.set(k, v);
  });
  return apiFetch(`/api/v1/runs/${runId}/incidents?${qs.toString()}`);
}

export function fetchIncidentEvidence(runId: string, incidentId: string): Promise<IncidentBundle> {
  return apiFetch(`/api/v1/runs/${runId}/incidents/${incidentId}/evidence`);
}

export function acknowledgeIncident(
  runId: string,
  incidentId: string,
  changeId: string
): Promise<{ incident_id: string; review_state: string }> {
  return apiFetch(`/api/v1/runs/${runId}/incidents/${incidentId}/acknowledgement`, {
    method: "PUT",
    body: JSON.stringify({ change_id: changeId }),
  });
}

export function fetchVisits(runId: string): Promise<{ items: VisitItem[] }> {
  return apiFetch(`/api/v1/runs/${runId}/visits`);
}

export function fetchCoverage(runId: string): Promise<CoverageInfo> {
  return apiFetch(`/api/v1/runs/${runId}/coverage`);
}

export function requestSummary(runId: string): Promise<AnalystAnswer> {
  return apiFetch(`/api/v1/runs/${runId}/summary`, {
    method: "POST",
    body: JSON.stringify({ scope: "current_run" }),
  });
}

export function askQuestion(
  runId: string,
  question: string,
  priorAnswerId?: string
): Promise<AnalystAnswer> {
  return apiFetch(`/api/v1/runs/${runId}/questions`, {
    method: "POST",
    body: JSON.stringify({ question, prior_answer_id: priorAnswerId || null }),
  });
}

export function fetchReport(runId: string, date?: string): Promise<RunReport> {
  const qs = date ? `?date=${encodeURIComponent(date)}` : "";
  return apiFetch(`/api/v1/runs/${runId}/report${qs}`);
}

export function fetchNotifications(runId: string): Promise<{ items: NotificationItem[]; unread: number }> {
  return apiFetch(`/api/v1/runs/${runId}/notifications`);
}

export function markNotificationsRead(runId: string): Promise<{ marked_read: number }> {
  return apiFetch(`/api/v1/runs/${runId}/notifications/read`, { method: "POST" });
}

export function analyzeUploadedFrames(payload: {
  filename: string;
  question: string;
  frames: { offset_s: number; data_url: string }[];
}): Promise<{
  mode: "ai" | "template" | "unavailable";
  blocked: boolean;
  filename: string;
  frame_count: number;
  analysis: string;
  limitations: string;
}> {
  return apiFetch("/api/v1/analyze-upload", { method: "POST", body: JSON.stringify(payload) });
}
