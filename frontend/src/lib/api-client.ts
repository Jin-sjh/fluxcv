const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export class APIError extends Error {
  status: number;
  details?: Record<string, unknown>;
  constructor(status: number, message: string, details?: Record<string, unknown>) {
    super(message);
    this.name = "APIError";
    this.status = status;
    this.details = details;
  }
}

export interface UserProfile {
  basic_info: {
    name: string;
    phone: string;
    email: string;
    [key: string]: unknown;
  };
  education: unknown[];
  honors: unknown[];
  skills?: string[];
  target_positions?: string[];
  [key: string]: unknown;
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...options?.headers },
    ...options,
  });
  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new APIError(
      res.status,
      error.detail || error.message || `HTTP ${res.status}`,
      error.details
    );
  }
  return res.json();
}

async function requestBlob(path: string, options?: RequestInit): Promise<Blob> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...options?.headers },
    ...options,
  });
  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || error.message || `HTTP ${res.status}`);
  }
  return res.blob();
}

export const apiClient = {
  // Health
  health: () => request<{ status: string }>("/health"),

  // Config
  getModelConfig: () =>
    request<{
      success: boolean;
      config: {
        base_url: string;
        default_model: string;
        instructor_model: string;
        has_api_key: boolean;
      };
    }>("/api/config"),

  updateModelConfig: (data: {
    api_key: string;
    base_url: string;
    default_model: string;
    instructor_model: string;
  }) =>
    request<{ success: boolean; message: string }>("/api/config", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  testConnection: (data: {
    api_key?: string;
    base_url: string;
    model: string;
  }) =>
    request<{ success: boolean; response?: string; error?: string }>(
      "/api/test-connection",
      { method: "POST", body: JSON.stringify(data) }
    ),

  // Profile
  getAllProfiles: () =>
    request<{ profiles: any[] }>("/api/profiles"),

  getProfile: (userId: string) =>
    request<any>(`/api/profile/${userId}`),

  updateProfile: (userId: string, profile: any) =>
    request<any>(`/api/profile/${userId}`, {
      method: "POST",
      body: JSON.stringify(profile),
    }),

  deleteProfile: (userId: string) =>
    request<any>(`/api/profile/${userId}`, { method: "DELETE" }),

  // Experience
  getExperiences: (userId: string) =>
    request<any>(`/api/experience/${userId}`),

  addExperience: (userId: string, experience: any) =>
    request<any>(`/api/experience/${userId}`, {
      method: "POST",
      body: JSON.stringify(experience),
    }),

  deleteExperience: (userId: string, experienceId: string) =>
    request<any>(`/api/experience/${userId}/${experienceId}`, {
      method: "DELETE",
    }),

  structureExperience: (data: any) =>
    request<any>("/api/experience/structure", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  // Chat
  extractStar: (data: any) =>
    request<any>("/api/chat/extract-star", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  // JD
  analyzeJd: (jdText: string, userId?: string) =>
    request<any>("/api/jd/analyze", {
      method: "POST",
      body: JSON.stringify({ jd_text: jdText, user_id: userId }),
    }),

  // Match
  matchExperiences: (data: any) =>
    request<any>("/api/match/experiences", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  matchSkills: (data: any) =>
    request<any>("/api/match/skills", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  matchComprehensive: (data: any) =>
    request<any>("/api/match/comprehensive", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  // Resume
  generateResume: (profile: any, jdText: string, userId?: string) =>
    request<any>("/api/resume/generate", {
      method: "POST",
      body: JSON.stringify({
        user_profile: profile,
        jd_text: jdText,
        user_id: userId,
      }),
    }),

  evaluateResume: (data: any) =>
    request<any>("/api/resume/evaluate", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  // Gap
  identifyGaps: (data: any) =>
    request<any>("/api/gap/identify", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  getGapQuestions: (data: any) =>
    request<any>("/api/gap/questions", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  fillGap: (data: any) =>
    request<any>("/api/gap/fill", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  // Optimization
  createOptimizationSession: (data: any) =>
    request<any>("/api/optimization/session/create", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  sendOptimizationMessage: (data: any) =>
    request<any>("/api/optimization/session/message", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  completeOptimizationSession: (data: any) =>
    request<any>("/api/optimization/session/complete", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  skipOptimizationTask: (sessionId: string, data?: any) =>
    request<any>(`/api/optimization/session/${sessionId}/skip`, {
      method: "POST",
      body: JSON.stringify(data),
    }),

  getOptimizationSession: (sessionId: string) =>
    request<any>(`/api/optimization/session/${sessionId}`),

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

  exportResume: (resumeContent: any, format: string, userId?: string) =>
    requestBlob("/api/resume/export", {
      method: "POST",
      body: JSON.stringify({
        resume_content: resumeContent,
        format,
        user_id: userId,
      }),
    }),
};
