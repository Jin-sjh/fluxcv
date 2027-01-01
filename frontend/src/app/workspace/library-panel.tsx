"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { FileUp, Plus, Search, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { apiClient } from "@/lib/api-client";
import { EXPERIENCE_TYPE_OPTIONS, normalizeExperienceType } from "@/lib/experience-type";
import type {
  ExperiencePoint,
  Project,
  ProjectType,
  UserProfile,
  UserProfileUpdate,
} from "@/types";
import { errorMessage } from "./errors";
import { isSelectablePoint } from "./library-shared";
import { ArchiveSection } from "./archive-section";
import { PointHistoryDialog } from "./point-history";
import { PointRow } from "./point-row";
import { ProfileSection } from "./profile-section";
import { ProjectCard } from "./project-card";
import { ResumeImportPanel } from "./resume-import-panel";
import type { ResumeImportState } from "./use-resume-import";

export type LibraryAnchor = "overview" | "profile" | "points" | null;

interface LibraryPanelProps {
  userId: string;
  profile: UserProfile | null;
  profileLoading: boolean;
  profileError: string | null;
  profileRevision: number;
  profileSaving: boolean;
  profileSaveError: string | null;
  profileSaveMessage: string | null;
  onRetryProfile: () => void;
  onSaveProfile: (data: UserProfileUpdate) => void;
  projects: Project[];
  points: ExperiencePoint[];
  archivedPoints: ExperiencePoint[];
  libraryLoading: boolean;
  libraryError: string | null;
  onRetryLibrary: () => void;
  onLibraryChange: () => Promise<void> | void;
  aiAvailable: boolean;
  onGoDraftReview: () => void;
  selectedPointIds: string[];
  onCheckedChange: (pointId: string, checked: boolean) => void;
  onPruneSelected: (existingIds: Set<string>) => void;
  onGoSnapshot: () => void;
  anchor: LibraryAnchor;
  anchorNonce: number;
  importState: ResumeImportState;
  /** D10：本次选择的所选表达（point_id → expression_id）与切换回调 */
  selectedExpressions?: Record<string, string>;
  onSelectedExpressionChange?: (pointId: string, expressionId: string | null) => void;
}

