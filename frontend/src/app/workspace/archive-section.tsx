"use client";

import { useState } from "react";
import { ChevronDown, ChevronRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { apiClient } from "@/lib/api-client";
import type { ExperiencePoint, Project } from "@/types";
import {
  pointErrorMessage,
  shouldRefreshLibrary,
  STATUS_LABELS,
} from "./library-shared";

interface ArchiveSectionProps {
  userId: string;
  archivedPoints: ExperiencePoint[];
  projects: Project[];
  onChanged: () => Promise<void> | void;
  onShowHistory: (point: ExperiencePoint) => void;
}

export function ArchiveSection({
  userId,
  archivedPoints,
  projects,
  onChanged,
  onShowHistory,
}: ArchiveSectionProps) {
  const [open, setOpen] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const projectName = (projectId: string) =>
    projects.find((project) => project.id === projectId)?.name ?? "未知项目";

  const handleRestore = async (point: ExperiencePoint) => {
    setBusyId(point.id);
    setError(null);
    try {
      await apiClient.changePointStatus(userId, point.id, {
        action: "restore",
        actor: "human",
        expected_version: point.version,
      });
      await onChanged();
    } catch (e) {
      setError(pointErrorMessage(e));
      if (shouldRefreshLibrary(e)) await onChanged();
    } finally {
      setBusyId(null);
    }
  };

  const handleDelete = async (point: ExperiencePoint) => {
    if (
      !window.confirm(
        `确定彻底删除「${point.line.slice(0, 30)}」吗？连历史版本一起删除，不可恢复。`
      )
    ) {
      return;
    }
    setBusyId(point.id);
    setError(null);
    try {
      await apiClient.deletePoint(userId, point.id);
      await onChanged();
    } catch (e) {
      setError(pointErrorMessage(e));
      if (shouldRefreshLibrary(e)) await onChanged();
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="rounded-lg border border-slate-200 bg-white">
      <button
        type="button"
        className="flex w-full items-center gap-1.5 px-4 py-3 text-left"
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
      >
        {open ? (
          <ChevronDown className="h-4 w-4 shrink-0 text-slate-500" aria-hidden />
        ) : (
          <ChevronRight className="h-4 w-4 shrink-0 text-slate-500" aria-hidden />
        )}
        <span className="text-sm font-medium text-slate-900">
          已归档（{archivedPoints.length}）
        </span>
      </button>
      {open && (
        <div className="space-y-2 border-t border-slate-200 px-4 py-3">
          {error && (
            <p role="alert" className="text-sm text-red-600">
              {error}
            </p>
          )}
          {archivedPoints.length === 0 ? (
            <p className="text-sm text-slate-600">没有已归档的点</p>
          ) : (
            <ul className="space-y-2">
              {archivedPoints.map((point) => (
                <li
                  key={point.id}
                  className="flex flex-wrap items-start justify-between gap-2 rounded-md border border-slate-200 px-3 py-2"
                >
                  <span className="min-w-0 flex-1 space-y-0.5">
                    <span className="block break-words text-sm text-slate-900">{point.line}</span>
                    <span className="block text-xs text-slate-500">
                      {projectName(point.project_id)}
                      {point.archived_from
                        ? ` · 归档前：${STATUS_LABELS[point.archived_from]}`
                        : ""}
                    </span>
                  </span>
                  <span className="flex shrink-0 gap-1">
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      className="h-7 text-xs text-slate-600"
                      disabled={busyId !== null}
                      onClick={() => onShowHistory(point)}
                    >
                      历史
                    </Button>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      className="h-7 text-xs"
                      disabled={busyId !== null}
                      onClick={() => handleRestore(point)}
                    >
                      {busyId === point.id ? "处理中…" : "恢复"}
                    </Button>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      className="h-7 text-xs text-red-600"
                      disabled={busyId !== null}
                      onClick={() => handleDelete(point)}
                    >
                      彻底删除
                    </Button>
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
