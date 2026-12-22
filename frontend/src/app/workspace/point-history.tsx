"use client";

import { useCallback, useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { apiClient } from "@/lib/api-client";
import type { ExperiencePoint, PointVersion } from "@/types";
import { errorMessage } from "./errors";
import { pointErrorMessage, shouldRefreshLibrary } from "./library-shared";

interface PointHistoryDialogProps {
  userId: string;
  point: ExperiencePoint | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onChanged: () => Promise<void> | void;
  onRolledBack?: (version: number) => void;
}

function formatTime(raw: string): string {
  const date = new Date(raw);
  return Number.isNaN(date.getTime()) ? raw : date.toLocaleString();
}

function preview(point: ExperiencePoint): string {
  return point.line.length > 80 ? `${point.line.slice(0, 80)}…` : point.line;
}

export function PointHistoryDialog({
  userId,
  point,
  open,
  onOpenChange,
  onChanged,
  onRolledBack,
}: PointHistoryDialogProps) {
  const [versions, setVersions] = useState<PointVersion[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busyVersion, setBusyVersion] = useState<number | null>(null);

  const loadHistory = useCallback(async () => {
    if (!point) return;
    setLoading(true);
    setError(null);
    try {
      const next = await apiClient.getPointHistory(userId, point.id);
      setVersions([...next].sort((a, b) => b.version - a.version));
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setLoading(false);
    }
  }, [userId, point]);

  useEffect(() => {
    setVersions([]);
    if (open && point) void loadHistory();
  }, [open, point, loadHistory]);

  const handleRollback = async (version: number) => {
    if (!point) return;
    if (!window.confirm(`确定把这个点回滚到 v${version} 吗？当前内容将被该版本替换。`)) {
      return;
    }
    setBusyVersion(version);
    setError(null);
    try {
      await apiClient.rollbackPoint(userId, point.id, {
        version,
        actor: "human",
        expected_version: point.version,
      });
      onOpenChange(false);
      onRolledBack?.(version);
      await onChanged();
    } catch (e) {
      setError(pointErrorMessage(e));
      if (shouldRefreshLibrary(e)) {
        await onChanged();
        await loadHistory();
      }
    } finally {
      setBusyVersion(null);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[80vh] overflow-y-auto sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>版本历史</DialogTitle>
          <DialogDescription>
            {point ? `当前 v${point.version}：${preview(point)}` : ""}
          </DialogDescription>
        </DialogHeader>
        {loading && versions.length === 0 ? (
          <p className="text-sm text-slate-600">正在加载历史…</p>
        ) : error && versions.length === 0 ? (
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p role="alert" className="text-sm text-red-600">
              {error}
            </p>
            <Button type="button" variant="outline" size="sm" onClick={loadHistory}>
              重试
            </Button>
          </div>
        ) : (
          <div className="space-y-3">
            {error && (
              <p role="alert" className="text-sm text-red-600">
                {error}
              </p>
            )}
            <ul className="space-y-2">
              {versions.map((item) => (
                <li
                  key={item.version}
                  className="space-y-1 rounded-md border border-slate-200 px-3 py-2"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-sm font-medium text-slate-900">
                      v{item.version}
                      {point && item.version === point.version ? "（当前）" : ""}
                    </span>
                    <span className="text-xs text-slate-500">
                      {item.actor === "human" ? "人工" : "AI"} · {item.action} ·{" "}
                      {formatTime(item.at)}
                    </span>
                  </div>
                  <p className="break-words text-sm text-slate-700">{preview(item.snapshot)}</p>
                  {point && item.version !== point.version && (
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      className="h-7 text-xs"
                      disabled={busyVersion !== null}
                      onClick={() => handleRollback(item.version)}
                    >
                      {busyVersion === item.version ? "回滚中…" : "回滚到此版本"}
                    </Button>
                  )}
                </li>
              ))}
            </ul>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}