export function LibraryPanel({
  userId,
  profile,
  profileLoading,
  profileError,
  profileRevision,
  profileSaving,
  profileSaveError,
  profileSaveMessage,
  onRetryProfile,
  onSaveProfile,
  projects,
  points,
  archivedPoints,
  libraryLoading,
  libraryError,
  onRetryLibrary,
  onLibraryChange,
  aiAvailable,
  onGoDraftReview,
  selectedPointIds,
  onCheckedChange,
  onPruneSelected,
  onGoSnapshot,
  anchor,
  anchorNonce,
  importState,
  selectedExpressions,
  onSelectedExpressionChange,
}: LibraryPanelProps) {
  const [profileOpen, setProfileOpen] = useState(false);
  const [expandedProjectIds, setExpandedProjectIds] = useState<string[]>([]);
  const [historyPointId, setHistoryPointId] = useState<string | null>(null);
  const [flashMessage, setFlashMessage] = useState<string | null>(null);
  const [showNewProject, setShowNewProject] = useState(false);
  const [showImport, setShowImport] = useState(false);
  const [typeFilter, setTypeFilter] = useState<ProjectType | "all">("all");
  const [keyword, setKeyword] = useState("");
  const [projectForm, setProjectForm] = useState({
    name: "",
    organization: "",
    role: "",
    time: "",
    type: "project" as ProjectType,
  });
  const [creatingProject, setCreatingProject] = useState(false);
  const [projectFormError, setProjectFormError] = useState<string | null>(null);

  const profileSectionRef = useRef<HTMLDivElement | null>(null);
  const projectsSectionRef = useRef<HTMLDivElement | null>(null);
  const summarySectionRef = useRef<HTMLDivElement | null>(null);
  const anchorRef = useRef(anchor);
  anchorRef.current = anchor;
  const handledAnchorNonce = useRef(anchorNonce);

  // 只在显式跳转（深链 / 去选择 / 带入选点）递增 anchorNonce 时定位区段；
  // 普通点击一级入口切回信息库时保持该入口上次的滚动位置，不强制跳回顶部。
  useEffect(() => {
    if (handledAnchorNonce.current === anchorNonce) return;
    handledAnchorNonce.current = anchorNonce;
    const currentAnchor = anchorRef.current;
    if (currentAnchor === "profile") {
      setProfileOpen(true);
      profileSectionRef.current?.scrollIntoView({ block: "start" });
    } else if (currentAnchor === "points") {
      projectsSectionRef.current?.scrollIntoView({ block: "start" });
    } else if (currentAnchor === "overview") {
      summarySectionRef.current?.scrollIntoView({ block: "start" });
    }
  }, [anchorNonce]);

  // 项目/点被删除后清理残留的展开态与勾选态
  useEffect(() => {
    const projectIds = new Set(projects.map((project) => project.id));
    setExpandedProjectIds((prev) => prev.filter((id) => projectIds.has(id)));
    const pointIds = new Set(points.map((point) => point.id));
    onPruneSelected(pointIds);
  }, [projects, points, onPruneSelected]);

  const openHistory = useCallback((point: ExperiencePoint) => {
    setHistoryPointId(point.id);
  }, []);

  const historyTarget = historyPointId
    ? points.find((point) => point.id === historyPointId) ??
      archivedPoints.find((point) => point.id === historyPointId) ??
      null
    : null;

  const pendingCount = points.filter(
    (point) => point.status === "draft" || point.status === "suggested"
  ).length;
  const selectedCount = points.filter(
    (point) => selectedPointIds.includes(point.id) && isSelectablePoint(point)
  ).length;

  const typeCounts = projects.reduce<Record<string, number>>((counts, project) => {
    const type = normalizeExperienceType(project.type);
    counts[type] = (counts[type] ?? 0) + 1;
    return counts;
  }, {});
  const normalizedKeyword = keyword.trim().toLowerCase();
  const filteredProjects = projects.filter((project) => {
    if (typeFilter !== "all" && normalizeExperienceType(project.type) !== typeFilter) return false;
    if (!normalizedKeyword) return true;
    return [project.name, project.organization, project.role]
      .filter(Boolean)
      .some((value) => value.toLowerCase().includes(normalizedKeyword));
  });
  const hasActiveFilter = typeFilter !== "all" || keyword.trim() !== "";
  const clearFilters = () => {
    setTypeFilter("all");
    setKeyword("");
  };

  const toggleProject = (projectId: string) => {
    setExpandedProjectIds((prev) =>
      prev.includes(projectId)
        ? prev.filter((id) => id !== projectId)
        : [...prev, projectId]
    );
  };

  const handleCreateProject = async () => {
    const name = projectForm.name.trim();
    if (!name) {
      setProjectFormError("请填写项目名称");
      return;
    }
    setCreatingProject(true);
    setProjectFormError(null);
    try {
      const created = await apiClient.createProject(userId, {
        name,
        organization: projectForm.organization.trim(),
        role: projectForm.role.trim(),
        time: projectForm.time.trim(),
        type: projectForm.type,
      });
      setProjectForm({ name: "", organization: "", role: "", time: "", type: "project" });
      setShowNewProject(false);
      await onLibraryChange();
      setExpandedProjectIds((prev) => (prev.includes(created.id) ? prev : [...prev, created.id]));
    } catch (error) {
      setProjectFormError(errorMessage(error));
    } finally {
      setCreatingProject(false);
    }
  };

  return (
    <div className="space-y-4 pb-16">
      <div ref={summarySectionRef} className="rounded-lg border border-slate-200 bg-white px-4 py-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          {libraryError ? (
            <span className="flex flex-wrap items-center gap-2 text-sm text-red-700">
              统计加载失败：{libraryError}
              <Button type="button" variant="outline" size="sm" onClick={onRetryLibrary}>
                重试
              </Button>
            </span>
          ) : libraryLoading && projects.length === 0 && points.length === 0 && archivedPoints.length === 0 ? (
            <span className="text-sm text-slate-600">正在加载统计…</span>
          ) : (
            <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-slate-700">
              <span>项目 {projects.length}</span>
              <span>经历点 {points.length + archivedPoints.length}</span>
              <span>待确认 {pendingCount}</span>
              <span>已选 {selectedCount}</span>
            </p>
          )}
          <div className="flex flex-wrap items-center gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="gap-1.5"
              onClick={() => setShowNewProject((value) => !value)}
            >
              <Plus className="h-4 w-4" aria-hidden />
              新建项目
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="gap-1.5"
              onClick={() => setShowImport((value) => !value)}
              aria-expanded={showImport}
            >
              <FileUp className="h-4 w-4" aria-hidden />
              导入简历
            </Button>
          </div>
        </div>
        {showImport && (
          <div className="mt-3 border-t pt-3">
            <ResumeImportPanel
              userId={userId}
              state={importState}
              aiAvailable={aiAvailable}
              projects={projects}
              points={points}
              onRefreshLibrary={onLibraryChange}
              onGoSnapshot={onGoSnapshot}
            />
          </div>
        )}
        {aiAvailable && pendingCount > 0 && (
          <div className="mt-2 flex flex-wrap items-center justify-between gap-2 rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-700">
            <span>还有 {pendingCount} 个经历点待确认</span>
            <Button type="button" variant="outline" size="sm" onClick={onGoDraftReview}>
              去确认
            </Button>
          </div>
        )}
        {!aiAvailable && pendingCount > 0 && (
          <p className="mt-2 text-sm text-slate-600">还有 {pendingCount} 个经历点待确认</p>
        )}
        {showNewProject && (
          <div className="mt-3 space-y-3 border-t border-slate-200 pt-3">
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label htmlFor="new-project-name" className="text-sm font-medium text-slate-700">
                  项目名称
                </label>
                <Input
                  id="new-project-name"
                  value={projectForm.name}
                  onChange={(event) =>
                    setProjectForm({ ...projectForm, name: event.target.value })
                  }
                  placeholder="例如：电商数据分析平台"
                  maxLength={100}
                  disabled={creatingProject}
                />
              </div>
              <div className="space-y-1.5">
                <label htmlFor="new-project-type" className="text-sm font-medium text-slate-700">
                  类型
                </label>
                <Select
                  value={projectForm.type}
                  onValueChange={(value) =>
                    setProjectForm({ ...projectForm, type: value as ProjectType })
                  }
                  disabled={creatingProject}
                >
                  <SelectTrigger id="new-project-type">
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
                <label htmlFor="new-project-org" className="text-sm font-medium text-slate-700">
                  组织 / 公司
                </label>
                <Input
                  id="new-project-org"
                  value={projectForm.organization}
                  onChange={(event) =>
                    setProjectForm({ ...projectForm, organization: event.target.value })
                  }
                  placeholder="可选"
                  maxLength={100}
                  disabled={creatingProject}
                />
              </div>
              <div className="space-y-1.5">
                <label htmlFor="new-project-role" className="text-sm font-medium text-slate-700">
                  角色
                </label>
                <Input
                  id="new-project-role"
                  value={projectForm.role}
                  onChange={(event) =>
                    setProjectForm({ ...projectForm, role: event.target.value })
                  }
                  placeholder="可选"
                  maxLength={100}
                  disabled={creatingProject}
                />
              </div>
              <div className="space-y-1.5 sm:col-span-2">
                <label htmlFor="new-project-time" className="text-sm font-medium text-slate-700">
                  时间
                </label>
                <Input
                  id="new-project-time"
                  value={projectForm.time}
                  onChange={(event) =>
                    setProjectForm({ ...projectForm, time: event.target.value })
                  }
                  placeholder="例如：2024.03-2024.08"
                  maxLength={100}
                  disabled={creatingProject}
                />
              </div>
            </div>
            {projectFormError && (
              <p role="alert" className="text-sm text-red-600">
                {projectFormError}
              </p>
            )}
            <Button type="button" size="sm" onClick={handleCreateProject} disabled={creatingProject}>
              {creatingProject ? "创建中…" : "创建项目"}
            </Button>
          </div>
        )}
      </div>

      <div ref={profileSectionRef}>
        <ProfileSection
          open={profileOpen}
          onToggle={() => setProfileOpen((value) => !value)}
          profile={profile}
          loading={profileLoading}
          error={profileError}
          onRetry={onRetryProfile}
          revision={profileRevision}
          saving={profileSaving}
          saveError={profileSaveError}
          saveMessage={profileSaveMessage}
          onSave={onSaveProfile}
        />
      </div>

      <div ref={projectsSectionRef} className="space-y-3">
        <h3 className="text-sm font-semibold text-slate-900">项目点库</h3>
        {projects.length > 0 && (
          <div className="space-y-2 rounded-md border border-slate-200 bg-white px-3 py-2">
            <div className="flex flex-wrap gap-1.5" role="group" aria-label="按项目类型筛选">
              <button
                type="button"
                aria-pressed={typeFilter === "all"}
                onClick={() => setTypeFilter("all")}
                className={
                  typeFilter === "all"
                    ? "rounded-pill bg-ink px-3 py-1 text-xs font-medium text-white"
                    : "rounded-pill border border-hairline bg-elevated px-3 py-1 text-xs text-body hover:bg-hairline-soft"
                }
              >
                全部 {projects.length}
              </button>
              {EXPERIENCE_TYPE_OPTIONS.map((option) => (
                <button
                  key={option.value}
                  type="button"
                  aria-pressed={typeFilter === option.value}
                  onClick={() => setTypeFilter(option.value)}
                  className={
                    typeFilter === option.value
                      ? "rounded-pill bg-ink px-3 py-1 text-xs font-medium text-white"
                      : "rounded-pill border border-hairline bg-elevated px-3 py-1 text-xs text-body hover:bg-hairline-soft"
                  }
                >
                  {option.label} {typeCounts[option.value] ?? 0}
                </button>
              ))}
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative w-full sm:w-72">
                <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" aria-hidden />
                <Input
                  value={keyword}
                  onChange={(event) => setKeyword(event.target.value)}
                  placeholder="搜索项目名、组织或角色"
                  aria-label="按项目名、组织或角色搜索"
                  className="h-8 pl-8 text-xs"
                />
              </div>
              {hasActiveFilter && (
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={clearFilters}
                  className="h-8 gap-1 text-xs text-slate-600"
                >
                  <X className="h-3.5 w-3.5" aria-hidden />
                  清除筛选
                </Button>
              )}
            </div>
          </div>
        )}
        {libraryError && (
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            <span>{libraryError}</span>
            <Button type="button" variant="outline" size="sm" onClick={onRetryLibrary}>
              重试
            </Button>
          </div>
        )}
        {flashMessage && (
          <p role="status" className="text-sm text-emerald-700">
            {flashMessage}
          </p>
        )}
        {!libraryError && libraryLoading && projects.length === 0 ? (
          <p className="text-sm text-slate-600">正在加载点库…</p>
        ) : libraryError && projects.length === 0 && points.length === 0 ? null : projects.length === 0 && points.length === 0 ? (
          <div className="rounded-md border border-dashed border-slate-300 p-6 text-center">
            <p className="text-sm text-slate-600">还没有项目</p>
            <Button
              type="button"
              variant="outline"
              className="mt-2 gap-1.5"
              onClick={() => setShowNewProject(true)}
            >
              <Plus className="h-4 w-4" aria-hidden />
              新建项目
            </Button>
          </div>
        ) : filteredProjects.length === 0 && projects.length > 0 ? (
          <div className="rounded-md border border-dashed border-slate-300 p-6 text-center">
            <p className="text-sm text-slate-600">当前筛选条件下没有项目</p>
            <Button type="button" variant="outline" size="sm" className="mt-2" onClick={clearFilters}>
              清除筛选
            </Button>
          </div>
        ) : (
          <>
            {filteredProjects.map((project) => (
              <ProjectCard
                key={project.id}
                userId={userId}
                project={project}
                points={points
                  .filter((point) => point.project_id === project.id)
                  .slice()
                  .sort((a, b) => b.created_at.localeCompare(a.created_at))}
                archivedCount={
                  archivedPoints.filter((point) => point.project_id === project.id).length
                }
                selectedIds={selectedPointIds}
                expanded={expandedProjectIds.includes(project.id)}
                onToggleExpanded={toggleProject}
                onCheckedChange={onCheckedChange}
                onChanged={onLibraryChange}
                onShowHistory={openHistory}
                selectedExpressions={selectedExpressions}
                onSelectedExpressionChange={onSelectedExpressionChange}
              />
            ))}
            {points.some(
              (point) => !projects.some((project) => project.id === point.project_id)
            ) && (
              <div className="space-y-2">
                <p className="text-sm text-slate-600">以下点还没有对应的项目信息</p>
                <ul className="divide-y divide-slate-200 rounded-lg border border-slate-200 bg-white">
                  {points
                    .filter(
                      (point) => !projects.some((project) => project.id === point.project_id)
                    )
                    .map((point) => (
                      <PointRow
                        key={point.id}
                        userId={userId}
                        point={point}
                        checked={selectedPointIds.includes(point.id)}
                        onCheckedChange={onCheckedChange}
                        onChanged={onLibraryChange}
                        onShowHistory={openHistory}
                        selectedExpressionId={selectedExpressions?.[point.id]}
                        onSelectedExpressionChange={onSelectedExpressionChange}
                      />
                    ))}
                </ul>
              </div>
            )}
          </>
        )}

        <ArchiveSection
          userId={userId}
          archivedPoints={archivedPoints}
          projects={projects}
          onChanged={onLibraryChange}
          onShowHistory={openHistory}
        />
      </div>

      <div className="sticky bottom-0 -mx-4 mt-4 border-t border-slate-200 bg-slate-50/95 px-4 py-3 backdrop-blur">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm text-slate-700">已选 {selectedCount} 个点</p>
          <Button type="button" size="sm" onClick={onGoSnapshot} disabled={selectedCount === 0}>
            去创建快照
          </Button>
        </div>
      </div>

      <PointHistoryDialog
        key={historyPointId ?? "none"}
        userId={userId}
        point={historyTarget}
        open={historyPointId !== null && historyTarget !== null}
        onOpenChange={(value) => {
          if (!value) setHistoryPointId(null);
        }}
        onChanged={onLibraryChange}
        onRolledBack={(version) => {
          setFlashMessage(`已回滚至 v${version}`);
          window.setTimeout(() => setFlashMessage(null), 5000);
        }}
      />
    </div>
  );
}
