"use client";

import { useState } from "react";
import { ChevronDown, ChevronRight, Pencil, Plus, Trash2, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { apiClient } from "@/lib/api-client";
import { EXPERIENCE_TYPE_OPTIONS } from "@/lib/experience-type";
import type { ExperiencePoint, Project, ProjectType } from "@/types";
import { errorMessage } from "./errors";
import { isSelectablePoint, parseTags, pointErrorMessage, shouldRefreshLibrary } from "./library-shared";
import { PointRow } from "./point-row";

const MAX_LINE = 2000;
const MAX_METRIC = 100;
const MAX_NAME = 100;

interface ProjectCardProps {
  userId: string;
  project: Project;
  points: ExperiencePoint[];
  archivedCount: number;
  selectedIds: string[];
  expanded: boolean;
  onToggleExpanded: (projectId: string) => void;
  onCheckedChange: (pointId: string, checked: boolean) => void;
  onChanged: () => Promise<void> | void;
  onShowHistory: (point: ExperiencePoint) => void;
  selectedExpressions?: Record<string, string>;
  onSelectedExpressionChange?: (pointId: string, expressionId: string | null) => void;
}

export function ProjectCard({
  userId,
  project,
  points,
  archivedCount,
  selectedIds,
  expanded,
  onToggleExpanded,
  onCheckedChange,
  onChanged,
  onShowHistory,
  selectedExpressions,
  onSelectedExpressionChange,
}: ProjectCardProps) {
  const [editingProject, setEditingProject] = useState(false);
  const [projectForm, setProjectForm] = useState({
    name: project.name,
    organization: project.organization,
    role: project.role,
    time: project.time,
    type: project.type as ProjectType,
  });
  const [projectBusy, setProjectBusy] = useState(false);
  const [projectError, setProjectError] = useState<string | null>(null);

  const [addingPoint, setAddingPoint] = useState(false);
  const [line, setLine] = useState("");
  const [tags, setTags] = useState("");
  const [metric, setMetric] = useState("");
  const [pointBusy, setPointBusy] = useState(false);
  const [pointError, setPointError] = useState<string | null>(null);

  const selectedCount = points.filter(
    (point) => selectedIds.includes(point.id) && isSelectablePoint(point)
  ).length;
  const hasAnyPoint = points.length + archivedCount > 0;
  const metaLine = [project.organization, project.role, project.time]
    .filter((value) => value && value.trim() !== "")
    .join(" · ");

  const handleSaveProject = async () => {
    const name = projectForm.name.trim();
    if (!name) {
      setProjectError("请填写项目名称");
      return;
    }
    const patch: Record<string, string> = {};
    if (name !== project.name) patch.name = name;
    if (projectForm.organization.trim() !== project.organization) {
      patch.organization = projectForm.organization.trim();
    }
    if (projectForm.role.trim() !== project.role) patch.role = projectForm.role.trim();
    if (projectForm.time.trim() !== project.time) patch.time = projectForm.time.trim();
    if (projectForm.type !== project.type) patch.type = projectForm.type;
    if (Object.keys(patch).length === 0) {
      setEditingProject(false);
      return;
    }
    setProjectBusy(true);
    setProjectError(null);
    try {
      await apiClient.updateProject(userId, project.id, patch);
      setEditingProject(false);
      await onChanged();
    } catch (e) {
      setProjectError(errorMessage(e));
    } finally {
      setProjectBusy(false);
    }
  };

  const handleDeleteProject = async () => {
    if (hasAnyPoint) return;
    if (
      !window.confirm(`确定删除项目「${project.name}」吗？该项目没有任何经历点。`)
    ) {
      return;
    }
    setProjectBusy(true);
    setProjectError(null);
    try {
      await apiClient.deleteProject(userId, project.id);
      await onChanged();
    } catch (e) {
      setProjectError(pointErrorMessage(e));
      if (shouldRefreshLibrary(e)) await onChanged();
    } finally {
      setProjectBusy(false);
    }
  };

  const handleSubmitPoint = async () => {
    const trimmedLine = line.trim();
    if (!trimmedLine) {
      setPointError("请填写经历描述");
      return;
    }
    setPointBusy(true);
    setPointError(null);
    try {
      await apiClient.createPoint(userId, {
        project_id: project.id,
        line: trimmedLine,
        tags: parseTags(tags),
        metric: metric.trim() || null,
        status: "confirmed",
      });
      setLine("");
      setTags("");
      setMetric("");
      await onChanged();
    } catch (e) {
      setPointError(errorMessage(e));
    } finally {
      setPointBusy(false);
    }
  };

  return (
    <div className="rounded-lg border border-slate-200 bg-white">
      {editingProject ? (
        <div className="space-y-3 border-b border-slate-200 bg-slate-50 px-4 py-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1.5">
              <label
                htmlFor={`project-name-${project.id}`}
                className="text-sm font-medium text-slate-700"
              >
                项目名称
              </label>
              <Input
                id={`project-name-${project.id}`}
                value={projectForm.name}
                onChange={(event) => setProjectForm({ ...projectForm, name: event.target.value })}
                maxLength={MAX_NAME}
                disabled={projectBusy}
              />
            </div>
            <div className="space-y-1.5">
              <label
                htmlFor={`project-type-${project.id}`}
                className="text-sm font-medium text-slate-700"
              >
                类型
              </label>
              <Select
                value={projectForm.type}
                onValueChange={(value) => setProjectForm({ ...projectForm, type: value as ProjectType })}
                disabled={projectBusy}
              >
                <SelectTrigger id={`project-type-${project.id}`}>
                  <SelectValue placeholder="选择类型" />
                </SelectTrigger>
                <SelectContent>
                  {EXPERIENCE_TYPE_OPTIONS.map((option) => (
                    <SelectItem key={option.value} value={option.value}>
                      {option.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1.5">
              <label
                htmlFor={`project-org-${project.id}`}
                className="text-sm font-medium text-slate-700"
              >
                组织 / 公司
              </label>
              <Input
                id={`project-org-${project.id}`}
                value={projectForm.organization}
                onChange={(event) =>
                  setProjectForm({ ...projectForm, organization: event.target.value })
                }
                maxLength={MAX_NAME}
                disabled={projectBusy}
              />
            </div>
            <div className="space-y-1.5">
              <label
                htmlFor={`project-role-${project.id}`}
                className="text-sm font-medium text-slate-700"
              >
                角色
              </label>
              <Input
                id={`project-role-${project.id}`}
                value={projectForm.role}
                onChange={(event) => setProjectForm({ ...projectForm, role: event.target.value })}
                maxLength={MAX_NAME}
                disabled={projectBusy}
              />
            </div>
            <div className="space-y-1.5 sm:col-span-2">
              <label
                htmlFor={`project-time-${project.id}`}
                className="text-sm font-medium text-slate-700"
              >
                时间
              </label>
              <Input
                id={`project-time-${project.id}`}
                value={projectForm.time}
                onChange={(event) => setProjectForm({ ...projectForm, time: event.target.value })}
                placeholder="例如：2024.03-2024.08"
                maxLength={MAX_NAME}
                disabled={projectBusy}
              />
            </div>
          </div>
          {projectError && (
            <p role="alert" className="text-sm text-red-600">
              {projectError}
            </p>
          )}
          <div className="flex flex-wrap gap-2">
            <Button type="button" size="sm" onClick={handleSaveProject} disabled={projectBusy}>
              {projectBusy ? "保存中…" : "保存项目"}
            </Button>
            <Button
              type="button"
              size="sm"
              variant="ghost"
              onClick={() => {
                setEditingProject(false);
                setProjectForm({
                  name: project.name,
                  organization: project.organization,
                  role: project.role,
                  time: project.time,
                  type: project.type,
                });
                setProjectError(null);
              }}
              disabled={projectBusy}
            >
              取消
            </Button>
          </div>
        </div>
      ) : (
        <div className="flex items-start justify-between gap-2 border-b border-slate-200 bg-slate-50 px-4 py-3">
          <button
            type="button"
            className="min-w-0 flex-1 text-left"
            aria-expanded={expanded}
            onClick={() => onToggleExpanded(project.id)}
          >
            <span className="flex items-center gap-1.5">
              {expanded ? (
                <ChevronDown className="h-4 w-4 shrink-0 text-slate-500" aria-hidden />
              ) : (
                <ChevronRight className="h-4 w-4 shrink-0 text-slate-500" aria-hidden />
              )}
              <span className="break-words font-medium text-slate-900">{project.name}</span>
            </span>
            {metaLine && <span className="mt-0.5 block text-xs text-slate-500">{metaLine}</span>}
          </button>
          <div className="flex shrink-0 items-center gap-1">
            <span className="text-xs text-slate-500">
              {points.length} 个点
              {!expanded && selectedCount > 0 ? ` · 已选 ${selectedCount}` : ""}
            </span>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              className="h-7 w-7 p-0 text-slate-500"
              aria-label={`编辑项目：${project.name}`}
              onClick={() => {
                setProjectForm({
                  name: project.name,
                  organization: project.organization,
                  role: project.role,
                  time: project.time,
                  type: project.type,
                });
                setProjectError(null);
                setEditingProject(true);
              }}
            >
              <Pencil className="h-3.5 w-3.5" aria-hidden />
            </Button>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              className="h-7 w-7 p-0 text-slate-500 hover:text-red-600 disabled:opacity-40"
              aria-label={`删除项目：${project.name}`}
              disabled={hasAnyPoint || projectBusy}
              title={hasAnyPoint ? "先归档或彻底删除全部点" : undefined}
              onClick={handleDeleteProject}
            >
              <Trash2 className="h-3.5 w-3.5" aria-hidden />
            </Button>
          </div>
        </div>
      )}

      {projectError && !editingProject && (
        <p role="alert" className="px-4 pt-2 text-sm text-red-600">
          {projectError}
        </p>
      )}

      {expanded && (
        <div className="space-y-2 px-4 py-3">
          {points.length === 0 ? (
            <p className="text-sm text-slate-600">该项目还没有经历点</p>
          ) : (
            <ul className="divide-y divide-slate-200 rounded-md border border-slate-200">
              {points.map((point) => (
                <PointRow
                  key={point.id}
                  userId={userId}
                  point={point}
                  checked={selectedIds.includes(point.id)}
                  onCheckedChange={onCheckedChange}
                  onChanged={onChanged}
                  onShowHistory={onShowHistory}
                  selectedExpressionId={selectedExpressions?.[point.id]}
                  onSelectedExpressionChange={onSelectedExpressionChange}
                />
              ))}
            </ul>
          )}

          {addingPoint ? (
            <div className="space-y-3 rounded-md border border-slate-200 bg-slate-50 px-3 py-3">
              <div className="flex items-center justify-between">
                <p className="text-sm font-medium text-slate-700">添加经历点</p>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  className="h-7 w-7 p-0 text-slate-500"
                  aria-label="关闭添加点表单"
                  onClick={() => {
                    setAddingPoint(false);
                    setPointError(null);
                  }}
                >
                  <X className="h-3.5 w-3.5" aria-hidden />
                </Button>
              </div>
              <div className="space-y-1.5">
                <label
                  htmlFor={`new-point-line-${project.id}`}
                  className="text-sm font-medium text-slate-700"
                >
                  经历描述
                </label>
                <Textarea
                  id={`new-point-line-${project.id}`}
                  value={line}
                  onChange={(event) => setLine(event.target.value)}
                  placeholder="例如：负责用户行为数据分析，推动转化率提升 8%"
                  maxLength={MAX_LINE}
                  disabled={pointBusy}
                />
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <label
                    htmlFor={`new-point-tags-${project.id}`}
                    className="text-sm font-medium text-slate-700"
                  >
                    标签
                  </label>
                  <Input
                    id={`new-point-tags-${project.id}`}
                    value={tags}
                    onChange={(event) => setTags(event.target.value)}
                    placeholder="用逗号分隔"
                    disabled={pointBusy}
                  />
                </div>
                <div className="space-y-1.5">
                  <label
                    htmlFor={`new-point-metric-${project.id}`}
                    className="text-sm font-medium text-slate-700"
                  >
                    量化结果
                  </label>
                  <Input
                    id={`new-point-metric-${project.id}`}
                    value={metric}
                    onChange={(event) => setMetric(event.target.value)}
                    placeholder="可选"
                    maxLength={MAX_METRIC}
                    disabled={pointBusy}
                  />
                </div>
              </div>
              {pointError && (
                <p role="alert" className="text-sm text-red-600">
                  {pointError}
                </p>
              )}
              <Button type="button" size="sm" onClick={handleSubmitPoint} disabled={pointBusy}>
                {pointBusy ? "保存中…" : "提交到点库"}
              </Button>
            </div>
          ) : (
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="gap-1.5"
              onClick={() => {
                setPointError(null);
                setAddingPoint(true);
              }}
            >
              <Plus className="h-4 w-4" aria-hidden />
              {points.length === 0 ? "添加经历点" : "添加点"}
            </Button>
          )}
        </div>
      )}
    </div>
  );
}
