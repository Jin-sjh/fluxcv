import type {
  ClearApiKeyResponse,
  CompleteOptimizationSessionResponse,
  CreateOptimizationSessionResponse,
  ExperiencePoint,
  ExperienceStructureRequest,
  ExperienceStructureResponse,
  ExportFormat,
  GapAnswerRequest,
  GapAnswerResponse,
  GapQuestionsRequest,
  GapQuestionsResponse,
  JDAnalysisResponse,
  MigrationResult,
  ModelConfigData,
  ModelConfigRequest,
  ModelConfigResponse,
  PointCreate,
  PointUpdate,
  Project,
  ProjectCreate,
  ResumeContent,
  ResumeCreateRequest,
  ResumeEvaluateResponse,
  ResumeExport,
  ResumeSelectionRequest,
  ResumeSelectionResponse,
  ResumeSnapshot,
  ResumeSummary,
  SendOptimizationMessageResponse,
  StatusChange,
  TestConnectionRequest,
  TestConnectionResponse,
  UserProfile,
} from "@/types";
import { adminHeaders } from "@/lib/admin-token";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

/** Window events the AdminTokenGate listens for (change api-access-control). */
export const ADMIN_TOKEN_REQUIRED_EVENT = "fluxcv:admin-token-required";
export const ADMIN_TOKEN_UNCONFIGURED_EVENT = "fluxcv:admin-token-unconfigured";
const ADMIN_TOKEN_NOT_CONFIGURED_CODE = "ADMIN_TOKEN_NOT_CONFIGURED";

export class APIError extends Error {
  status: number;
  code?: string;
  details?: Record<string, unknown>;
  constructor(status: number, message: string, details?: Record<string, unknown>, code?: string) {
    super(message);
    this.name = "APIError";
    this.status = status;
    this.details = details;
    this.code = code;
  }
}

/** Every request goes through here: caller headers merged, admin token last so callers cannot override it. */
async function send(path: string, options?: RequestInit): Promise<Response> {
  const { headers: callerHeaders, ...rest } = options ?? {};
  // Normalise through Headers so a caller may pass a plain object, a Headers instance or pairs.
  const headers = new Headers({ "Content-Type": "application/json" });
  new Headers(callerHeaders).forEach((value, key) => headers.set(key, value));
  Object.entries(adminHeaders()).forEach(([key, value]) => headers.set(key, value));
  return fetch(`${API_BASE}${path}`, { ...rest, headers });
}

async function toAPIError(res: Response): Promise<APIError> {
  const body = (await res.json().catch(() => ({}))) as {
    message?: string;
    detail?: string;
    code?: string;
    details?: Record<string, unknown>;
  };
  const message = body.message || body.detail || res.statusText || `HTTP ${res.status}`;
  notifyAuthFailure(res.status, body.code);
  return new APIError(res.status, message, body.details, body.code);
}

function notifyAuthFailure(status: number, code?: string): void {
  if (typeof window === "undefined") return;
  if (status === 401) {
    window.dispatchEvent(new Event(ADMIN_TOKEN_REQUIRED_EVENT));
  } else if (status === 503 && code === ADMIN_TOKEN_NOT_CONFIGURED_CODE) {
    window.dispatchEvent(new Event(ADMIN_TOKEN_UNCONFIGURED_EVENT));
  }
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await send(path, options);
  if (!res.ok) throw await toAPIError(res);
  return res.json();
}

async function requestBlob(path: string, options?: RequestInit): Promise<Blob> {
  const res = await send(path, options);
  if (!res.ok) throw await toAPIError(res);
  return res.blob();
}

