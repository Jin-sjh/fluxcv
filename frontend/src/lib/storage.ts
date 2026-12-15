/**
 * 本地用户数据存储（localStorage）。
 *
 * 与页面的约定（I-009 的修复）：
 * - 类型以 `@/types` 为准，本文件只做再导出，不再维护旧版本的副本；
 * - 所有读写函数都是 async，调用方使用 await；
 * - saveUserData(userId, patch) 只覆盖 patch 中给出的字段。
 */

import type {
  ResumeContent,
  ResumeEvaluation,
  ResumeOptimizationSession,
  UserProfile,
} from "@/types";

export type {
  BasicInfo,
  ChatMessage,
  ChatMessageExtended,
  Education,
  Experience,
  OptimizationTask,
  ResumeContent,
  ResumeEvaluation,
  ResumeOptimizationSession,
  UserProfile,
} from "@/types";

const STORAGE_PREFIX = "fluxcv_";
const USERS_KEY = `${STORAGE_PREFIX}users`;
const CURRENT_USER_KEY = `${STORAGE_PREFIX}current_user`;

// ==================== 数据结构 ====================

export interface JDMatchResult {
  score: number;
  suggestions: string[];
  keywords: string[];
  matched_keywords: string[];
  unmatched_keywords: string[];
  detailed_suggestions: unknown[];
}

export interface JDInfo {
  content: string;
  timestamp: string;
}

export interface JDRecord {
  id: string;
  job_title?: string;
  content: string;
  timestamp: string;
  match_result?: JDMatchResult;
}

export interface UserData {
  user_id: string;
  user_profile: UserProfile;
  jd_info?: JDInfo;
  match_result?: JDMatchResult;
  jd_list?: JDRecord[];
  generated_resume?: ResumeContent;
  resume_evaluation?: ResumeEvaluation;
  optimization_session?: ResumeOptimizationSession;
  created_at: string;
  updated_at: string;
}

/** 保存时可以只给出要改的字段 */
export type UserDataPatch = Partial<Omit<UserData, "user_id" | "created_at" | "updated_at">>;

export interface UserSummary {
  user_id: string;
  name: string;
  has_data: boolean;
  exp_count: number;
  edu_count: number;
  honor_count: number;
  updated_at: string;
}

// ==================== 内部工具 ====================

function hasStorage(): boolean {
  return typeof window !== "undefined" && typeof window.localStorage !== "undefined";
}

function getStorageKey(userId: string): string {
  return `${STORAGE_PREFIX}user_${userId}`;
}

function readJson<T>(key: string): T | null {
  if (!hasStorage()) return null;
  try {
    const raw = window.localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : null;
  } catch {
    return null;
  }
}

function writeIds(ids: string[]): void {
  if (!hasStorage()) return;
  window.localStorage.setItem(USERS_KEY, JSON.stringify(ids));
}

function blankProfile(userId: string, name = ""): UserProfile {
  return {
    user_id: userId,
    basic_info: { name, phone: "", email: "" },
    education: [],
    experiences: [],
    honors: [],
    skills: [],
  };
}

function blankUser(userId: string, name = ""): UserData {
  const now = new Date().toISOString();
  return {
    user_id: userId,
    user_profile: blankProfile(userId, name),
    created_at: now,
    updated_at: now,
  };
}

// ==================== 当前用户 ====================

export function getCurrentUserId(): string | null {
  return hasStorage() ? window.localStorage.getItem(CURRENT_USER_KEY) : null;
}

export function setCurrentUserId(userId: string): void {
  if (hasStorage()) window.localStorage.setItem(CURRENT_USER_KEY, userId);
}

// ==================== 用户 CRUD ====================

export async function getAllUserIds(): Promise<string[]> {
  return readJson<string[]>(USERS_KEY) ?? [];
}

export async function loadUserData(userId?: string): Promise<UserData | null> {
  const id = userId || getCurrentUserId();
  if (!id) return null;
  return readJson<UserData>(getStorageKey(id));
}

/**
 * 合并保存：只覆盖 patch 里的字段。用户不存在时先创建一条空记录。
 */
export async function saveUserData(userId: string, patch: UserDataPatch = {}): Promise<UserData> {
  if (!hasStorage()) throw new Error("localStorage is not available");
  const existing = (await loadUserData(userId)) ?? blankUser(userId);
  const next: UserData = {
    ...existing,
    ...patch,
    user_id: userId,
    updated_at: new Date().toISOString(),
  };
  const ids = await getAllUserIds();
  if (!ids.includes(userId)) writeIds([...ids, userId]);
  window.localStorage.setItem(getStorageKey(userId), JSON.stringify(next));
  return next;
}

export async function createNewUser(name?: string): Promise<string> {
  const userId = `user_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
  await saveUserData(userId, { user_profile: blankProfile(userId, name || "") });
  setCurrentUserId(userId);
  return userId;
}

export async function deleteUserData(userId: string): Promise<void> {
  if (!hasStorage()) return;
  window.localStorage.removeItem(getStorageKey(userId));
  writeIds((await getAllUserIds()).filter((id) => id !== userId));
  if (getCurrentUserId() === userId) window.localStorage.removeItem(CURRENT_USER_KEY);
}

/** 永远返回一条摘要；没有数据的用户 has_data 为 false，计数为 0。 */
export async function getUserSummary(userId: string): Promise<UserSummary> {
  const data = await loadUserData(userId);
  const profile = data?.user_profile;
  const exp_count = profile?.experiences?.length ?? 0;
  const edu_count = profile?.education?.length ?? 0;
  const honor_count = profile?.honors?.length ?? 0;
  const name = profile?.basic_info?.name || "未命名用户";
  return {
    user_id: userId,
    name,
    has_data: exp_count + edu_count + honor_count > 0 || Boolean(profile?.basic_info?.name),
    exp_count,
    edu_count,
    honor_count,
    updated_at: data?.updated_at ?? "",
  };
}

// ==================== 导入 / 导出 ====================

export async function exportUserData(userId?: string): Promise<string> {
  const data = await loadUserData(userId);
  if (!data) throw new Error("No user data found");
  return JSON.stringify(data, null, 2);
}

/** 导入失败返回 false，不抛出。 */
export async function importUserData(jsonString: string): Promise<boolean> {
  try {
    const data = JSON.parse(jsonString) as UserData;
    if (!data.user_id || !data.user_profile) return false;
    await saveUserData(data.user_id, data);
    return true;
  } catch {
    return false;
  }
}

