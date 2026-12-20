import { APIError, apiClient } from "@/lib/api-client";
import type { ResumeStatus, ResumeSummary, ScenarioKey } from "@/types";

export const STATUS_LABELS: Record<ResumeStatus, string> = {
  draft: "草稿",
  submitted: "已投递",
  archived: "已淘汰",
};

export const SCENARIO_LABELS: Record<ScenarioKey, string> = {
  campus_recruit: "校招",
  internship: "实习",
  social_recruit: "社招",
};

export function localDateKey(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function formatDateTime(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  const hours = String(date.getHours()).padStart(2, "0");
  const minutes = String(date.getMinutes()).padStart(2, "0");
  return `${localDateKey(date)} ${hours}:${minutes}`;
}

export function defaultSnapshotTitle(snapshots: ResumeSummary[], now = new Date()): string {
  const today = localDateKey(now);
  const count = snapshots.filter(
    (snapshot) => localDateKey(new Date(snapshot.created_at)) === today
  ).length;
  return `${today} #${count + 1}`;
}

export async function defaultScenario(userId: string): Promise<ScenarioKey> {
  try {
    const profile = await apiClient.getProfile(userId);
    return profile.default_scenario ?? "campus_recruit";
  } catch (error) {
    if (error instanceof APIError && error.status === 404) return "campus_recruit";
    throw error;
  }
}
