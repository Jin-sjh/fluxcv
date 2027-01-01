import type {
  AdminAccountActionResponse,
  AdminAccountEventListResponse,
  AdminAccountListResponse,
  AdminCreditAdjustResponse,
  AdminCreditListResponse,
  AdminCreditTransactionListResponse,
  ClearApiKeyResponse,
  CreditBalanceResponse,
  ExperiencePoint,
  ExperienceStructureRequest,
  ExperienceStructureResponse,
  ExpressionAddRequest,
  ExpressionPatchRequest,
  ExportFormat,
  GapAnswerRequest,
  GapAnswerResponse,
  GapQuestionsRequest,
  GapQuestionsResponse,
  ImportCommitRequest,
  ImportCommitResult,
  ImportExtraction,
  ImportExtractRequest,
  ImportSourceRequest,
  ImportSuggestionTask,
  ImportSuggestionTaskCreated,
  ImportTextExtraction,
  LogoUploadResponse,
  ModelConfigData,
  ModelConfigRequest,
  ModelConfigResponse,
  PointCreate,
  PointRollback,
  PointUpdate,
  PointVersion,
  ProfilePatch,
  Project,
  ProjectCreate,
  ProjectUpdate,
  ResumeCreateRequest,
  ResumeExport,
  ResumeSelectionRequest,
  ResumeSelectionResponse,
  ResumeSnapshot,
  ResumeSource,
  ResumeSubmitRequest,
  ResumeSummary,
  ResumeUpdateRequest,
  ScenarioTemplate,
  StatusChange,
  TestConnectionRequest,
  TestConnectionResponse,
  UserProfile,
  UserProfileUpdate,
} from "@/types";
import { adminHeaders } from "@/lib/admin-token";
import { resolveApiBase } from "@/lib/api-base";
import { formatAPIErrorMessage } from "@/lib/api-error";
import { notifyCreditsChanged } from "@/lib/credits-events";
import { getSession, notifySessionExpired, sessionHeaders } from "@/lib/session";

// undefined -> localhost:8000; explicit "" -> same-origin relative paths (production behind Caddy).
const API_BASE = resolveApiBase(process.env.NEXT_PUBLIC_API_URL);

/** Which side of the backend's two-layer gate a request targets (change user-auth). */
type ApiFace = "business" | "admin" | "auth";

/** Window events the AdminTokenGate listens for (change api-access-control). */
export const ADMIN_TOKEN_REQUIRED_EVENT = "fluxcv:admin-token-required";
export const ADMIN_TOKEN_UNCONFIGURED_EVENT = "fluxcv:admin-token-unconfigured";
const ADMIN_TOKEN_NOT_CONFIGURED_CODE = "ADMIN_TOKEN_NOT_CONFIGURED";
/** auth endpoints handle their own 401 (wrong password, disabled account): no gate events. */
const AUTH_PATH_PREFIX = "/api/auth/";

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

/**
 * Every request goes through here: default headers, then caller headers, then the
 * credentials for the target face last so callers cannot override them (change user-auth).
 */
async function send(path: string, options?: RequestInit, face: ApiFace = "business"): Promise<Response> {
  const { headers: callerHeaders, ...rest } = options ?? {};
  // Normalise through Headers so a caller may pass a plain object, a Headers instance or pairs.
  const headers = new Headers({ "Content-Type": "application/json" });
  new Headers(callerHeaders).forEach((value, key) => headers.set(key, value));
  const credentials = face === "admin" ? adminHeaders() : sessionHeaders();
  Object.entries(credentials).forEach(([key, value]) => headers.set(key, value));
  return fetch(`${API_BASE}${path}`, { ...rest, headers });
}

async function toAPIError(res: Response, face: ApiFace, path: string): Promise<APIError> {
  const raw: unknown = await res.json().catch(() => ({}));
  const body: { message?: unknown; detail?: unknown; code?: string; details?: Record<string, unknown> } =
    raw !== null && typeof raw === "object" && !Array.isArray(raw)
      ? (raw as { message?: unknown; detail?: unknown; code?: string; details?: Record<string, unknown> })
      : {};
  const message = formatAPIErrorMessage(body, res.statusText, res.status);
  notifyAuthFailure(face, path, res.status, body.code);
  return new APIError(res.status, message, body.details, body.code);
}

