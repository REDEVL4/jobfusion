import type {
  AdminConnector,
  Application,
  ApplicationEvent,
  AsyncTask,
  CandidateDocument,
  CandidateFact,
  CandidateProfile,
  IngestionRun,
  JobDetail,
  JobSearchResponse,
  JobSummary,
  MatchResult,
  TokenResponse,
} from "@/lib/types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api";

type RequestOptions = {
  method?: string;
  body?: unknown;
  token?: string | null;
  headers?: HeadersInit;
};

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export async function apiFetch<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: options.method ?? "GET",
    headers: {
      "Content-Type": "application/json",
      ...(options.token ? { Authorization: `Bearer ${options.token}` } : {}),
      ...options.headers,
    },
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
    cache: "no-store",
  });

  if (!response.ok) {
    let message = response.statusText;
    try {
      const payload = (await response.json()) as { detail?: string };
      message = payload.detail ?? message;
    } catch {
      message = response.statusText;
    }
    throw new ApiError(response.status, message);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export const api = {
  register: (payload: { email: string; full_name: string; password: string }) =>
    apiFetch<TokenResponse>("/v1/auth/register", { method: "POST", body: payload }),
  login: (payload: { email: string; password: string }) =>
    apiFetch<TokenResponse>("/v1/auth/login", { method: "POST", body: payload }),
  me: (token: string) => apiFetch<TokenResponse["user"]>("/v1/auth/me", { token }),
  refresh: (refreshToken: string) =>
    apiFetch<TokenResponse>("/v1/auth/refresh", { method: "POST", body: { refresh_token: refreshToken } }),
  logout: (refreshToken: string) =>
    apiFetch<void>("/v1/auth/logout", { method: "POST", body: { refresh_token: refreshToken } }),
  searchJobs: (params: URLSearchParams, options?: { refresh?: boolean }) => {
    const next = new URLSearchParams(params);
    if (options?.refresh) {
      next.set("refresh", "true");
    }
    return apiFetch<JobSearchResponse>(`/v1/jobs/search?${next.toString()}`);
  },
  getJob: (jobId: string) => apiFetch<JobDetail>(`/v1/jobs/${jobId}`),
  similarJobs: (jobId: string) => apiFetch<JobSummary[]>(`/v1/jobs/${jobId}/similar`),
  savedJobs: (token: string) => apiFetch<JobSummary[]>("/v1/jobs/saved", { token }),
  saveJob: (jobId: string, token: string) => apiFetch<void>(`/v1/jobs/${jobId}/save`, { method: "POST", token }),
  unsaveJob: (jobId: string, token: string) => apiFetch<void>(`/v1/jobs/${jobId}/save`, { method: "DELETE", token }),
  getProfile: (token: string) => apiFetch<CandidateProfile>("/v1/profile", { token }),
  updateProfile: (token: string, payload: Partial<CandidateProfile>) =>
    apiFetch<CandidateProfile>("/v1/profile", { method: "PUT", body: payload, token }),
  getFacts: (token: string) => apiFetch<CandidateFact[]>("/v1/profile/facts", { token }),
  getDocuments: (token: string) => apiFetch<CandidateDocument[]>("/v1/profile/documents", { token }),
  presignUpload: (token: string, payload: { filename: string; content_type: string; label?: string }) =>
    apiFetch<{ upload_session_id: string; key: string; put_url: string; expires_in: number }>("/v1/uploads/presign", {
      method: "POST",
      body: payload,
      token,
    }),
  completeUpload: (token: string, uploadSessionId: string) =>
    apiFetch(`/v1/uploads/complete`, { method: "POST", body: { upload_session_id: uploadSessionId }, token }),
  updateDocument: (token: string, documentId: string, payload: { label?: string; is_active?: boolean }) =>
    apiFetch<CandidateDocument>(`/v1/profile/documents/${documentId}`, { method: "PATCH", body: payload, token }),
  deleteDocument: (token: string, documentId: string) =>
    apiFetch<void>(`/v1/profile/documents/${documentId}`, { method: "DELETE", token }),
  matchJob: (token: string, jobId: string) =>
    apiFetch<MatchResult>("/v1/ai/match-job", { method: "POST", body: { job_id: jobId }, token }),
  tailorResume: (
    token: string,
    payload: { profile_id: string; job_id: string; document_id?: string; style: string; target_length: string },
  ) =>
    apiFetch<{ task_id: string; status: string }>("/v1/ai/tailor-resume", { method: "POST", body: payload, token }),
  generateCoverLetter: (token: string, payload: { profile_id: string; job_id: string; document_id?: string; tone: string }) =>
    apiFetch<{ task_id: string; status: string }>("/v1/ai/generate-cover-letter", {
      method: "POST",
      body: payload,
      token,
    }),
  getTask: (token: string, taskId: string) => apiFetch<AsyncTask>(`/v1/ai/tasks/${taskId}`, { token }),
  listApplications: (token: string) => apiFetch<Application[]>("/v1/applications", { token }),
  createApplication: (token: string, payload: { job_id: string; status: string; notes?: string; reminder_at?: string }) =>
    apiFetch<Application>("/v1/applications", { method: "POST", body: payload, token }),
  updateApplication: (
    token: string,
    applicationId: string,
    payload: { status?: string; notes?: string; reminder_at?: string },
  ) =>
    apiFetch<Application>(`/v1/applications/${applicationId}`, { method: "PATCH", body: payload, token }),
  listApplicationEvents: (token: string, applicationId: string) =>
    apiFetch<ApplicationEvent[]>(`/v1/applications/${applicationId}/events`, { token }),
  listConnectors: () => apiFetch<AdminConnector[]>("/v1/admin/connectors/status"),
  updateConnector: (
    sourceSlug: string,
    payload: { display_name?: string; is_enabled?: boolean; config_json?: Record<string, unknown> },
  ) => apiFetch<AdminConnector>(`/v1/admin/connectors/${sourceSlug}`, { method: "PATCH", body: payload }),
  syncConnector: (sourceSlug: string) => apiFetch(`/v1/admin/connectors/${sourceSlug}/sync`, { method: "POST" }),
  seedDemoJobs: () => apiFetch(`/v1/admin/seed-demo-jobs`, { method: "POST" }),
  listIngestionRuns: () => apiFetch<IngestionRun[]>("/v1/admin/ingestion/runs"),
};
