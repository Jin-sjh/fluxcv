"use client";

import { useState } from "react";
import { Plus, Save, Upload } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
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
import type { MigrationResult, Project, ProjectType } from "@/types";
import { errorMessage } from "./errors";

interface PointEntryProps {
  userId: string;
  projects: Project[];
  pointCount: number;
  libraryLoading: boolean;
  libraryError: string | null;
  onRetryLibrary: () => void;
  onLibraryChange: () => Promise<void>;
}

const PROJECT_TYPE_OPTIONS = EXPERIENCE_TYPE_OPTIONS;

function parseTags(raw: string): string[] {
  const seen: string[] = [];
  for (const part of raw.split(/[,，]/)) {
    const tag = part.trim();
    if (tag && !seen.includes(tag)) seen.push(tag);
  }
  return seen;
}

export function PointEntry({
  userId,
  projects,
  pointCount,
  libraryLoading,
  libraryError,
  onRetryLibrary,
  onLibraryChange,
}: PointEntryProps) {
  const [projectId, setProjectId] = useState("");
  const [showNewProject, setShowNewProject] = useState(false);
  const [projectForm, setProjectForm] = useState({
    name: "",
    organization: "",
    role: "",
    time: "",
    type: "project" as ProjectType,
  });
  const [creatingProject, setCreatingProject] = useState(false);
  const [projectError, setProjectError] = useState<string | null>(null);
  const [projectMessage, setProjectMessage] = useState<string | null>(null);

  const [line, setLine] = useState("");
  const [tags, setTags] = useState("");
  const [metric, setMetric] = useState("");
  const [submittingPoint, setSubmittingPoint] = useState(false);
  const [pointError, setPointError] = useState<string | null>(null);
  const [pointMessage, setPointMessage] = useState<string | null>(null);

  const [migrating, setMigrating] = useState(false);
  const [migrationError, setMigrationError] = useState<string | null>(null);
  const [migrationResult, setMigrationResult] = useState<MigrationResult | null>(null);

  const creatingNewProject = showNewProject || projects.length === 0;
  const selectedProject = projects.find((project) => project.id === projectId) ?? null;

  const handleCreateProject = async () => {
    const name = projectForm.name.trim();
    if (!name) {
      setProjectError("请填写项目名称");
      return;
    }
    setCreatingProject(true);
    setProjectError(null);
    setProjectMessage(null);
    try {
      const created = await apiClient.createProject(userId, {
        name,
        organization: projectForm.organization.trim(),
        role: projectForm.role.trim(),
        time: projectForm.time.trim(),
        type: projectForm.type,
      });
      setProjectId(created.id);
      setProjectForm({
        name: "",
        organization: "",
        role: "",
        time: "",
        type: "project",
      });
      setShowNewProject(false);
      await onLibraryChange();
      setProjectMessage(`已创建项目“${created.name}”`);
    } catch (error) {
      setProjectError(errorMessage(error));
    } finally {
      setCreatingProject(false);
    }
  };

  const handleSubmitPoint = async () => {
    const trimmedLine = line.trim();
    if (!projectId) {
      setPointError("请先选择或新建项目");
      return;
    }
    if (!trimmedLine) {
      setPointError("请填写经历描述");
      return;
    }
    setSubmittingPoint(true);
    setPointError(null);
    setPointMessage(null);
    try {
      const created = await apiClient.createPoint(userId, {
        project_id: projectId,
        line: trimmedLine,
        tags: parseTags(tags),
        metric: metric.trim() || null,
        status: "confirmed",
      });
      setLine("");
      setTags("");
      setMetric("");
      await onLibraryChange();
      setPointMessage(`已保存到点库：${created.line}`);
    } catch (error) {
      setPointError(errorMessage(error));
    } finally {
      setSubmittingPoint(false);
    }
  };

  const handleMigrate = async () => {
    setMigrating(true);
    setMigrationError(null);
    setMigrationResult(null);
    try {
      const result = await apiClient.migratePoints(userId);
      setMigrationResult(result);
      await onLibraryChange();
    } catch (error) {
      setMigrationError(errorMessage(error));
    } finally {
      setMigrating(false);
    }
  };

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>旧档案迁移</CardTitle>
          <CardDescription>
            把旧档案中的经历复制进点库。只在你点击按钮时执行，打开页面不会自动迁移。
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          <Button
            type="button"
            variant="outline"
            onClick={handleMigrate}
            disabled={migrating}
            className="gap-2"
          >
            <Upload className="w-4 h-4" />
            {migrating ? "迁移中…" : "迁移旧档案"}
          </Button>
          {migrationError && (
            <div
              role="alert"
              className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
            >
              {migrationError}
            </div>
          )}
          {migrationResult && (
            <p role="status" className="text-sm text-emerald-700">
              迁移完成：新建 {migrationResult.projects_created} 个项目、
              {migrationResult.points_created} 个点，跳过 {migrationResult.skipped_experiences} 段经历。
            </p>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>项目</CardTitle>
          <CardDescription>先选择一个已有项目，或新建项目。点库现有 {pointCount} 个点。</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {libraryError && (
            <div
              role="alert"
              className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
            >
              <span>{libraryError}</span>
              <Button variant="outline" size="sm" onClick={onRetryLibrary}>
                重试
              </Button>
            </div>
          )}

          {libraryLoading && projects.length === 0 ? (
            <p className="text-sm text-slate-600">正在加载项目…</p>
          ) : creatingNewProject ? (
            <div className="space-y-3">
              <div className="grid gap-3 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <label htmlFor="project-name" className="text-sm font-medium text-slate-700">
                    项目名称
                  </label>
                  <Input
                    id="project-name"
                    value={projectForm.name}
                    onChange={(event) =>
                      setProjectForm({ ...projectForm, name: event.target.value })
                    }
                    placeholder="例如：电商数据分析平台"
                    maxLength={100}
                  />
                </div>
                <div className="space-y-1.5">
                  <label htmlFor="project-type" className="text-sm font-medium text-slate-700">
                    类型
                  </label>
                  <Select
                    value={projectForm.type}
                    onValueChange={(value) =>
                      setProjectForm({ ...projectForm, type: value as ProjectType })
                    }
                  >
                    <SelectTrigger id="project-type">
                      <SelectValue placeholder="选择类型" />
                    </SelectTrigger>
                    <SelectContent>
                      {PROJECT_TYPE_OPTIONS.map((option) => (
                        <SelectItem key={option.value} value={option.value}>
                          {option.label}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <div className="space-y-1.5">
                  <label htmlFor="project-organization" className="text-sm font-medium text-slate-700">
                    组织 / 公司
                  </label>
                  <Input
                    id="project-organization"
                    value={projectForm.organization}
                    onChange={(event) =>
                      setProjectForm({ ...projectForm, organization: event.target.value })
                    }
                    placeholder="可选"
                    maxLength={100}
                  />
                </div>
                <div className="space-y-1.5">
                  <label htmlFor="project-role" className="text-sm font-medium text-slate-700">
                    角色
                  </label>
                  <Input
                    id="project-role"
                    value={projectForm.role}
                    onChange={(event) =>
                      setProjectForm({ ...projectForm, role: event.target.value })
                    }
                    placeholder="可选"
                    maxLength={100}
                  />
                </div>
                <div className="space-y-1.5 sm:col-span-2">
                  <label htmlFor="project-time" className="text-sm font-medium text-slate-700">
                    时间
                  </label>
                  <Input
                    id="project-time"
                    value={projectForm.time}
                    onChange={(event) =>
                      setProjectForm({ ...projectForm, time: event.target.value })
                    }
                    placeholder="例如：2024.03-2024.08"
                    maxLength={100}
                  />
                </div>
              </div>
              {projectError && (
                <p role="alert" className="text-sm text-red-600">
                  {projectError}
                </p>
              )}
              {projectMessage && (
                <p role="status" className="text-sm text-emerald-700">
                  {projectMessage}
                </p>
              )}
              <div className="flex flex-wrap gap-2">
                <Button
                  type="button"
                  onClick={handleCreateProject}
                  disabled={creatingProject}
                  className="gap-2"
                >
                  <Plus className="w-4 h-4" />
                  {creatingProject ? "创建中…" : "创建项目"}
                </Button>
                {projects.length > 0 && (
                  <Button
                    type="button"
                    variant="ghost"
                    onClick={() => {
                      setShowNewProject(false);
                      setProjectError(null);
                    }}
                  >
                    取消
                  </Button>
                )}
              </div>
            </div>
          ) : (
            <div className="space-y-3">
              <div className="flex flex-wrap items-end gap-2">
                <div className="flex-1 min-w-[200px] space-y-1.5">
                  <label htmlFor="existing-project" className="text-sm font-medium text-slate-700">
                    选择项目
                  </label>
                  <Select value={projectId} onValueChange={setProjectId}>
                    <SelectTrigger id="existing-project">
                      <SelectValue placeholder="选择已有项目" />
                    </SelectTrigger>
                    <SelectContent>
                      {projects.map((project) => (
                        <SelectItem key={project.id} value={project.id}>
                          {project.name}
                          {project.organization ? ` · ${project.organization}` : ""}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => {
                    setShowNewProject(true);
                    setProjectError(null);
                  }}
                  className="gap-2"
                >
                  <Plus className="w-4 h-4" />
                  新建项目
                </Button>
              </div>
              {selectedProject && (
                <p className="text-sm text-slate-600">
                  当前项目：<span className="font-medium text-slate-900">{selectedProject.name}</span>
                </p>
              )}
              {projectError && (
                <p role="alert" className="text-sm text-red-600">
                  {projectError}
                </p>
              )}
              {projectMessage && (
                <p role="status" className="text-sm text-emerald-700">
                  {projectMessage}
                </p>
              )}
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>录入经历点</CardTitle>
          <CardDescription>
            描述会保存为点库中一条状态为 <Badge variant="secondary">confirmed</Badge> 的点。
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-1.5">
            <label htmlFor="point-line" className="text-sm font-medium text-slate-700">
              经历描述
            </label>
            <Textarea
              id="point-line"
              value={line}
              onChange={(event) => setLine(event.target.value)}
              placeholder="例如：负责用户行为数据分析，产出周报并推动转化率提升 8%"
              maxLength={2000}
            />
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1.5">
              <label htmlFor="point-tags" className="text-sm font-medium text-slate-700">
                标签
              </label>
              <Input
                id="point-tags"
                value={tags}
                onChange={(event) => setTags(event.target.value)}
                placeholder="用逗号分隔，例如：Python, 数据分析"
              />
            </div>
            <div className="space-y-1.5">
              <label htmlFor="point-metric" className="text-sm font-medium text-slate-700">
                量化结果
              </label>
              <Input
                id="point-metric"
                value={metric}
                onChange={(event) => setMetric(event.target.value)}
                placeholder="可选，例如：转化率提升 8%"
                maxLength={100}
              />
            </div>
          </div>
          {pointError && (
            <div
              role="alert"
              className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
            >
              {pointError}
            </div>
          )}
          {pointMessage && (
            <p role="status" className="text-sm text-emerald-700">
              {pointMessage}
            </p>
          )}
          <Button
            type="button"
            onClick={handleSubmitPoint}
            disabled={submittingPoint || libraryLoading}
            className="gap-2"
          >
            <Save className="w-4 h-4" />
            {submittingPoint ? "保存中…" : "提交到点库"}
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
