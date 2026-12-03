import type {
  AgentChatResponse,
  Candidate,
  CandidatePreferences,
  Conversation,
  EvaluationReport,
  HealthStatus,
  Job,
  JobSearchResponse,
  RecommendationResponse,
  ResumeParseResponse,
  SavedJob,
} from "@/types";

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost:8000";

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) {
        message = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
      }
    } catch {
      // ignore parse failure
    }
    throw new Error(message);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export const api = {
  getHealth: () => apiFetch<HealthStatus>("/health"),

  listCandidates: () => apiFetch<Candidate[]>("/api/v1/candidates"),
  createCandidate: (payload: { full_name?: string; email?: string }) =>
    apiFetch<Candidate>("/api/v1/candidates", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getCandidate: (id: string) => apiFetch<Candidate>(`/api/v1/candidates/${id}`),
  updateCandidateProfile: (id: string, payload: Record<string, unknown>) =>
    apiFetch<Candidate>(`/api/v1/candidates/${id}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  uploadResume: (candidateId: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return apiFetch<ResumeParseResponse>(`/api/v1/candidates/${candidateId}/resume`, {
      method: "POST",
      body: form,
    });
  },

  getPreferences: (candidateId: string) =>
    apiFetch<CandidatePreferences>(`/api/v1/preferences/${candidateId}`),
  updatePreferences: (candidateId: string, payload: Record<string, unknown>) =>
    apiFetch<CandidatePreferences>(`/api/v1/preferences/${candidateId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  clearPreferences: (candidateId: string) =>
    apiFetch<CandidatePreferences>(`/api/v1/preferences/${candidateId}`, {
      method: "DELETE",
    }),

  searchJobs: (params: Record<string, string | number | undefined>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "" && v !== "any") {
        qs.set(k, String(v));
      }
    });
    return apiFetch<JobSearchResponse>(`/api/v1/jobs/search?${qs.toString()}`);
  },
  getJob: (jobId: string) => apiFetch<Job>(`/api/v1/jobs/${jobId}`),
  importJobsCsv: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return apiFetch<{
      total_rows: number;
      inserted: number;
      updated: number;
      skipped_duplicates: number;
      embeddings_generated: number;
    }>("/api/v1/jobs/import", {
      method: "POST",
      body: form,
    });
  },

  getRecommendations: (payload: {
    candidate_id: string;
    query?: string;
    filters?: Record<string, unknown>;
    limit?: number;
    include_llm_explanations?: boolean;
  }) =>
    apiFetch<RecommendationResponse>("/api/v1/recommendations", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listSavedJobs: (candidateId: string) =>
    apiFetch<SavedJob[]>(`/api/v1/saved-jobs/${candidateId}`),
  saveJob: (payload: {
    candidate_id: string;
    job_id: string;
    match_score?: number;
    notes?: string;
  }) =>
    apiFetch<SavedJob>("/api/v1/saved-jobs", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteSavedJob: (savedJobId: string) =>
    apiFetch<void>(`/api/v1/saved-jobs/${savedJobId}`, {
      method: "DELETE",
    }),

  agentChat: (payload: {
    candidate_id: string;
    conversation_id?: string | null;
    message: string;
  }) =>
    apiFetch<AgentChatResponse>("/api/v1/agent/chat", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  listConversations: (candidateId: string) =>
    apiFetch<Conversation[]>(`/api/v1/agent/candidates/${candidateId}/conversations`),

  getEvaluationMetrics: () => apiFetch<EvaluationReport>("/api/v1/evaluation/metrics"),
  runEvaluation: () =>
    apiFetch<EvaluationReport>("/api/v1/evaluation/run", {
      method: "POST",
    }),
};
