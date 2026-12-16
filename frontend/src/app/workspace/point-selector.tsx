"use client";

import { ListChecks } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { ExperiencePoint, PointStatus, Project } from "@/types";

const SELECTABLE_STATUSES: PointStatus[] = ["confirmed", "locked"];

const STATUS_LABELS: Record<PointStatus, string> = {
  draft: "草稿",
  suggested: "建议",
  confirmed: "已确认",
  locked: "已锁定",
  archived: "已归档",
};

export function isSelectablePoint(point: ExperiencePoint): boolean {
  return SELECTABLE_STATUSES.includes(point.status);
}

interface PointSelectorProps {
  projects: Project[];
  points: ExperiencePoint[];
  loading: boolean;
  error: string | null;
  selectedPointIds: string[];
  onSelectionChange: (ids: string[]) => void;
  onRetry: () => void;
  onGoEntry: () => void;
  onGoSnapshot: () => void;
}

export function PointSelector({
  projects,
  points,
  loading,
  error,
  selectedPointIds,
  onSelectionChange,
  onRetry,
  onGoEntry,
  onGoSnapshot,
}: PointSelectorProps) {
  const togglePoint = (point: ExperiencePoint, checked: boolean) => {
    if (!isSelectablePoint(point)) return;
    if (checked) {
      if (!selectedPointIds.includes(point.id)) {
        onSelectionChange([...selectedPointIds, point.id]);
      }
    } else {
      onSelectionChange(selectedPointIds.filter((id) => id !== point.id));
    }
  };

  const selectedCount = selectedPointIds.length;

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <CardTitle>手动选点</CardTitle>
            <CardDescription>
              按项目勾选要放进简历的点。只能勾选已确认或已锁定的点，不需要填写 JD。
            </CardDescription>
          </div>
          <Badge variant="secondary">已选 {selectedCount} 个点</Badge>
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        {error && (
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
          >
            <span>{error}</span>
            <Button variant="outline" size="sm" onClick={onRetry}>
              重试
            </Button>
          </div>
        )}

        {loading && points.length === 0 ? (
          <p className="text-sm text-slate-600">正在加载点库…</p>
        ) : points.length === 0 ? (
          <div className="space-y-3 rounded-md border border-dashed border-slate-300 p-6 text-center">
            <p className="text-sm text-slate-600">点库里还没有可选择的点。</p>
            <Button type="button" variant="outline" onClick={onGoEntry}>
              去录入经历
            </Button>
          </div>
        ) : (
          <div className="space-y-4">
            {projects.map((project) => {
              const projectPoints = points.filter((point) => point.project_id === project.id);
              if (projectPoints.length === 0) return null;
              return (
                <div key={project.id} className="rounded-lg border border-slate-200">
                  <div className="border-b border-slate-200 bg-slate-50 px-4 py-3">
                    <p className="font-medium text-slate-900">{project.name}</p>
                    <p className="text-xs text-slate-500">
                      {[project.organization, project.role, project.time]
                        .filter(Boolean)
                        .join(" · ") || "未填写项目信息"}
                    </p>
                  </div>
                  <ul className="divide-y divide-slate-200">
                    {projectPoints.map((point) => {
                      const selectable = isSelectablePoint(point);
                      const checked = selectedPointIds.includes(point.id);
                      return (
                        <li key={point.id} className="px-4 py-3">
                          <label
                            className={`flex items-start gap-3 ${
                              selectable ? "cursor-pointer" : "cursor-not-allowed opacity-70"
                            }`}
                          >
                            <input
                              type="checkbox"
                              className="mt-1 h-4 w-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500"
                              checked={checked}
                              disabled={!selectable}
                              onChange={(event) => togglePoint(point, event.target.checked)}
                            />
                            <span className="min-w-0 flex-1 space-y-1.5">
                              <span className="flex flex-wrap items-center gap-2">
                                <span className="text-sm text-slate-900">{point.line}</span>
                                <Badge variant={selectable ? "secondary" : "outline"}>
                                  {STATUS_LABELS[point.status]}
                                </Badge>
                              </span>
                              {(point.tags.length > 0 || point.metric) && (
                                <span className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
                                  {point.tags.map((tag) => (
                                    <span key={tag} className="rounded bg-slate-100 px-1.5 py-0.5">
                                      #{tag}
                                    </span>
                                  ))}
                                  {point.metric && <span>量化：{point.metric}</span>}
                                </span>
                              )}
                              {!selectable && (
                                <span className="block text-xs text-slate-500">
                                  仅已确认或已锁定的点可选
                                </span>
                              )}
                            </span>
                          </label>
                        </li>
                      );
                    })}
                  </ul>
                </div>
              );
            })}

            {points.every((point) => !projects.some((project) => project.id === point.project_id)) && (
              <p className="text-sm text-slate-600">这些点还没有对应的项目信息。</p>
            )}
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 pt-4">
          <p className="text-sm text-slate-600">
            <ListChecks className="mr-1 inline w-4 h-4" />
            已选 {selectedCount} 个点，选择结果会自动带到“快照”入口。
          </p>
          <Button
            type="button"
            onClick={onGoSnapshot}
            disabled={selectedCount === 0}
          >
            去创建快照
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