/**
 * Gate events by face (change user-auth): the ops face keeps its admin-token events;
 * a business 401 with a saved session ends the session (SessionGate listens);
 * auth endpoints and 503 AUTH_NOT_CONFIGURED surface as plain APIError, no events.
 */
function notifyAuthFailure(face: ApiFace, path: string, status: number, code?: string): void {
  if (typeof window === "undefined") return;
  if (status === 401) {
    if (face === "auth" || path.startsWith(AUTH_PATH_PREFIX)) return;
    if (face === "admin") {
      window.dispatchEvent(new Event(ADMIN_TOKEN_REQUIRED_EVENT));
    } else if (getSession()) {
      notifySessionExpired();
    }
  } else if (status === 503 && code === ADMIN_TOKEN_NOT_CONFIGURED_CODE && face === "admin") {
    window.dispatchEvent(new Event(ADMIN_TOKEN_UNCONFIGURED_EVENT));
  }
}

async function request<T>(path: string, options?: RequestInit, face: ApiFace = "business"): Promise<T> {
  const res = await send(path, options, face);
  if (!res.ok) throw await toAPIError(res, face, path);
  return res.json();
}

function isInsufficientCredits(error: unknown): boolean {
  return (
    error instanceof APIError &&
    error.status === 402 &&
    error.code === "INSUFFICIENT_CREDITS"
  );
}

/** Billable AI calls refresh the workspace balance after success and on 402. */
async function runBillable<T>(operation: () => Promise<T>): Promise<T> {
  try {
    const result = await operation();
    notifyCreditsChanged();
    return result;
  } catch (error) {
    if (isInsufficientCredits(error)) notifyCreditsChanged();
    throw error;
  }
}

/** register 即登录：后端创建账号并直接签发会话（change user-auth） */
export interface AuthSessionResponse {
  token: string;
  user_id: string;
  username: string;
}

/** Governance action body: only include a non-blank reason (change account-governance). */
function adminAccountActionBody(userId: string, reason?: string): {
  user_id: string;
  reason?: string;
} {
  const trimmed = reason?.trim();
  return trimmed ? { user_id: userId, reason: trimmed } : { user_id: userId };
}

