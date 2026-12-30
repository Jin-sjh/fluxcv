"use client";

import type { ReactNode } from "react";
import {
  ChevronDown,
  ChevronLeft,
  Download,
  FileImage,
  FileText,
  LayoutDashboard,
  Lightbulb,
  MessageSquare,
  PanelRight,
  Paperclip,
  Pencil,
  Plus,
  Printer,
  Save,
  Send,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { DEFAULT_RESUME_STYLE, ResumePreview } from "@/components/resume-preview";
import { parseResumeSource } from "@/lib/resume-source";
import { cn } from "@/lib/utils";
import {
  DEMO_AI_GREETING,
  DEMO_AI_QUICK_CHIPS,
  DEMO_CREATED_SNAPSHOT,
  DEMO_DRAFT_REVIEW,
  DEMO_EXPORT_MENU_ITEMS,
  DEMO_GAP,
  DEMO_IMPORT,
  DEMO_INITIAL_MARKUP,
  DEMO_JD,
  DEMO_JD_BRING_IN_MESSAGE,
  DEMO_JD_MATCH,
  DEMO_POINTS,
  DEMO_PROFILE,
  DEMO_PROJECTS,
  DEMO_PROJECT_TYPE_LABELS,
  DEMO_RESUMES,
  DEMO_SCENARIO_LABELS,
  DEMO_STATUS_LABELS,
  DEMO_VIEWING_SNAPSHOT_NOTICE,
} from "./demo-data";
import {
  DEMO_COMPLETE_INDEX,
  DEMO_STEPS,
  type DemoAiSection,
  type DemoConversationMessage,
  type DemoModalTab,
  type DemoView,
} from "./demo-steps";

interface StageActions {
  activeTargetId: string | null;
  onAdvance: () => void;
  onWrongClick: () => void;
}

interface DemoStageProps {
  stepIndex: number;
  view: DemoView;
  onAdvance: () => void;
  onWrongClick: () => void;
}

const BTN_BASE =
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-md px-3 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-link focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50";
const BTN_PRIMARY = `${BTN_BASE} h-8 bg-ink text-white hover:bg-ink/85`;
const BTN_OUTLINE = `${BTN_BASE} h-8 border border-hairline bg-elevated text-ink hover:bg-hairline-soft`;
const BTN_GHOST = `${BTN_BASE} h-8 text-body hover:bg-hairline-soft hover:text-ink`;
const BTN_SMALL = `${BTN_OUTLINE} h-8 px-2.5 text-xs`;

const CHIP =
  "inline-flex items-center rounded-full border border-hairline bg-hairline-soft px-2 py-0.5 text-[11px] font-medium text-slate-600";
const INPUT_DISABLED =
  "w-full rounded-md border border-input bg-elevated px-3 py-2 text-sm text-slate-700 disabled:cursor-not-allowed disabled:bg-slate-50 disabled:opacity-70";

const MODAL_TABS: ReadonlyArray<{
  id: DemoModalTab;
  label: string;
  icon: typeof LayoutDashboard;
}> = [
  { id: "overview", label: "简历信息库", icon: LayoutDashboard },
  { id: "ai", label: "AI 增强", icon: Sparkles },
  { id: "snapshot", label: "快照", icon: FileText },
];

const SECTION_LABELS: Record<Exclude<DemoAiSection, null>, string> = {
  jd: "JD 匹配",
  gap: "补充项目细节",
  import: "导入简历",
  draft: "草稿审阅",
};

function isTarget(actions: StageActions, id: string): boolean {
  return actions.activeTargetId === id;
}

function targetData(id: string, active: boolean): {
  "data-demo-target": string;
  "data-demo-active"?: "true";
} {
  return {
    "data-demo-target": id,
    ...(active ? { "data-demo-active": "true" as const } : {}),
  };
}

function HotspotBadge() {
  return (
    <span data-demo-badge className="demo-hotspot-badge">
      点这里
    </span>
  );
}

function TargetWrap({
  active,
  children,
  className,
}: {
  active: boolean;
  children: ReactNode;
  className?: string;
}) {
  return (
    <span className={cn("relative inline-flex", className)}>
      {children}
      {active && <HotspotBadge />}
    </span>
  );
}

function DemoButton({
  id,
  actions,
  variant = "outline",
  activeWhenTarget = true,
  disabledWhenInactive = false,
  className,
  children,
}: {
  id: string;
  actions: StageActions;
  variant?: "primary" | "outline" | "ghost";
  activeWhenTarget?: boolean;
  disabledWhenInactive?: boolean;
  className?: string;
  children: ReactNode;
}) {
  const active = isTarget(actions, id);
  const disabled = disabledWhenInactive && !active;
  const base = variant === "primary" ? BTN_PRIMARY : variant === "ghost" ? BTN_GHOST : BTN_OUTLINE;
  if (!active && !disabled) {
    return (
      <button
        type="button"
        data-demo-target={id}
        onClick={actions.onWrongClick}
        className={cn(base, className)}
      >
        {children}
      </button>
    );
  }
  return (
    <TargetWrap active={active}>
      <button
        type="button"
        {...targetData(id, active)}
        onClick={active ? actions.onAdvance : undefined}
        disabled={disabled}
        aria-disabled={disabled ? "true" : undefined}
        className={cn(base, active && activeWhenTarget && "demo-highlight", className)}
      >
        {children}
      </button>
    </TargetWrap>
  );
}

function DisabledButton({
  variant = "outline",
  className,
  children,
}: {
  variant?: "primary" | "outline" | "ghost";
  className?: string;
  children: ReactNode;
}) {
  const base = variant === "primary" ? BTN_PRIMARY : variant === "ghost" ? BTN_GHOST : BTN_OUTLINE;
  return (
    <button
      type="button"
      disabled
      aria-disabled="true"
      className={cn(base, "cursor-not-allowed", className)}
    >
      {children}
    </button>
  );
}

export function DemoStage({ stepIndex, view, onAdvance, onWrongClick }: DemoStageProps) {
  const activeTargetId =
    stepIndex < DEMO_COMPLETE_INDEX ? (DEMO_STEPS[stepIndex]?.targetId ?? null) : null;
  const actions: StageActions = { activeTargetId, onAdvance, onWrongClick };

  if (view.scene === "complete") {
    return <CompleteStage />;
  }
  if (view.scene === "resumes") {
    return <ResumeListStage actions={actions} />;
  }
  return <WorkspaceStage view={view} actions={actions} />;
}

function formatDemoTime(iso: string): string {
  return iso.slice(0, 16).replace("T", " ");
}

function ResumeListStage({ actions }: { actions: StageActions }) {
  const firstActive = isTarget(actions, "resume-edit-bytedance");

  return (
    <section aria-label="我的简历（演示）" className="min-w-0 space-y-4">
      <header className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-hairline bg-elevated px-4 py-3 shadow-level-1">
        <div className="flex min-w-0 items-center gap-2">
          <h1 className="truncate text-base font-semibold text-slate-900">我的简历</h1>
          <span className="shrink-0 text-xs text-slate-500">{DEMO_RESUMES.length} 份</span>
        </div>
        <DisabledButton variant="primary" className="gap-1.5">
          <Plus className="h-4 w-4" aria-hidden />
          新建简历
        </DisabledButton>
      </header>

      <div className="space-y-3">
        {DEMO_RESUMES.map((resume, index) => {
          const isFirst = index === 0;
          const active = isFirst && firstActive;
          const applied = resume.appliedTo
            ? `${resume.appliedTo.company} · ${resume.appliedTo.position} · ${resume.appliedTo.channel} · ${formatDemoTime(resume.appliedTo.appliedAt)}`
            : null;
          const jd = [resume.jd.company, resume.jd.position].filter(Boolean).join(" · ");
          return (
            <article
              key={resume.id}
              className="rounded-xl border border-hairline bg-elevated p-4 shadow-level-1"
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0 space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="text-sm font-semibold text-slate-900">{resume.title}</h2>
                    <span className={CHIP}>{DEMO_STATUS_LABELS[resume.status]}</span>
                    <span className={CHIP}>{DEMO_SCENARIO_LABELS[resume.scenario]}</span>
                  </div>
                  <p className="text-xs text-slate-500">{jd || "无 JD / 岗位"}</p>
                  <p className="text-xs text-slate-500">
                    创建 {formatDemoTime(resume.createdAt)} · 更新 {formatDemoTime(resume.updatedAt)}
                  </p>
                  {applied && <p className="text-xs text-slate-500">投递：{applied}</p>}
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  {isFirst ? (
                    <TargetWrap active={active}>
                      <button
                        type="button"
                        {...targetData("resume-edit-bytedance", active)}
                        onClick={active ? actions.onAdvance : actions.onWrongClick}
                        className={cn(BTN_SMALL, "gap-1", active && "demo-highlight")}
                      >
                        <Pencil className="h-3.5 w-3.5" aria-hidden />
                        编辑
                      </button>
                      {active && null}
                    </TargetWrap>
                  ) : (
                    <DisabledButton className="gap-1">
                      <Pencil className="h-3.5 w-3.5" aria-hidden />
                      编辑
                    </DisabledButton>
                  )}
                  <DisabledButton className="gap-1">
                    <Trash2 className="h-3.5 w-3.5" aria-hidden />
                    删除
                  </DisabledButton>
                </div>
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}

function CompleteStage() {
  return (
    <section
      aria-label="演示完成"
      data-demo-complete
      tabIndex={-1}
      className="min-w-0 space-y-4 rounded-xl border border-hairline bg-elevated p-4 shadow-level-1 focus:outline-none sm:p-6"
    >
      <div className="space-y-1">
        <p className="text-xs font-medium text-link">演示完成</p>
        <h1 className="text-xl font-semibold text-ink">全部 18 步体验完成</h1>
        <p className="text-sm text-muted-foreground">
          你已完整体验从简历列表、信息库选点、快照、导出菜单到 AI 增强四项的流程。
        </p>
      </div>

      <div className="space-y-1 rounded-md border border-slate-200 bg-slate-50 p-3" data-demo-adopted>
        <p className="text-sm font-medium text-slate-900">审阅采纳后的文案</p>
        <p className="text-sm text-slate-700">{DEMO_DRAFT_REVIEW.revised}</p>
        <p className="text-xs text-slate-500">{DEMO_DRAFT_REVIEW.adoptMessage}</p>
      </div>

      <div className="space-y-2">
        <h2 className="text-sm font-semibold text-slate-900">全流程结果摘要</h2>
        <ul className="list-disc space-y-1 pl-5 text-sm text-slate-700">
          <li>浏览 3 份预置简历并打开「{DEMO_RESUMES[0]?.title}」，在只读 A4 预览中查看内容</li>
          <li>
            简历信息库：张明档案、{DEMO_PROJECTS.length} 个预置项目与 {DEMO_POINTS.length} 个经历点；勾选
            pt-01 后显示「已选 1 条」
          </li>
          <li>
            快照：创建并查看「{DEMO_CREATED_SNAPSHOT.title}」（快照已生成，演示未写入真实数据）
          </li>
          <li>
            导出菜单：Markdown (.md)、Markdown (.txt)、PDF（打印另存）、PNG 长图 (.png)；点击 PNG
            得到预设提示，不产生真实文件
          </li>
          <li>
            AI 增强 · 解析 JD：识别字节跳动算法 JD，推荐 pt-01 与 pt-02，并带入所选（{DEMO_JD_BRING_IN_MESSAGE}）
          </li>
          <li>
            AI 增强 · 补充项目细节：追问后生成 1 条补全经历点（{DEMO_GAP.createdMessage}）
          </li>
          <li>
            AI 增强 · 导入简历：解析示例简历「{DEMO_IMPORT.filename}」（{DEMO_IMPORT.parsedMessage}）
          </li>
          <li>
            AI 增强 · 优化项目描述：查看审阅建议并采纳（{DEMO_DRAFT_REVIEW.adoptMessage}）
          </li>
        </ul>
      </div>

      <div
        role="status"
        data-demo-no-side-effect
        className="rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800"
      >
        演示未调用真实 AI、未扣积分、未写入真实账号数据。
      </div>
    </section>
  );
}

function WorkspaceStage({ view, actions }: { view: DemoView; actions: StageActions }) {
  const markup = view.viewingSnapshot ? DEMO_CREATED_SNAPSHOT.markup : DEMO_INITIAL_MARKUP;
  const doc = parseResumeSource(markup);
  const title = DEMO_CREATED_SNAPSHOT.title;
  const functionTargetId =
    actions.activeTargetId === "workspace-function-ai-open"
      ? "workspace-function-ai-open"
      : "workspace-function-open";
  const exportActive = isTarget(actions, "workspace-export-open");

  return (
    <section aria-label="工作区（演示）" className="relative min-w-0 space-y-3">
      <header className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-hairline bg-elevated px-3 py-2 shadow-level-1">
        <div className="flex min-w-0 items-center gap-2">
          <button
            type="button"
            onClick={actions.onWrongClick}
            className="flex shrink-0 items-center gap-0.5 text-sm text-slate-500 transition hover:text-slate-900"
          >
            <ChevronLeft className="h-4 w-4" aria-hidden />
            我的简历
          </button>
          <span className="h-4 w-px shrink-0 bg-slate-200" aria-hidden />
          <h1 className="truncate text-sm font-semibold text-slate-900">{title}</h1>
          <span className={CHIP}>草稿</span>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <DisabledButton className="gap-1.5">
            <Save className="h-4 w-4" aria-hidden />
            保存
          </DisabledButton>

          <div className="relative">
            <TargetWrap active={exportActive}>
              <button
                type="button"
                {...targetData("workspace-export-open", exportActive)}
                onClick={exportActive ? actions.onAdvance : actions.onWrongClick}
                aria-haspopup="menu"
                aria-expanded={view.exportMenuOpen}
                className={cn(BTN_PRIMARY, "gap-1.5", exportActive && "demo-highlight")}
              >
                <Download className="h-4 w-4" aria-hidden />
                导出
                <ChevronDown className="h-3.5 w-3.5" aria-hidden />
              </button>
            </TargetWrap>
            {view.exportMenuOpen && (
              <div
                role="menu"
                aria-label="导出格式"
                data-demo-export-menu
                className="absolute right-0 top-full z-30 mt-2 w-60 rounded-md border border-hairline bg-elevated p-1 shadow-level-2"
              >
                {DEMO_EXPORT_MENU_ITEMS.map((item) => {
                  const Icon =
                    item.action === "pdf"
                      ? Printer
                      : item.action === "png"
                        ? FileImage
                        : FileText;
                  const isPng = item.action === "png";
                  const id = "export-item-png";
                  const active = isPng && isTarget(actions, id);
                  return (
                    <button
                      key={item.action}
                      type="button"
                      role="menuitem"
                      {...(isPng ? targetData(id, active) : {})}
                      onClick={active ? actions.onAdvance : actions.onWrongClick}
                      className={cn(
                        "relative flex w-full items-center gap-2 rounded px-2.5 py-2 text-left text-sm text-body transition-colors hover:bg-hairline-soft hover:text-ink focus-visible:bg-hairline-soft focus-visible:outline-none",
                        active && "demo-highlight bg-link-soft/40"
                      )}
                    >
                      <Icon className="h-4 w-4 shrink-0" aria-hidden />
                      <span className="flex-1">{item.label}</span>
                      {active && <HotspotBadge />}
                    </button>
                  );
                })}
              </div>
            )}
          </div>

          <DemoButton id={functionTargetId} actions={actions} variant="outline" className="gap-1.5">
            <PanelRight className="h-4 w-4" aria-hidden />
            功能
          </DemoButton>
        </div>
      </header>

      {view.viewingSnapshot && (
        <div
          role="status"
          data-demo-viewing-snapshot
          className="rounded-md border border-sky-200 bg-sky-50 px-3 py-2 text-sm text-sky-800"
        >
          {DEMO_VIEWING_SNAPSHOT_NOTICE}
        </div>
      )}
      {view.exportMessage && (
        <p
          role="status"
          data-demo-export-message
          className="rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800"
        >
          {view.exportMessage}
        </p>
      )}

      {view.modalOpen && <WorkspaceModal view={view} actions={actions} />}

      <div className="grid min-w-0 gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(0,860px)]">
        <aside className="min-w-0 space-y-3 rounded-xl border border-slate-200/70 bg-white p-3 shadow-level-1">
          <div className="flex flex-wrap items-center gap-2">
            <div
              role="group"
              aria-label="编辑模式切换"
              className="inline-flex rounded-pill bg-hairline-soft p-1"
            >
              <button
                type="button"
                disabled
                aria-disabled="true"
                className="rounded-full bg-elevated px-3 py-1 text-xs font-medium text-ink shadow-level-1 disabled:cursor-not-allowed"
              >
                编辑模式
              </button>
              <button
                type="button"
                disabled
                aria-disabled="true"
                className="rounded-full px-3 py-1 text-xs font-medium text-mute disabled:cursor-not-allowed"
              >
                源码模式
              </button>
            </div>
            <span className="text-xs text-slate-500">演示中只读，不能修改内容</span>
          </div>

          <div className="space-y-1.5">
            <label htmlFor="demo-resume-title" className="text-xs font-medium text-slate-600">
              简历标题
            </label>
            <input
              id="demo-resume-title"
              type="text"
              value={title}
              readOnly
              disabled
              aria-disabled="true"
              className={INPUT_DISABLED}
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor="demo-resume-source" className="text-xs font-medium text-slate-600">
              简历源码（只读）
            </label>
            <textarea
              id="demo-resume-source"
              value={markup}
              readOnly
              disabled
              aria-disabled="true"
              rows={16}
              className={cn(
                INPUT_DISABLED,
                "resize-none whitespace-pre font-mono text-xs leading-5"
              )}
            />
          </div>
          <p className="text-xs text-muted-foreground">
            演示模式下输入框、文本域、选择框与编辑控件全部禁用。
          </p>
        </aside>

        <div className="min-w-0 rounded-xl border border-slate-200/70 bg-slate-100 p-3 shadow-level-1">
          <div className="mb-2 flex items-center justify-between text-xs text-slate-500">
            <span>实时预览（A4）</span>
            <span>只读</span>
          </div>
          <div className="max-w-full overflow-auto" data-demo-preview-scroll>
            <div className="mx-auto w-fit">
              <ResumePreview document={doc} styleSettings={DEFAULT_RESUME_STYLE} />
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

function WorkspaceModal({ view, actions }: { view: DemoView; actions: StageActions }) {
  return (
    <div className="relative z-40 lg:fixed lg:inset-0" data-demo-modal>
      <div className="fixed inset-0 hidden bg-slate-900/30 lg:block" aria-hidden />
      <div
        role="dialog"
        aria-modal="true"
        aria-label="工作区功能"
        className="relative z-50 flex w-full min-w-0 flex-col rounded-panel border border-hairline bg-elevated p-4 shadow-level-2 focus:outline-none sm:p-6 lg:fixed lg:left-[calc(50%+158px)] lg:top-1/2 lg:max-h-[94vh] lg:w-[min(1100px,calc(100vw-380px))] lg:max-w-none lg:-translate-x-1/2 lg:-translate-y-1/2 lg:overflow-y-auto"
      >
        <div className="mb-4 flex items-center justify-between gap-2">
          <h2 className="text-xl font-semibold text-ink">工作区功能</h2>
          <button
            type="button"
            onClick={actions.onWrongClick}
            className={cn(BTN_GHOST, "gap-1")}
          >
            <X className="h-4 w-4" aria-hidden />
            收起
          </button>
        </div>

        <div className="space-y-4">
          <div
            role="tablist"
            aria-label="工作区功能入口"
            className="flex w-full flex-wrap gap-1 rounded-panel bg-hairline-soft p-1 sm:inline-flex sm:w-auto sm:rounded-pill"
          >
            {MODAL_TABS.map((tab) => {
              const Icon = tab.icon;
              const targetId = `modal-tab-${tab.id}`;
              const active = isTarget(actions, targetId);
              const selected = view.activeTab === tab.id;
              return (
                <TargetWrap key={tab.id} active={active} className="inline-flex">
                  <button
                    type="button"
                    role="tab"
                    aria-selected={selected}
                    {...targetData(targetId, active)}
                    onClick={active ? actions.onAdvance : actions.onWrongClick}
                    className={cn(
                      "inline-flex items-center gap-2 rounded-md px-3 py-2 text-sm font-medium transition-colors",
                      selected ? "bg-elevated text-ink shadow-level-1" : "text-body hover:bg-elevated/60",
                      active && "demo-highlight"
                    )}
                  >
                    <Icon className="h-4 w-4" aria-hidden />
                    {tab.label}
                  </button>
                </TargetWrap>
              );
            })}
          </div>

          {view.activeTab === "overview" && <LibraryPanel view={view} actions={actions} />}
          {view.activeTab === "snapshot" && <SnapshotPanel view={view} actions={actions} />}
          {view.activeTab === "ai" && <AiPanel view={view} actions={actions} />}
        </div>
      </div>
    </div>
  );
}

function LibraryPanel({ view, actions }: { view: DemoView; actions: StageActions }) {
  const selectedSet = new Set(view.selectedPointIds);
  return (
    <div className="space-y-4" data-demo-library>
      <section
        aria-label="预置档案"
        className="space-y-2 rounded-lg border border-slate-200 bg-slate-50/70 p-3 text-sm"
      >
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="text-sm font-semibold text-slate-900">档案 · {DEMO_PROFILE.name}</h3>
          <span className={CHIP}>{DEMO_PROFILE.phone}</span>
          <span className={CHIP}>{DEMO_PROFILE.email}</span>
        </div>
        <div className="space-y-1 text-xs text-slate-600">
          {DEMO_PROFILE.education.map((item) => (
            <p key={item.school}>
              {item.school} · {item.major} · {item.degree} · {item.time} · GPA {item.gpa}
              {item.ranking ? ` · 排名${item.ranking}` : ""}
            </p>
          ))}
          <p>技能：{DEMO_PROFILE.skills.join("、")}</p>
          <p>求职意向：{DEMO_PROFILE.jobIntention.positions.join(" / ")}（{DEMO_PROFILE.jobIntention.cities.join("、")}）</p>
          <p>自我评价：{DEMO_PROFILE.selfEvaluation}</p>
        </div>
      </section>

      <div className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold text-slate-900">
            预置项目与经历点（{DEMO_PROJECTS.length} 个项目 / {DEMO_POINTS.length} 条经历点）
          </h3>
          <span className="text-xs text-slate-500">仅高亮经历点可勾选，其余控件禁用</span>
        </div>
        {DEMO_PROJECTS.map((project) => {
          const points = DEMO_POINTS.filter((point) => point.projectId === project.id);
          return (
            <section
              key={project.id}
              aria-label={`${project.name} 经历点`}
              className="rounded-lg border border-slate-200 bg-white p-3"
            >
              <div className="flex flex-wrap items-center gap-2">
                <h4 className="text-sm font-semibold text-slate-900">{project.name}</h4>
                <span className={CHIP}>{DEMO_PROJECT_TYPE_LABELS[project.type]}</span>
                <span className="text-xs text-slate-500">
                  {project.organization} · {project.role} · {project.time}
                </span>
              </div>
              <div className="mt-2 space-y-2">
                {points.map((point) => {
                  const targetId = "library-point-pt-01";
                  const isStepPoint = point.id === "pt-01";
                  const activePoint = isStepPoint && isTarget(actions, targetId);
                  const checked = selectedSet.has(point.id);
                  return (
                    <div
                      key={point.id}
                      className={cn(
                        "relative flex items-start gap-2 rounded-md border border-slate-200 p-2",
                        activePoint && "demo-highlight border-link/50"
                      )}
                    >
                      <input
                        id={`demo-point-${point.id}`}
                        type="checkbox"
                        checked={checked}
                        disabled={!activePoint}
                        readOnly={!activePoint}
                        aria-disabled={!activePoint ? "true" : undefined}
                        data-demo-target={isStepPoint ? targetId : undefined}
                        data-demo-active={activePoint ? "true" : undefined}
                        data-demo-point={point.id}
                        onChange={activePoint ? actions.onAdvance : undefined}
                        className={cn(
                          "mt-0.5 h-4 w-4 shrink-0 accent-[#2563eb] disabled:cursor-not-allowed disabled:opacity-50",
                          activePoint && "demo-highlight"
                        )}
                      />
                      <label
                        htmlFor={`demo-point-${point.id}`}
                        className="min-w-0 flex-1 space-y-1 text-sm"
                      >
                        <span className="block text-slate-800">{point.line}</span>
                        <span className="flex flex-wrap items-center gap-1">
                          <span className="text-xs text-slate-400">{point.id}</span>
                          {point.tags.map((tag) => (
                            <span key={tag} className={CHIP}>
                              {tag}
                            </span>
                          ))}
                          {point.status !== "confirmed" && (
                            <span className={CHIP}>
                              {point.status === "draft" ? "草稿" : "AI 建议"}
                            </span>
                          )}
                          {point.metric && (
                            <span className="text-xs text-slate-500">量化：{point.metric}</span>
                          )}
                        </span>
                      </label>
                      {activePoint && <HotspotBadge />}
                    </div>
                  );
                })}
              </div>
            </section>
          );
        })}
      </div>

      <div className="sticky bottom-0 flex flex-wrap items-center justify-between gap-2 rounded-md border border-hairline bg-elevated/95 px-3 py-2 shadow-level-1 backdrop-blur">
        <span className="text-sm font-medium text-slate-800" data-demo-selected-count>
          已选 {view.selectedPointIds.length} 条
        </span>
        <button type="button" onClick={actions.onWrongClick} className={BTN_SMALL}>
          去创建快照
        </button>
      </div>
    </div>
  );
}

function SnapshotPanel({ view, actions }: { view: DemoView; actions: StageActions }) {
  const selectedPoints = DEMO_POINTS.filter((point) => view.selectedPointIds.includes(point.id));
  const projectCount = new Set(selectedPoints.map((point) => point.projectId)).size;
  const createActive = isTarget(actions, "snapshot-create");
  const viewActive = isTarget(actions, "snapshot-view-created");

  return (
    <div className="space-y-4" data-demo-snapshot-panel>
      <section className="space-y-3 rounded-lg border border-slate-200 bg-white p-4">
        <div>
          <h3 className="text-base font-semibold text-slate-900">创建快照</h3>
          <p className="text-sm text-muted-foreground">
            用信息库面板勾选的点创建草稿快照，不需要填写 JD。标题留空时自动生成当天日期加序号。
          </p>
        </div>

        <div className="space-y-2 rounded-md border border-slate-200 bg-slate-50 p-3">
          <p className="text-sm font-medium text-slate-700">
            当前选择：{selectedPoints.length} 个点（{projectCount} 个项目）
          </p>
          <ul className="list-disc space-y-1 pl-5 text-sm text-slate-600">
            {selectedPoints.map((point) => (
              <li key={point.id}>{point.line}</li>
            ))}
          </ul>
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <div className="space-y-1.5">
            <label htmlFor="demo-snapshot-title" className="text-sm font-medium text-slate-700">
              快照标题
            </label>
            <input
              id="demo-snapshot-title"
              type="text"
              value={DEMO_CREATED_SNAPSHOT.title}
              readOnly
              disabled
              aria-disabled="true"
              className={INPUT_DISABLED}
            />
            <p className="text-xs text-slate-500">留空将使用自动生成的标题，可自行修改（演示中禁用）。</p>
          </div>
          <div className="space-y-1.5">
            <label htmlFor="demo-snapshot-scenario" className="text-sm font-medium text-slate-700">
              简历场景
            </label>
            <select
              id="demo-snapshot-scenario"
              defaultValue="campus_recruit"
              disabled
              aria-disabled="true"
              className={cn(INPUT_DISABLED, "h-9 py-0")}
            >
              <option value="campus_recruit">校招</option>
              <option value="internship">实习</option>
              <option value="social_recruit">社招</option>
            </select>
          </div>
        </div>

        {view.snapshotMessage && (
          <p role="status" data-demo-snapshot-message className="text-sm text-emerald-700">
            {view.snapshotMessage}
          </p>
        )}

        <TargetWrap active={createActive}>
          <button
            type="button"
            {...targetData("snapshot-create", createActive)}
            onClick={createActive ? actions.onAdvance : undefined}
            disabled={!createActive}
            aria-disabled={!createActive ? "true" : undefined}
            className={cn(BTN_PRIMARY, "gap-2", createActive && "demo-highlight")}
          >
            <FileText className="h-4 w-4" aria-hidden />
            创建快照
          </button>
        </TargetWrap>
      </section>

      {view.snapshotCreated && (
        <section
          className="space-y-2 rounded-lg border border-slate-200 bg-white p-4"
          data-demo-created-snapshot
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-sm font-semibold text-slate-900">{DEMO_CREATED_SNAPSHOT.title}</h3>
              <span className={CHIP}>草稿</span>
              <span className={CHIP}>校招</span>
            </div>
            <TargetWrap active={viewActive}>
              <button
                type="button"
                {...targetData("snapshot-view-created", viewActive)}
                onClick={viewActive ? actions.onAdvance : undefined}
                disabled={!viewActive}
                aria-disabled={!viewActive ? "true" : undefined}
                className={cn(BTN_SMALL, "gap-1", viewActive && "demo-highlight")}
              >
                查看快照
              </button>
            </TargetWrap>
          </div>
          <p className="text-xs text-slate-500">已选 1 个点 · 预置快照源码已生成</p>
        </section>
      )}
    </div>
  );
}

function ConversationMessage({ message }: { message: DemoConversationMessage }) {
  if (message.role === "user") {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] rounded-md bg-slate-900 px-3 py-2 text-sm text-white">
          {message.text}
        </div>
      </div>
    );
  }
  return (
    <div className="flex gap-2">
      <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-ink text-white">
        <Lightbulb className="h-3.5 w-3.5" aria-hidden />
      </span>
      <div className="min-w-0 space-y-1">
        <div className="rounded-md border border-hairline bg-hairline-soft px-3 py-2 text-sm text-body">
          {message.text}
        </div>
        {message.tag && <span className={CHIP}>{message.tag}</span>}
      </div>
    </div>
  );
}

function AiPanel({ view, actions }: { view: DemoView; actions: StageActions }) {
  const section = view.aiSection;
  return (
    <div className="space-y-4" data-demo-ai-panel>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="text-base font-semibold text-slate-900">AI 增强</h3>
          <p className="text-sm text-muted-foreground">
            粘贴 JD、简历原文或描述你想做什么，我来判断功能并带你完成处理。
          </p>
        </div>
        <DisabledButton className="gap-1">
          <Trash2 className="h-4 w-4" aria-hidden />
          清空对话
        </DisabledButton>
      </div>

      <div className="grid gap-4 lg:grid-cols-[minmax(280px,360px)_minmax(0,1fr)] lg:items-start">
        <section
          aria-label="AI 对话"
          className="flex min-h-[320px] min-w-0 flex-col overflow-hidden rounded-lg border border-slate-200 bg-white"
        >
          <div className="flex items-center justify-between gap-2 border-b border-slate-200 px-3 py-2 text-sm font-medium text-slate-700">
            <span className="flex items-center gap-2">
              <MessageSquare className="h-4 w-4" aria-hidden />
              对话
            </span>
            {section && <span className={CHIP}>{SECTION_LABELS[section]}</span>}
          </div>

          <div
            className="min-h-[96px] flex-1 space-y-3 overflow-y-auto px-3 py-3"
            data-demo-conversation
          >
            {view.conversation.length === 0 ? (
              <p className="text-sm text-slate-500">{DEMO_AI_GREETING}</p>
            ) : (
              view.conversation.map((message) => (
                <ConversationMessage key={message.id} message={message} />
              ))
            )}
          </div>

          <div className="space-y-2 border-t border-slate-200 px-3 py-3">
            <div className="flex flex-wrap gap-1.5">
              {DEMO_AI_QUICK_CHIPS.map((chip) => {
                const id = `ai-chip-${chip.section}`;
                const active = isTarget(actions, id);
                const selected = section === chip.section;
                return (
                  <TargetWrap key={chip.section} active={active} className="inline-flex">
                    <button
                      type="button"
                      {...targetData(id, active)}
                      onClick={active ? actions.onAdvance : actions.onWrongClick}
                      className={cn(
                        "inline-flex h-7 items-center rounded-full border px-3 text-xs font-medium transition-colors",
                        selected
                          ? "border-hairline bg-hairline-soft text-ink"
                          : "border-hairline bg-elevated text-body hover:bg-hairline-soft hover:text-ink",
                        active && "demo-highlight"
                      )}
                    >
                      {chip.label}
                    </button>
                  </TargetWrap>
                );
              })}
            </div>

            <textarea
              aria-label="AI 增强输入"
              disabled
              readOnly
              aria-disabled="true"
              rows={3}
              placeholder="演示模式下输入已禁用，请按引导点击高亮控件。"
              className={cn(INPUT_DISABLED, "resize-none")}
            />

            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <DisabledButton className="gap-1">
                  <Paperclip className="h-4 w-4" aria-hidden />
                  添加附件
                </DisabledButton>
                <span className="text-xs text-muted-foreground">0/2000</span>
              </div>
              <DisabledButton variant="primary" className="gap-1">
                <Send className="h-4 w-4" aria-hidden />
                发送
              </DisabledButton>
            </div>
          </div>
        </section>

        <aside aria-label="AI 处理区" className="min-w-0 rounded-lg border border-slate-200 bg-white p-3">
          {section === null ? (
            <div className="flex min-h-[240px] flex-col items-center justify-center gap-2 rounded-md border border-dashed border-slate-200 bg-slate-50/60 px-4 py-8 text-center text-sm text-slate-500">
              <Sparkles className="h-5 w-5 text-slate-400" aria-hidden />
              <p>在左侧输入内容，或点选快捷按钮开始。</p>
              <p className="text-xs">进入功能后，这里只展示结果与操作。</p>
            </div>
          ) : (
            <div className="mb-2 flex items-center justify-between gap-2">
              <span className="text-xs text-muted-foreground">
                当前功能：
                <span className="font-medium text-slate-900">{SECTION_LABELS[section]}</span>
              </span>
              <button type="button" onClick={actions.onWrongClick} className={BTN_GHOST}>
                返回主窗口
              </button>
            </div>
          )}

          {section === "jd" && <JdResult view={view} actions={actions} />}
          {section === "gap" && <GapResult view={view} actions={actions} />}
          {section === "import" && <ImportResult view={view} actions={actions} />}
          {section === "draft" && <DraftResult view={view} actions={actions} />}
        </aside>
      </div>
    </div>
  );
}

function JdResult({ view, actions }: { view: DemoView; actions: StageActions }) {
  const active = isTarget(actions, "ai-jd-bring-in");
  const recommended = DEMO_JD_MATCH.recommended.map((item) => ({
    ...item,
    point: DEMO_POINTS.find((point) => point.id === item.pointId),
  }));

  return (
    <div className="space-y-3" data-demo-jd-result>
      <div className="space-y-1 rounded-md border border-slate-200 bg-slate-50 p-3">
        <p className="text-xs text-slate-500">预置 JD（只读）</p>
        <p className="text-sm font-medium text-slate-900">
          {DEMO_JD.company} · {DEMO_JD.position}
        </p>
        <p className="text-sm text-slate-600">{DEMO_JD.text}</p>
      </div>

      <div className="space-y-2">
        <p className="text-sm font-medium text-slate-800">匹配推荐经历点（2 条）</p>
        {recommended.map(({ pointId, reason, point }) => (
          <div key={pointId} className="space-y-1 rounded-md border border-slate-200 p-3 text-sm">
            <div className="flex flex-wrap items-center gap-2">
              <span className={CHIP}>{pointId}</span>
              <span className="font-medium text-slate-900">{point?.line}</span>
            </div>
            <p className="text-xs text-slate-500">{reason}</p>
            {point?.metric && <p className="text-xs text-slate-500">量化：{point.metric}</p>}
          </div>
        ))}
      </div>

      <TargetWrap active={active}>
        <button
          type="button"
          {...targetData("ai-jd-bring-in", active)}
          onClick={active ? actions.onAdvance : undefined}
          disabled={!active}
          aria-disabled={!active ? "true" : undefined}
          className={cn(BTN_PRIMARY, active && "demo-highlight")}
        >
          带入所选点
        </button>
      </TargetWrap>
      {view.jdBringIn && (
        <p role="status" data-demo-jd-brought-in className="text-sm text-emerald-700">
          {DEMO_JD_BRING_IN_MESSAGE}
        </p>
      )}
    </div>
  );
}

function GapResult({ view, actions }: { view: DemoView; actions: StageActions }) {
  const active = isTarget(actions, "ai-gap-use-preset");
  const project = DEMO_PROJECTS.find((item) => item.id === DEMO_GAP.projectId);

  return (
    <div className="space-y-3" data-demo-gap-result>
      <div className="space-y-2 rounded-md border border-slate-200 bg-slate-50 p-3">
        <p className="text-xs text-slate-500">
          AI 追问 · 项目：{project?.name ?? "抖音电商推荐算法"}
        </p>
        <p className="text-sm font-medium text-slate-900">{DEMO_GAP.requirement}</p>
        <p className="text-sm text-slate-700">{DEMO_GAP.question}</p>
      </div>

      {!view.gapAnswered ? (
        <>
          <div className="space-y-1">
            <p className="text-xs text-slate-500">预设回答（演示只读）</p>
            <textarea
              aria-label="预设回答"
              value={DEMO_GAP.sampleAnswer}
              disabled
              readOnly
              aria-disabled="true"
              rows={3}
              className={cn(INPUT_DISABLED, "resize-none")}
            />
          </div>
          <TargetWrap active={active}>
            <button
              type="button"
              {...targetData("ai-gap-use-preset", active)}
              onClick={active ? actions.onAdvance : undefined}
              disabled={!active}
              aria-disabled={!active ? "true" : undefined}
              className={cn(BTN_PRIMARY, active && "demo-highlight")}
            >
              使用预设回答
            </button>
          </TargetWrap>
        </>
      ) : (
        <div
          className="space-y-2 rounded-md border border-emerald-200 bg-emerald-50/60 p-3"
          data-demo-gap-completed
        >
          <p role="status" className="text-sm font-medium text-emerald-800">
            {DEMO_GAP.createdMessage}
          </p>
          <div className="space-y-1 rounded-md border border-slate-200 bg-white p-3 text-sm">
            <p className="text-slate-900">{DEMO_GAP.completedPoint.line}</p>
            <p className="text-xs text-slate-500">metric：{DEMO_GAP.completedPoint.metric}</p>
            <div className="flex flex-wrap gap-1">
              {DEMO_GAP.completedPoint.tags.map((tag) => (
                <span key={tag} className={CHIP}>
                  {tag}
                </span>
              ))}
            </div>
            <p className="text-xs text-slate-500">原文：{DEMO_GAP.sampleAnswer}</p>
          </div>
        </div>
      )}
    </div>
  );
}

function ImportResult({ view, actions }: { view: DemoView; actions: StageActions }) {
  const active = isTarget(actions, "ai-import-use-sample");

  return (
    <div className="space-y-3" data-demo-import-result>
      <div className="space-y-2 rounded-md border border-dashed border-slate-300 bg-slate-50 p-4">
        <p className="text-sm font-medium text-slate-800">导入简历</p>
        <p className="text-xs text-slate-500">{DEMO_IMPORT.fileHint}</p>
        <input
          type="file"
          aria-label="选择简历文件"
          disabled
          aria-disabled="true"
          className="block w-full text-xs text-slate-500 file:mr-2 file:cursor-not-allowed file:rounded-md file:border file:border-slate-300 file:bg-white file:px-2 file:py-1 file:text-xs disabled:cursor-not-allowed disabled:opacity-60"
        />
        <TargetWrap active={active}>
          <button
            type="button"
            {...targetData("ai-import-use-sample", active)}
            onClick={active ? actions.onAdvance : undefined}
            disabled={!active}
            aria-disabled={!active ? "true" : undefined}
            className={cn(BTN_OUTLINE, active && "demo-highlight")}
          >
            使用示例简历导入
          </button>
        </TargetWrap>
      </div>

      {view.importParsed && (
        <div
          className="space-y-2 rounded-md border border-emerald-200 bg-emerald-50/60 p-3"
          data-demo-import-preview
        >
          <p role="status" className="text-sm font-medium text-emerald-800">
            {DEMO_IMPORT.parsedMessage}
          </p>
          <div className="space-y-2 rounded-md border border-slate-200 bg-white p-3 text-sm">
            <p className="font-medium text-slate-900">{DEMO_IMPORT.filename}</p>
            <div>
              <p className="text-xs font-medium text-slate-500">基本信息</p>
              <p className="text-slate-800">
                {DEMO_IMPORT.parsed.basicInfo.name} · {DEMO_IMPORT.parsed.basicInfo.phone} ·{" "}
                {DEMO_IMPORT.parsed.basicInfo.email}
              </p>
            </div>
            <div>
              <p className="text-xs font-medium text-slate-500">教育</p>
              {DEMO_IMPORT.parsed.education.map((item) => (
                <p key={item.school} className="text-slate-800">
                  {item.school} · {item.major} · {item.degree} · {item.time}
                </p>
              ))}
            </div>
            <div className="space-y-1">
              <p className="text-xs font-medium text-slate-500">项目</p>
              {DEMO_IMPORT.parsed.projects.map((item) => (
                <div key={item.name}>
                  <p className="text-slate-800">
                    {item.name} · {item.organization} · {item.role} · {item.time}
                  </p>
                  <ul className="list-disc pl-5 text-xs text-slate-600">
                    {item.points.map((line) => (
                      <li key={line}>{line}</li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
            <div>
              <p className="text-xs font-medium text-slate-500">技能</p>
              <div className="flex flex-wrap gap-1">
                {DEMO_IMPORT.parsed.skills.map((skill) => (
                  <span key={skill} className={CHIP}>
                    {skill}
                  </span>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function DraftResult({ view, actions }: { view: DemoView; actions: StageActions }) {
  const active = isTarget(actions, "ai-draft-adopt");

  return (
    <div className="space-y-3" data-demo-draft-result>
      <div className="space-y-1 rounded-md border border-slate-200 bg-slate-50 p-3">
        <p className="text-xs text-slate-500">
          草稿审阅 · {DEMO_DRAFT_REVIEW.projectName} · {DEMO_DRAFT_REVIEW.pointId}
        </p>
        <p className="text-sm font-medium text-slate-900">原句</p>
        <p className="text-sm text-slate-700">{DEMO_DRAFT_REVIEW.original}</p>
      </div>

      <div className="space-y-1 rounded-md border border-sky-200 bg-sky-50/60 p-3">
        <p className="text-sm font-medium text-sky-900">AI 审阅建议</p>
        <p className="text-sm text-sky-800">{DEMO_DRAFT_REVIEW.suggestion}</p>
      </div>

      <div className="space-y-2 rounded-md border border-slate-200 bg-white p-3 text-sm">
        <p className="text-xs text-slate-500">对比示例</p>
        <div className="space-y-1">
          <p className="text-xs text-slate-500">修改前</p>
          <p className="text-slate-600 line-through decoration-slate-300">
            {DEMO_DRAFT_REVIEW.original}
          </p>
        </div>
        <div className="space-y-1">
          <p className="text-xs text-slate-500">修改后</p>
          <p className="font-medium text-slate-900">{DEMO_DRAFT_REVIEW.revised}</p>
        </div>
      </div>

      {!view.draftAdopted ? (
        <TargetWrap active={active}>
          <button
            type="button"
            {...targetData("ai-draft-adopt", active)}
            onClick={active ? actions.onAdvance : undefined}
            disabled={!active}
            aria-disabled={!active ? "true" : undefined}
            className={cn(BTN_PRIMARY, active && "demo-highlight")}
          >
            采纳建议
          </button>
        </TargetWrap>
      ) : (
        <p role="status" className="text-sm text-emerald-700">
          {DEMO_DRAFT_REVIEW.adoptMessage}
        </p>
      )}
    </div>
  );
}
