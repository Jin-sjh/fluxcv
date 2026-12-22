"use client";

import { APIError } from "@/lib/api-client";
import type { ExperiencePoint, PointStatus, StatusAction } from "@/types";
import { errorMessage } from "./errors";

const SELECTABLE_STATUSES: PointStatus[] = ["confirmed", "locked"];

export const STATUS_LABELS: Record<PointStatus, string> = {
  draft: "草稿",
  suggested: "建议",
  confirmed: "已确认",
  locked: "已锁定",
  archived: "已归档",
};

export function isSelectablePoint(point: ExperiencePoint): boolean {
  return SELECTABLE_STATUSES.includes(point.status);
}

export function parseTags(raw: string): string[] {
  const seen: string[] = [];
  for (const part of raw.split(/[,，]/)) {
    const tag = part.trim();
    if (tag && !seen.includes(tag)) seen.push(tag);
  }
  return seen;
}

export function statusActionsFor(point: ExperiencePoint): StatusAction[] {
  switch (point.status) {
    case "draft":
    case "suggested":
      return ["confirm", "archive"];
    case "confirmed":
      return ["lock", "archive"];
    case "locked":
      return ["unlock", "archive"];
    case "archived":
      return ["restore"];
    default:
      return [];
  }
}

export const STATUS_ACTION_LABELS: Record<StatusAction, string> = {
  confirm: "确认",
  lock: "锁定",
  unlock: "解锁",
  archive: "归档",
  restore: "恢复",
};

export function pointErrorMessage(error: unknown): string {
  if (error instanceof APIError) {
    if (error.code === "VERSION_CONFLICT") {
      return "该点已有新变化，已重新载入，请重试";
    }
    if (error.code === "POINT_PROTECTED") {
      return "该点受保护，无法执行此操作";
    }
    if (error.code === "INVALID_STATUS_TRANSITION") {
      return "该点当前状态不允许此操作，已刷新点库";
    }
    if (error.status === 404) {
      return "该点不存在或已被删除，已刷新点库";
    }
    if (error.status === 409) {
      return error.message || "操作冲突，已刷新点库";
    }
  }
  return errorMessage(error);
}

export function shouldRefreshLibrary(error: unknown): boolean {
  return error instanceof APIError && (error.status === 409 || error.status === 404);
}