export const apiClient = {
  // Health
  health: () => request<{ status: string }>("/health"),

  // Auth (face "auth": 401/503 AUTH_NOT_CONFIGURED stay inline errors, no gate events)
  authLogin: (username: string, password: string) =>
    request<AuthSessionResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }, "auth"),

  authRegister: (username: string, password: string) =>
    request<AuthSessionResponse>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }, "auth"),

  authLogout: () =>
    request<{ success: boolean }>("/api/auth/logout", {
      method: "POST",
    }, "auth"),

  authChangePassword: (oldPassword: string, newPassword: string) =>
    request<{ success: boolean }>("/api/auth/change-password", {
      method: "POST",
      body: JSON.stringify({ old_password: oldPassword, new_password: newPassword }),
    }, "auth"),

  // AI availability probe (business face: login session, change user-auth task 1.6)
  getAiStatus: () =>
    request<{ has_api_key: boolean; llm_available: boolean }>("/api/ai/status", undefined, "business"),

  // Credits (business face: session identity only, change credits-billing)
  getCreditBalance: () =>
    request<CreditBalanceResponse>("/api/credits/balance", undefined, "business"),

  // Config (ops face: admin token, change api-access-control)
  getModelConfig: () =>
    request<{ success: boolean; config: ModelConfigData }>("/api/config", undefined, "admin"),

  updateModelConfig: (data: ModelConfigRequest) =>
    request<ModelConfigResponse>("/api/config", {
      method: "POST",
      body: JSON.stringify(data),
    }, "admin"),

  clearApiKey: () =>
    request<ClearApiKeyResponse>("/api/config/api-key", {
      method: "DELETE",
    }, "admin"),

  testConnection: (params?: TestConnectionRequest) =>
    request<TestConnectionResponse>(
      "/api/test-connection",
      params === undefined
        ? { method: "POST" }
        : { method: "POST", body: JSON.stringify(params) },
      "admin"
    ),

  // Admin account governance (ops face: admin token, change account-governance)
  listAdminAccounts: () =>
    request<AdminAccountListResponse>("/api/admin/accounts", undefined, "admin"),

  listAdminAccountEvents: (limit = 50) =>
    request<AdminAccountEventListResponse>(
      `/api/admin/account-events?limit=${encodeURIComponent(String(limit))}`,
      undefined,
      "admin"
    ),

  disableAdminAccount: (userId: string, reason?: string) =>
    request<AdminAccountActionResponse>(
      "/api/admin/accounts/disable",
      {
        method: "POST",
        body: JSON.stringify(adminAccountActionBody(userId, reason)),
      },
      "admin"
    ),

  enableAdminAccount: (userId: string, reason?: string) =>
    request<AdminAccountActionResponse>(
      "/api/admin/accounts/enable",
      {
        method: "POST",
        body: JSON.stringify(adminAccountActionBody(userId, reason)),
      },
      "admin"
    ),

  revokeAdminAccountSessions: (userId: string, reason?: string) =>
    request<AdminAccountActionResponse>(
      "/api/admin/accounts/revoke-sessions",
      {
        method: "POST",
        body: JSON.stringify(adminAccountActionBody(userId, reason)),
      },
      "admin"
    ),

  deleteAdminAccount: (userId: string, reason?: string) =>
    request<AdminAccountActionResponse>(
      "/api/admin/accounts/delete",
      {
        method: "POST",
        body: JSON.stringify(adminAccountActionBody(userId, reason)),
      },
      "admin"
    ),

  // Admin credit ops (ops face: admin token, change credits-billing)
  listAdminCredits: () =>
    request<AdminCreditListResponse>("/api/admin/credits", undefined, "admin"),

  listAdminCreditTransactions: (userId?: string, limit?: number) => {
    const params = new URLSearchParams();
    if (userId !== undefined) params.set("user_id", userId);
    if (limit !== undefined) params.set("limit", String(limit));
    const query = params.toString();
    return request<AdminCreditTransactionListResponse>(
      `/api/admin/credit-transactions${query ? `?${query}` : ""}`,
      undefined,
      "admin"
    );
  },

  adjustAdminCredits: (userId: string, delta: number, reason: string) =>
    request<AdminCreditAdjustResponse>(
      "/api/admin/credits/adjust",
      {
        method: "POST",
        body: JSON.stringify({ user_id: userId, delta, reason }),
      },
      "admin"
    ),

  structureExperience: (data: ExperienceStructureRequest) =>
    runBillable(() =>
      request<ExperienceStructureResponse>("/api/experience/structure", {
        method: "POST",
        body: JSON.stringify(data),
      })
    ),

  // Point library, resume snapshots and export (change core-workspace)
  listProjects: (userId: string) =>
    request<Project[]>(`/api/points/${encodeURIComponent(userId)}/projects`),

  createProject: (userId: string, data: ProjectCreate) =>
    request<Project>(`/api/points/${encodeURIComponent(userId)}/projects`, {
      method: "POST",
      body: JSON.stringify(data),
    }),

  updateProject: (userId: string, projectId: string, data: ProjectUpdate) =>
    request<Project>(
      `/api/points/${encodeURIComponent(userId)}/projects/${encodeURIComponent(projectId)}`,
      {
        method: "PATCH",
        body: JSON.stringify(data),
      }
    ),

  deleteProject: (userId: string, projectId: string) =>
    request<{ success: boolean }>(
      `/api/points/${encodeURIComponent(userId)}/projects/${encodeURIComponent(projectId)}`,
      {
        method: "DELETE",
      }
    ),

  listPoints: (userId: string, status?: string) =>
    request<ExperiencePoint[]>(
      `/api/points/${encodeURIComponent(userId)}${status ? `?status=${encodeURIComponent(status)}` : ""}`
    ),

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

  deletePoint: (userId: string, pointId: string) =>
    request<{ success: boolean }>(
      `/api/points/${encodeURIComponent(userId)}/${encodeURIComponent(pointId)}`,
      {
        method: "DELETE",
      }
    ),

  getPointHistory: (userId: string, pointId: string) =>
    request<PointVersion[]>(
      `/api/points/${encodeURIComponent(userId)}/${encodeURIComponent(pointId)}/history`
    ),

  rollbackPoint: (userId: string, pointId: string, data: PointRollback) =>
    request<ExperiencePoint>(
      `/api/points/${encodeURIComponent(userId)}/${encodeURIComponent(pointId)}/rollback`,
      {
        method: "POST",
        body: JSON.stringify(data),
      }
    ),

  addExpression: (userId: string, pointId: string, data: ExpressionAddRequest) =>
    request<ExperiencePoint>(
      `/api/points/${encodeURIComponent(userId)}/${encodeURIComponent(pointId)}/expressions`,
      {
        method: "POST",
        body: JSON.stringify(data),
      }
    ),

  patchExpression: (userId: string, pointId: string, expressionId: string, data: ExpressionPatchRequest) =>
    request<ExperiencePoint>(
      `/api/points/${encodeURIComponent(userId)}/${encodeURIComponent(pointId)}/expressions/${encodeURIComponent(expressionId)}`,
      {
        method: "PATCH",
        body: JSON.stringify(data),
      }
    ),

  deleteExpression: (userId: string, pointId: string, expressionId: string) =>
    request<ExperiencePoint>(
      `/api/points/${encodeURIComponent(userId)}/${encodeURIComponent(pointId)}/expressions/${encodeURIComponent(expressionId)}`,
      {
        method: "DELETE",
      }
    ),

  getReferenceDirections: () =>
    request<{ directions: string[] }>("/api/points/directions"),

  selectPointsByJd: (userId: string, data: ResumeSelectionRequest) =>
    runBillable(() =>
      request<ResumeSelectionResponse>(
        `/api/resume-selection/${encodeURIComponent(userId)}`,
        {
          method: "POST",
          body: JSON.stringify(data),
        }
      )
    ),

  askGapQuestions: (userId: string, data: GapQuestionsRequest) =>
    runBillable(() =>
      request<GapQuestionsResponse>(
        `/api/gap-fill/${encodeURIComponent(userId)}/questions`,
        {
          method: "POST",
          body: JSON.stringify(data),
        }
      )
    ),

  submitGapAnswer: (userId: string, data: GapAnswerRequest) =>
    runBillable(() =>
      request<GapAnswerResponse>(
        `/api/gap-fill/${encodeURIComponent(userId)}/answer`,
        {
          method: "POST",
          body: JSON.stringify(data),
        }
      )
    ),

  createResumeSnapshot: (userId: string, data: ResumeCreateRequest) =>
    request<ResumeSnapshot>(`/api/resumes/${encodeURIComponent(userId)}`, {
      method: "POST",
      body: JSON.stringify(data),
    }),

  updateResumeSnapshot: (userId: string, resumeId: string, data: ResumeUpdateRequest) =>
    request<ResumeSnapshot>(
      `/api/resumes/${encodeURIComponent(userId)}/${encodeURIComponent(resumeId)}`,
      {
        method: "PATCH",
        body: JSON.stringify(data),
      }
    ),

  submitResumeSnapshot: (userId: string, resumeId: string, data: ResumeSubmitRequest = {}) =>
    request<ResumeSnapshot>(
      `/api/resumes/${encodeURIComponent(userId)}/${encodeURIComponent(resumeId)}/submit`,
      {
        method: "POST",
        body: JSON.stringify(data),
      }
    ),

  archiveResumeSnapshot: (userId: string, resumeId: string) =>
    request<ResumeSnapshot>(
      `/api/resumes/${encodeURIComponent(userId)}/${encodeURIComponent(resumeId)}/archive`,
      { method: "POST" }
    ),

  copyResumeSnapshot: (userId: string, resumeId: string) =>
    request<ResumeSnapshot>(
      `/api/resumes/${encodeURIComponent(userId)}/${encodeURIComponent(resumeId)}/copy`,
      { method: "POST" }
    ),

  listScenarios: () => request<ScenarioTemplate[]>("/api/scenarios"),

  getProfile: (userId: string) =>
    request<UserProfile>(`/api/profile/${encodeURIComponent(userId)}`),

  updateProfile: (userId: string, data: ProfilePatch | UserProfileUpdate) =>
    request<{ success: boolean; user_id: string }>(
      `/api/profile/${encodeURIComponent(userId)}`,
      {
        method: "POST",
        body: JSON.stringify(data),
      }
    ),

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

  getResumeSource: (userId: string, resumeId: string) =>
    request<ResumeSource>(
      `/api/resumes/${encodeURIComponent(userId)}/${encodeURIComponent(resumeId)}/source`
    ),

  saveResumeSource: (userId: string, resumeId: string, content: string) =>
    request<ResumeSource>(
      `/api/resumes/${encodeURIComponent(userId)}/${encodeURIComponent(resumeId)}/source`,
      {
        method: "PUT",
        body: JSON.stringify({ content }),
      }
    ),

  exportResumeSnapshot: async (userId: string, resumeId: string, format: ExportFormat) => {
    const data = await request<ResumeExport>(
      `/api/resumes/${encodeURIComponent(userId)}/${encodeURIComponent(resumeId)}/export?format=${format}`
    );
    return data.content;
  },

  uploadLogo: async (file: File) => {
    const form = new FormData();
    form.append("file", file);
    // FormData 由浏览器自动设置 multipart boundary，不能手动加 JSON Content-Type。
    const res = await fetch(`${API_BASE}/api/uploads/logos`, {
      method: "POST",
      body: form,
      headers: sessionHeaders(),
    });
    if (!res.ok) throw await toAPIError(res, "business", "/api/uploads/logos");
    return (await res.json()) as LogoUploadResponse;
  },

  extractImportFile: async (userId: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    const path = `/api/import/${encodeURIComponent(userId)}/extract`;
    const res = await fetch(`${API_BASE}${path}`, {
      method: "POST",
      body: form,
      headers: sessionHeaders(),
    });
    if (!res.ok) throw await toAPIError(res, "business", path);
    return (await res.json()) as ImportTextExtraction;
  },

  saveImportSource: (userId: string, data: ImportSourceRequest) =>
    request<ResumeSnapshot>(`/api/import/${encodeURIComponent(userId)}/source`, {
      method: "POST",
      body: JSON.stringify(data),
    }),

  extractImportExperience: (userId: string, data: ImportExtractRequest) =>
    runBillable(() =>
      request<ImportExtraction>(`/api/import/${encodeURIComponent(userId)}/extract-experience`, {
        method: "POST",
        body: JSON.stringify(data),
      })
    ),

  createImportSuggestionTask: (userId: string, data: ImportExtractRequest) =>
    runBillable(() =>
      request<ImportSuggestionTaskCreated>(
        `/api/import/${encodeURIComponent(userId)}/suggestion-tasks`,
        {
          method: "POST",
          body: JSON.stringify(data),
        }
      )
    ),

  getImportSuggestionTask: (userId: string, taskId: string) =>
    request<ImportSuggestionTask>(
      `/api/import/${encodeURIComponent(userId)}/suggestion-tasks/${encodeURIComponent(taskId)}`
    ),

  commitImport: (userId: string, data: ImportCommitRequest) =>
    request<ImportCommitResult>(`/api/import/${encodeURIComponent(userId)}/commit`, {
      method: "POST",
      body: JSON.stringify(data),
    }),
};
