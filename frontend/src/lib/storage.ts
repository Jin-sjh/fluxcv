/**
 * Local storage utilities for user data management.
 * Stores user data in localStorage with JSON serialization.
 */

const STORAGE_PREFIX = "fluxcv_";
const USERS_KEY = `${STORAGE_PREFIX}users`;
const CURRENT_USER_KEY = `${STORAGE_PREFIX}current_user`;

// ==================== Types ====================

export interface BasicInfo {
  name: string;
  phone: string;
  email: string;
  gender?: string;
  date_of_birth?: string;
  location?: string;
  github?: string;
  linkedin?: string;
  website?: string;
  summary?: string;
}

export interface Education {
  school: string;
  degree: string;
  major: string;
  start_date: string;
  end_date: string;
  gpa?: string;
  highlights?: string[];
}

export interface Experience {
  id: string;
  type: string;
  title: string;
  organization: string;
  start_date: string;
  end_date: string;
  description: string;
  situation?: string;
  task?: string;
  action?: string;
  result?: string;
  skills?: string[];
  tags?: string[];
}

export interface Honor {
  title: string;
  date: string;
  level?: string;
  description?: string;
}

export interface UserProfile {
  basic_info: BasicInfo;
  education: Education[];
  honors: Honor[];
  skills?: string[];
  target_positions?: string[];
}

export interface UserData {
  user_id: string;
  user_profile: UserProfile;
  experiences: Experience[];
  created_at: string;
  updated_at: string;
}

export interface OptimizationTask {
  id: string;
  type: string;
  title: string;
  description: string;
  priority: "high" | "medium" | "low";
  status: "pending" | "in_progress" | "completed" | "skipped";
  suggestions?: string[];
  result?: string;
}

export interface ResumeOptimizationSession {
  session_id: string;
  resume_content: ResumeContent;
  tasks: OptimizationTask[];
  current_task_index: number;
  messages: ChatMessage[];
  created_at: string;
  status: "active" | "completed" | "abandoned";
}

export interface ChatMessage {
  role: "user" | "assistant" | "system";
  content: string;
  timestamp: string;
}

export interface ChatMessageExtended extends ChatMessage {
  task?: OptimizationTask;
  isStreaming?: boolean;
}

export interface ResumeContent {
  basic_info?: BasicInfo;
  education?: Education[];
  experiences?: Experience[];
  honors?: Honor[];
  skills?: string[];
  summary?: string;
  objective?: string;
}

// ==================== Helper ====================

function getStorageKey(userId: string): string {
  return `${STORAGE_PREFIX}user_${userId}`;
}

// ==================== User CRUD ====================

export function getAllUserIds(): string[] {
  try {
    const data = localStorage.getItem(USERS_KEY);
    return data ? JSON.parse(data) : [];
  } catch {
    return [];
  }
}

function saveUserIds(ids: string[]): void {
  localStorage.setItem(USERS_KEY, JSON.stringify(ids));
}

export function getCurrentUserId(): string | null {
  return localStorage.getItem(CURRENT_USER_KEY);
}

export function setCurrentUserId(userId: string): void {
  localStorage.setItem(CURRENT_USER_KEY, userId);
}

export function loadUserData(userId?: string): UserData | null {
  const id = userId || getCurrentUserId();
  if (!id) return null;
  try {
    const data = localStorage.getItem(getStorageKey(id));
    return data ? JSON.parse(data) : null;
  } catch {
    return null;
  }
}

export function saveUserData(data: UserData): void {
  const ids = getAllUserIds();
  if (!ids.includes(data.user_id)) {
    ids.push(data.user_id);
    saveUserIds(ids);
  }
  data.updated_at = new Date().toISOString();
  localStorage.setItem(getStorageKey(data.user_id), JSON.stringify(data));
}

export function createNewUser(name?: string): UserData {
  const userId = `user_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
  const userData: UserData = {
    user_id: userId,
    user_profile: {
      basic_info: {
        name: name || "",
        phone: "",
        email: "",
      },
      education: [],
      honors: [],
      skills: [],
      target_positions: [],
    },
    experiences: [],
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
  };
  saveUserData(userData);
  setCurrentUserId(userId);
  return userData;
}

export function deleteUserData(userId: string): void {
  localStorage.removeItem(getStorageKey(userId));
  const ids = getAllUserIds().filter((id) => id !== userId);
  saveUserIds(ids);
  if (getCurrentUserId() === userId) {
    localStorage.removeItem(CURRENT_USER_KEY);
  }
}

export function getUserSummary(userId: string): {
  userId: string;
  name: string;
  experienceCount: number;
  updatedAt: string;
} | null {
  const data = loadUserData(userId);
  if (!data) return null;
  return {
    userId,
    name: data.user_profile?.basic_info?.name || "未命名用户",
    experienceCount: data.experiences?.length || 0,
    updatedAt: data.updated_at,
  };
}

// ==================== Import / Export ====================

export function exportUserData(userId?: string): string {
  const data = loadUserData(userId);
  if (!data) throw new Error("No user data found");
  return JSON.stringify(data, null, 2);
}

export function importUserData(jsonString: string): UserData {
  const data = JSON.parse(jsonString) as UserData;
  if (!data.user_id || !data.user_profile) {
    throw new Error("Invalid user data format");
  }
  saveUserData(data);
  return data;
}
