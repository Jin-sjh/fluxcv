"use client";

import { useEffect, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { APIError, apiClient } from "@/lib/api-client";
import type { ExperiencePoint, PointUpdate, Project } from "@/types";
import { errorMessage } from "./errors";

const MAX_LINE = 2000;
const MAX_METRIC = 100;

interface DraftReviewPanelProps {
  userId: string;
  projects: Project[];
  points: ExperiencePoint[];
  libraryLoading: boolean;
  libraryError: string | null;
  onRefreshLibrary: () => Promise<void> | void;
}

interface DraftRow {
  point: ExperiencePoint;
  line: string;
  tags: string;
  metric: string;
  saving: boolean;
  confirming: boolean;
}

interface DraftGroup {
  projectId: string;
  projectName: string;
  rows: DraftRow[];
}

function parseTags(raw: string): string[] {
  const seen: string[] = [];
  for (const part of raw.split(/[,，]/)) {
    const tag = part.trim();
    if (tag && !seen.includes(tag)) seen.push(tag);
  }
  return seen;
}

function makeRow(point: ExperiencePoint): DraftRow {
  return {
    point,
    line: point.line,
    tags: point.tags.join(", "),
    metric: point.metric ?? "",
    saving: false,
    confirming: false,
  };
}

function isReviewable(point: ExperiencePoint): boolean {
  return point.status === "draft" || point.status === "suggested";
}

function rowsFromPoints(points: ExperiencePoint[]): Record<string, DraftRow> {
  const result: Record<string, DraftRow> = {};
  for (const point of points) {
    if (isReviewable(point)) result[point.id] = makeRow(point);
  }
  return result;
}

function samePoint(a: ExperiencePoint, b: ExperiencePoint): boolean {
  return (
    a.version === b.version &&
    a.line === b.line &&
    a.tags.join("\u0000") === b.tags.join("\u0000") &&
    (a.metric ?? "") === (b.metric ?? "") &&
    a.status === b.status &&
    a.source === b.source
  );
}

function sameTags(a: string[], b: string[]): boolean {
  return a.length === b.length && a.every((tag, index) => tag === b[index]);
}

function normalizedFields(row: DraftRow): {
  line: string;
  tags: string[];
  metric: string | null;
} {
  return {
    line: row.line.trim(),
    tags: parseTags(row.tags),
    metric: row.metric.trim() || null,
  };
}

function validateFields(fields: { line: string; metric: string | null }): string | null {
  if (!fields.line) return "经历描述不能为空";
  if (fields.line.length > MAX_LINE) return `经历描述不能超过 ${MAX_LINE} 字`;
  if (fields.metric && fields.metric.length > MAX_METRIC) {
    return `量化结果不能超过 ${MAX_METRIC} 字`;
  }
  return null;
}

function buildPatch(point: ExperiencePoint, fields: {
  line: string;
  tags: string[];
  metric: string | null;
}): PointUpdate {
  const patch: PointUpdate = {};
  if (fields.line !== point.line) patch.line = fields.line;
  if (!sameTags(fields.tags, point.tags)) patch.tags = fields.tags;
  if (fields.metric !== (point.metric ?? null)) patch.metric = fields.metric;
  return patch;
}

function draftErrorMessage(error: unknown): string {
  if (error instanceof APIError) {
    if (error.code === "POINT_PROTECTED") {
      return "该点已被归档保护，无法修改或确认";
    }
    if (error.code === "INVALID_STATUS_TRANSITION") {
      return "该点当前状态不允许此操作，已刷新点库";
    }
    if (error.code === "VERSION_CONFLICT") {
      return "该点已被其他操作修改（版本冲突），已刷新为最新版本，请核对后重试";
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

function shouldRefreshLibrary(error: unknown): boolean {
  return error instanceof APIError && (error.status === 409 || error.status === 404);
}

export function DraftReviewPanel({
  userId,
  projects,
  points,
  libraryLoading,
  libraryError,
  onRefreshLibrary,
}: DraftReviewPanelProps) {
  const [rows, setRows] = useState<Record<string, DraftRow>>(() => rowsFromPoints(points));
  const [panelError, setPanelError] = useState<string | null>(null);
  const [panelNotice, setPanelNotice] = useState<string | null>(null);

  useEffect(() => {
    setRows((prev) => {
      const next: Record<string, DraftRow> = {};
      for (const point of points) {
        if (!isReviewable(point)) continue;
        const existing = prev[point.id];
        if (!existing) {
          next[point.id] = makeRow(point);
        } else if (samePoint(existing.point, point)) {
          next[point.id] = existing;
        } else {
          next[point.id] = {
            ...existing,
            point,
            line: point.line,
            tags: point.tags.join(", "),
            metric: point.metric ?? "",
          };
        }
      }
      return next;
    });
  }, [points]);

  const refreshLibrary = async () => {
    try {
      await onRefreshLibrary();
    } catch {
      // 父级负责展示点库刷新错误
    }
  };

  const updateField = (
    id: string,
    patch: Partial<Pick<DraftRow, "line" | "tags" | "metric">>
  ) => {
    setRows((prev) => (prev[id] ? { ...prev, [id]: { ...prev[id], ...patch } } : prev));
  };

  const setRowBusy = (id: string, patch: Partial<Pick<DraftRow, "saving" | "confirming">>) => {
    setRows((prev) => (prev[id] ? { ...prev, [id]: { ...prev[id], ...patch } } : prev));
  };

  const anyBusy = Object.values(rows).some((row) => row.saving || row.confirming);

  const handleSave = async (id: string) => {
    if (anyBusy) return;
    const row = rows[id];
    if (!row) return;
    setPanelError(null);
    setPanelNotice(null);
    const fields = normalizedFields(row);
    const validation = validateFields(fields);
    if (validation) {
      setPanelError(validation);
      return;
    }
    const patch = buildPatch(row.point, fields);
    if (Object.keys(patch).length === 0) {
      setPanelNotice("没有需要保存的修改。");
      return;
    }
    setRowBusy(id, { saving: true });
    try {
      const updated = await apiClient.updatePoint(userId, id, {
        ...patch,
        expected_version: row.point.version,
      });
      setRows((prev) =>
        prev[id]
          ? {
              ...prev,
              [id]: {
                ...prev[id],
                point: updated,
                line: updated.line,
                tags: updated.tags.join(", "),
                metric: updated.metric ?? "",
                saving: false,
              },
            }
          : prev
      );
      setPanelNotice("已保存修改。");
      await refreshLibrary();
    } catch (e) {
      setPanelError(draftErrorMessage(e));
      if (shouldRefreshLibrary(e)) await refreshLibrary();
    } finally {
      setRowBusy(id, { saving: false });
    }
  };

  const handleConfirm = async (id: string) => {
    if (anyBusy) return;
    const row = rows[id];
    if (!row) return;
    setPanelError(null);
    setPanelNotice(null);
    const fields = normalizedFields(row);
    const validation = validateFields(fields);
    if (validation) {
      setPanelError(validation);
      return;
    }

    setRowBusy(id, { confirming: true });
    let workingPoint = row.point;
    let savedBeforeConfirm = false;
    try {
      const patch = buildPatch(row.point, fields);
      if (Object.keys(patch).length > 0) {
        try {
          const updated = await apiClient.updatePoint(userId, id, {
            ...patch,
            expected_version: row.point.version,
          });
          workingPoint = updated;
          savedBeforeConfirm = true;
          setRows((prev) =>
            prev[id]
              ? {
                  ...prev,
                  [id]: {
                    ...prev[id],
                    point: updated,
                    line: updated.line,
                    tags: updated.tags.join(", "),
                    metric: updated.metric ?? "",
                    confirming: true,
                  },
                }
              : prev
          );
        } catch (e) {
          setPanelError(draftErrorMessage(e));
          if (shouldRefreshLibrary(e)) await refreshLibrary();
          return;
        }
      }

      try {
        await apiClient.changePointStatus(userId, id, {
          action: "confirm",
          actor: "human",
          expected_version: workingPoint.version,
        });
        setRows((prev) => {
          if (!prev[id]) return prev;
          const next = { ...prev };
          delete next[id];
          return next;
        });
        setPanelNotice("已确认该点，可在信息库面板中勾选。");
        await refreshLibrary();
      } catch (e) {
        const reason = draftErrorMessage(e);
        setPanelError(savedBeforeConfirm ? `修改已保存，但确认失败：${reason}` : reason);
        if (savedBeforeConfirm || shouldRefreshLibrary(e)) await refreshLibrary();
      }
    } finally {
      setRowBusy(id, { confirming: false });
    }
  };

  const orderedRows = points
    .filter((point) => isReviewable(point) && rows[point.id])
    .map((point) => rows[point.id]);
  const groups: DraftGroup[] = [];
  for (const row of orderedRows) {
    const projectId = row.point.project_id;
    let group = groups.find((item) => item.projectId === projectId);
    if (!group) {
      group = {
        projectId,
        projectName: projects.find((project) => project.id === projectId)?.name ?? projectId,
        rows: [],
      };
      groups.push(group);
    }
    group.rows.push(row);
  }

  return (
    <div className="space-y-4">
      <div>
        <h3 className="text-base font-semibold">AI 草稿审阅</h3>
        <p className="text-sm text-muted-foreground">
          审阅并编辑待确认的草稿点与 AI 建议点，确认后可在信息库面板中勾选。
        </p>
      </div>

      {libraryLoading && <p className="text-sm text-muted-foreground">点库加载中…</p>}
      {libraryError && (
        <div role="alert" className="rounded-md border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700">
          {libraryError}
        </div>
      )}
      {panelError && (
        <div role="alert" className="rounded-md border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700">
          {panelError}
        </div>
      )}
      {panelNotice && (
        <div className="rounded-md border border-green-300 bg-green-50 px-3 py-2 text-sm text-green-800">
          {panelNotice}
        </div>
      )}

      {groups.length === 0 ? (
        <p className="text-sm text-muted-foreground">当前没有待审阅的草稿或建议点。</p>
      ) : (
        groups.map((group) => (
          <div key={group.projectId} className="space-y-2">
            <div className="text-sm font-medium">{group.projectName}</div>
            {group.rows.map((row) => {
              const rowBusy = row.saving || row.confirming;
              return (
                <div key={row.point.id} className="space-y-2 rounded-md border p-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Badge variant="secondary">{row.point.status}</Badge>
                      <span className="text-xs text-muted-foreground">
                        版本 {row.point.version}
                      </span>
                    </div>
                  </div>
                  <Textarea
                    value={row.line}
                    onChange={(e) => updateField(row.point.id, { line: e.target.value })}
                    placeholder="经历描述（最多 2000 字）"
                    rows={2}
                    disabled={rowBusy}
                  />
                  <div className="grid gap-2 md:grid-cols-2">
                    <Input
                      value={row.tags}
                      onChange={(e) => updateField(row.point.id, { tags: e.target.value })}
                      placeholder="标签，用逗号分隔"
                      disabled={rowBusy}
                    />
                    <Input
                      value={row.metric}
                      onChange={(e) => updateField(row.point.id, { metric: e.target.value })}
                      placeholder="量化结果（可选，最多 100 字）"
                      disabled={rowBusy}
                    />
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => handleSave(row.point.id)}
                      disabled={anyBusy}
                    >
                      {row.saving ? "保存中…" : "保存"}
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      onClick={() => handleConfirm(row.point.id)}
                      disabled={anyBusy}
                    >
                      {row.confirming ? "确认中…" : "确认"}
                    </Button>
                  </div>
                </div>
              );
            })}
          </div>
        ))
      )}
    </div>
  );
}
