/**
 * 经历类型：存储值与后端 `ProjectType`（backend/app/models/point.py）一致，界面显示中文标签。
 */
import type { Experience } from "@/types";

export type ExperienceType = Experience["type"];

export const EXPERIENCE_TYPE_OPTIONS: ReadonlyArray<{ value: ExperienceType; label: string }> = [
  { value: "internship", label: "实习" },
  { value: "project", label: "项目" },
  { value: "work", label: "兼职" },
  { value: "campus", label: "社团" },
  { value: "research", label: "科研" },
  { value: "other", label: "其他" },
];

// 旧版本界面保存的是中文标签，读取时转换为存储值
const LEGACY_LABELS: Record<string, ExperienceType> = {
  实习: "internship",
  项目: "project",
  兼职: "work",
  社团: "campus",
  科研: "research",
  其他: "other",
};

export function normalizeExperienceType(raw: string | null | undefined): ExperienceType {
  if (!raw) return "other";
  if (EXPERIENCE_TYPE_OPTIONS.some((o) => o.value === raw)) return raw as ExperienceType;
  return LEGACY_LABELS[raw] ?? "other";
}