export const apiClient = {
  // Health
  health: () => request<{ status: string }>("/health"),

  // Config
  getModelConfig: () =>
    request<{ success: boolean; config: ModelConfigData }>("/api/config"),

  updateModelConfig: (data: ModelConfigRequest) =>
    request<ModelConfigResponse>("/api/config", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  clearApiKey: () =>
    request<ClearApiKeyResponse>("/api/config/api-key", {
      method: "DELETE",
    }),

  testConnection: (params?: TestConnectionRequest) =>
    request<TestConnectionResponse>(
      "/api/test-connection",
      params === undefined
        ? { method: "POST" }
        : { method: "POST", body: JSON.stringify(params) }
    ),

  // Profile
  getAllProfiles: () =>
    request<{ profiles: Array<{ user_id: string; [key: string]: unknown }> }>("/api/profiles"),

  getProfile: (userId: string) =>
    request<Record<string, unknown>>(`/api/profile/${userId}`),

  updateProfile: (userId: string, profile: unknown) =>
    request<Record<string, unknown>>(`/api/profile/${userId}`, {
      method: "POST",
      body: JSON.stringify(profile),
    }),

  deleteProfile: (userId: string) =>
    request<Record<string, unknown>>(`/api/profile/${userId}`, { method: "DELETE" }),

  // Experience
  getExperiences: (userId: string) =>
    request<Record<string, unknown>>(`/api/experience/${userId}`),

  addExperience: (userId: string, experience: unknown) =>
    request<Record<string, unknown>>(`/api/experience/${userId}`, {
      method: "POST",
      body: JSON.stringify(experience),
    }),

  deleteExperience: (userId: string, experienceId: string) =>
    request<Record<string, unknown>>(`/api/experience/${userId}/${experienceId}`, {
      method: "DELETE",
    }),

  structureExperience: (data: ExperienceStructureRequest) =>
    request<ExperienceStructureResponse>("/api/experience/structure", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  // Chat
  extractStar: (data: unknown) =>
    request<Record<string, unknown>>("/api/chat/extract-star", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  // JD
  analyzeJd: (jdText: string, userId?: string) =>
    request<JDAnalysisResponse | { error: string }>("/api/jd/analyze", {
      method: "POST",
      body: JSON.stringify({ jd_text: jdText, user_id: userId }),
    }),

  // Match
  matchExperiences: (data: unknown) =>
    request<Record<string, unknown>>("/api/match/experiences", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  matchSkills: (data: unknown) =>
    request<Record<string, unknown>>("/api/match/skills", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  matchComprehensive: (data: unknown) =>
    request<Record<string, unknown>>("/api/match/comprehensive", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  // Resume
  generateResume: (profile: UserProfile | unknown, jdText: string, userId?: string) =>
    request<ResumeContent | { error: string }>("/api/resume/generate", {
      method: "POST",
      body: JSON.stringify({
        user_profile: profile,
        jd_text: jdText,
        user_id: userId,
      }),
    }),

  evaluateResume: (data: unknown) =>
    request<ResumeEvaluateResponse>("/api/resume/evaluate", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  // Gap
  identifyGaps: (data: unknown) =>
    request<Record<string, unknown>>("/api/gap/identify", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  getGapQuestions: (data: unknown) =>
    request<Record<string, unknown>>("/api/gap/questions", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  fillGap: (data: unknown) =>
    request<Record<string, unknown>>("/api/gap/fill", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  // Optimization
  createOptimizationSession: (data: unknown) =>
    request<CreateOptimizationSessionResponse>("/api/optimization/session/create", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  sendOptimizationMessage: (data: unknown) =>
    request<SendOptimizationMessageResponse>("/api/optimization/session/message", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  completeOptimizationSession: (data: unknown) =>
    request<CompleteOptimizationSessionResponse>("/api/optimization/session/complete", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  skipOptimizationTask: (sessionId: string, data?: unknown) =>
    request<Record<string, unknown>>(`/api/optimization/session/${sessionId}/skip`, {
      method: "POST",
      body: JSON.stringify(data),
    }),

  getOptimizationSession: (sessionId: string) =>
    request<Record<string, unknown>>(`/api/optimization/session/${sessionId}`),

  // Export
  exportPdf: (userId: string, jdText: string, template?: string) =>
    requestBlob("/api/resume/export-pdf", {
      method: "POST",
      body: JSON.stringify({
        user_id: userId,
        jd_text: jdText,
        template: template || "standard",
      }),
    }),

  exportResume: (resumeContent: unknown, format: string, userId?: string) =>
    requestBlob("/api/resume/export", {
      method: "POST",
      body: JSON.stringify({
        resume_content: resumeContent,
        format,
        user_id: userId,
      }),
    }),

  // Point library, resume snapshots and export (change core-workspace)
  listProjects: (userId: string) =>
    request<Project[]>(`/api/points/${encodeURIComponent(userId)}/projects`),

  createProject: (userId: string, data: ProjectCreate) =>
    request<Project>(`/api/points/${encodeURIComponent(userId)}/projects`, {
      method: "POST",
      body: JSON.stringify(data),
    }),

  listPoints: (userId: string) =>
    request<ExperiencePoint[]>(`/api/points/${encodeURIComponent(userId)}`),

  createPoint: (userId: string, data: PointCreate) =>
    request<ExperiencePoint>(`/api/points/${encodeURIComponent(userId)}`, {
      method: "POST",
      body: JSON.stringify(data),
    }),

  updatePoint: (userId: string, pointId: string, data: PointUpdate) =>
    request<ExperiencePoint>(
      `/api/points/${encodeURIComponent(userId)}/${encodeURIComponent(pointId)}`,
      {
        method: "PATCH",
        body: JSON.stringify(data),
      }
    ),

  changePointStatus: (userId: string, pointId: string, data: StatusChange) =>
    request<ExperiencePoint>(
      `/api/points/${encodeURIComponent(userId)}/${encodeURIComponent(pointId)}/status`,
      {
        method: "POST",
        body: JSON.stringify(data),
      }
    ),

  selectPointsByJd: (userId: string, data: ResumeSelectionRequest) =>
    request<ResumeSelectionResponse>(
      `/api/resume-selection/${encodeURIComponent(userId)}`,
      {
        method: "POST",
        body: JSON.stringify(data),
      }
    ),

  askGapQuestions: (userId: string, data: GapQuestionsRequest) =>
    request<GapQuestionsResponse>(
      `/api/gap-fill/${encodeURIComponent(userId)}/questions`,
      {
        method: "POST",
        body: JSON.stringify(data),
      }
    ),

  submitGapAnswer: (userId: string, data: GapAnswerRequest) =>
    request<GapAnswerResponse>(
      `/api/gap-fill/${encodeURIComponent(userId)}/answer`,
      {
        method: "POST",
        body: JSON.stringify(data),
      }
    ),

  migratePoints: (userId: string) =>
    request<MigrationResult>(`/api/points/${encodeURIComponent(userId)}/migrate`, {
      method: "POST",
    }),

  createResumeSnapshot: (userId: string, data: ResumeCreateRequest) =>
    request<ResumeSnapshot>(`/api/resumes/${encodeURIComponent(userId)}`, {
      method: "POST",
      body: JSON.stringify(data),
    }),

  listResumeSnapshots: (userId: string) =>
    request<ResumeSummary[]>(`/api/resumes/${encodeURIComponent(userId)}`),

  getResumeSnapshot: (userId: string, resumeId: string) =>
    request<ResumeSnapshot>(
      `/api/resumes/${encodeURIComponent(userId)}/${encodeURIComponent(resumeId)}`
    ),

  deleteResumeSnapshot: (userId: string, resumeId: string) =>
    request<{ success: boolean; id: string }>(
      `/api/resumes/${encodeURIComponent(userId)}/${encodeURIComponent(resumeId)}`,
      { method: "DELETE" }
    ),

  exportResumeSnapshot: async (userId: string, resumeId: string, format: ExportFormat) => {
    const data = await request<ResumeExport>(
      `/api/resumes/${encodeURIComponent(userId)}/${encodeURIComponent(resumeId)}/export?format=${format}`
    );
    return data.content;
  },
};
