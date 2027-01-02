"use client";

import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import Link from "next/link";
import { ArrowDown, ArrowUp, BookOpen, CheckCircle2, ChevronLeft, Plus, Save } from "lucide-react";
import { ReferenceResumeDialog } from "@/components/reference-resume-dialog";
import {
  ResumeCodeEditor,
  type ResumeCodeEditorHandle,
} from "@/components/resume-code-editor";
import {
  ResumeFormEditor,
  type ResumeFormEditorHandle,
} from "@/components/resume-form-editor";
import {
  DEFAULT_RESUME_STYLE,
  ResumePreview,
  type ResumeStyleSettings,
} from "@/components/resume-preview";
import { ResumeStyleControls } from "@/components/resume-style-controls";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { apiClient } from "@/lib/api-client";
import { convertPlainTextToResumeSource } from "@/lib/plain-text-to-source";
import { REFERENCE_RESUME_SOURCE } from "@/lib/reference-resume";
import {
  QUICK_MODULES,
  defaultModuleTitle,
  parseResumeSource,
  serializeResumeDocument,
  type QuickModule,
  type ResumeDocument,
  type ResumeEntry,
  type ResumeSection,
} from "@/lib/resume-source";
import { entryFieldTemplate } from "@/components/resume-form-editor";
import { getUser } from "@/lib/session";
import {
  TEXT_EXPORT_INFO,
  captureResumePng,
  downloadBlob,
  downloadText,
  exportFilename,
} from "@/lib/resume-export";
import type {
  ResumeSnapshot,
  ResumeStatus,
  ScenarioKey,
  ScenarioTemplate,
} from "@/types";
import { errorMessage } from "./errors";
import { ExportMenu, type ExportAction } from "./export-menu";
import { WorkspaceLoadingScreen } from "./loading-screen";

type EditorMode = "form" | "source";

const STATUS_LABELS: Record<ResumeStatus, string> = {
  draft: "草稿",
  submitted: "已投递",
  archived: "已淘汰",
};

const SCENARIO_OPTIONS: ReadonlyArray<{ value: ScenarioKey; label: string }> = [
  { value: "campus_recruit", label: "校招" },
  { value: "internship", label: "实习" },
  { value: "social_recruit", label: "社招" },
];

// 与后端 backend/app/models/resume_structure.py 的 EXPERIENCE_MODULES 保持一致
const EXPERIENCE_MODULE_KEYS = new Set([
  "internship_experience",
  "work_experience",
  "project_experience",
  "campus_experience",
  "research_experience",
  "other_experience",
]);

const EMPTY_DOCUMENT: ResumeDocument = {
  basicFields: [],
  headline: "",
  summary: [],
  sections: [],
};

function isBlankDraft(snapshot: ResumeSnapshot): boolean {
  return (
    snapshot.status === "draft" &&
    !snapshot.modules.some((module) => EXPERIENCE_MODULE_KEYS.has(module.key))
  );
}

function orderQuickModules(template: ScenarioTemplate | null): ReadonlyArray<QuickModule> {
  if (!template) return QUICK_MODULES;
  const rank = new Map<string, number>(
    template.modules.map((module, index) => [module.key, index])
  );
  return QUICK_MODULES.map((module, index) => ({
    module,
    index,
    rank: rank.get(module.key) ?? Number.MAX_SAFE_INTEGER,
  }))
    .sort((a, b) => a.rank - b.rank || a.index - b.index)
    .map((item) => item.module);
}

/** 按新场景模板的 modules 顺序重排已有 section，不改字段、不删模块、不丢内容。
 * 未在模板中出现的模块（如自定义模块）保留原相对顺序并排在后面；
 * 模板中但文档里不存在的模块不新增，避免凭空产生内容。 */
function reorderSectionsByTemplate(
  sections: ResumeSection[],
  template: ScenarioTemplate | null
): ResumeSection[] {
  if (!template || sections.length === 0) return sections;
  const templateKeys = template.modules.map((module) => module.key);
  const sectionByKey = new Map(sections.map((section) => [section.key, section]));
  const ordered: ResumeSection[] = [];
  const seen = new Set<string>();
  for (const key of templateKeys) {
    const section = sectionByKey.get(key);
    if (section && !seen.has(key)) {
      ordered.push(section);
      seen.add(key);
    }
  }
  for (const section of sections) {
    if (!seen.has(section.key)) {
      ordered.push(section);
      seen.add(section.key);
    }
  }
  return ordered;
}

function formatTimeOfDay(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  const hours = String(date.getHours()).padStart(2, "0");
  const minutes = String(date.getMinutes()).padStart(2, "0");
  const seconds = String(date.getSeconds()).padStart(2, "0");
  return `${hours}:${minutes}:${seconds}`;
}

/** 左侧/顶部大纲导航：列出所有模块，支持点击定位、折叠/展开。 */
function SectionOutline({
  sections,
  collapsedSections,
  onToggleCollapse,
  onSectionClick,
}: {
  sections: ResumeSection[];
  collapsedSections: Set<number>;
  onToggleCollapse: (index: number) => void;
  onSectionClick: (index: number) => void;
}) {
  return (
    <section className="rounded-xl border border-slate-200/70 bg-white p-3 shadow-level-1">
      <h3 className="text-[13px] font-semibold text-slate-900 mb-2">大纲</h3>
      <div className="space-y-1">
        {sections.map((section, index) => {
          const isCollapsed = collapsedSections.has(index);
          const title = section.title || defaultModuleTitle(section.key);
          return (
            <div
              key={index}
              onClick={() => onSectionClick(index)}
              className="cursor-pointer"
            >
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={(event) => {
                    event.stopPropagation();
                    onToggleCollapse(index);
                  }}
                  aria-label={isCollapsed ? "展开" : "折叠"}
                  className="shrink-0 h-5 w-5 rounded text-xs text-slate-400 hover:text-link flex items-center justify-center"
                >
                  {isCollapsed ? (
                    <ArrowDown className="h-2.5 w-2.5" />
                  ) : (
                    <ArrowUp className="h-2.5 w-2.5" />
                  )}
                </button>
                <span
                  className="truncate text-xs font-medium text-slate-700"
                  title={title}
                >
                  {title}
                </span>
                <span className="ml-auto shrink-0 text-[10px] text-slate-400">
                  {section.entries.length} 条
                </span>
              </div>
              {!isCollapsed && section.entries.length > 0 && (
                <div className="ml-6 mt-1 space-y-0.5">
                  {section.entries.map((entry, entryIndex) => {
                    const summary = entrySummaryInOutline(entry, section.key);
                    return (
                      <div
                        key={entryIndex}
                        onClick={(event) => {
                          event.stopPropagation();
                          onSectionClick(index);
                        }}
                        className="cursor-pointer truncate text-[10px] text-slate-500 hover:text-slate-700"
                        title={summary}
                      >
                        – {summary}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
}

function entrySummaryInOutline(
  entry: ResumeEntry,
  sectionKey: string
): string {
  const template = entryFieldTemplate(sectionKey);
  if (!template) return `条目`;
  const parts = template
    .map((spec) => {
      const field = entry.fields.find((f) => f.key === spec.key);
      return field?.value.trim();
    })
    .filter(Boolean);
  return parts.join(" · ") || `条目`;
}

interface ResumeEditorProps {
  /** null 表示页面还在决定打开哪一份简历 */
  resumeId: string | null;
  onDirtyChange?: (dirty: boolean) => void;
  /** 快照被修改后通知页面刷新抽屉里的列表 */
  onSnapshotChanged?: () => void;
  headerActions?: ReactNode;
}

export function ResumeEditor({
  resumeId,
  onDirtyChange,
  onSnapshotChanged,
  headerActions,
}: ResumeEditorProps) {
  const [userId, setUserId] = useState<string | null>(null);
  const [snapshot, setSnapshot] = useState<ResumeSnapshot | null>(null);
  const [doc, setDoc] = useState<ResumeDocument>(EMPTY_DOCUMENT);
  const [sourceText, setSourceText] = useState("");
  const [savedContent, setSavedContent] = useState("");
  const [mode, setMode] = useState<EditorMode>("form");
  const [styleSettings, setStyleSettings] = useState<ResumeStyleSettings>(DEFAULT_RESUME_STYLE);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [reloadToken, setReloadToken] = useState(0);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);
  const [undoDoc, setUndoDoc] = useState<ResumeDocument | null>(null);
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);
  const [exportMessage, setExportMessage] = useState<string | null>(null);
  const [exportRender, setExportRender] = useState<{
    mode: "print" | "png";
    doc: ResumeDocument;
    title: string;
  } | null>(null);
  const pngRootRef = useRef<HTMLDivElement>(null);
  const [templates, setTemplates] = useState<ScenarioTemplate[]>([]);
  const [scenarioSaving, setScenarioSaving] = useState(false);
  const [scenarioError, setScenarioError] = useState<string | null>(null);
  const [referenceOpen, setReferenceOpen] = useState(false);
  const formEditorRef = useRef<ResumeFormEditorHandle>(null);
  const codeEditorRef = useRef<ResumeCodeEditorHandle>(null);
  const [collapsedSections, setCollapsedSections] = useState<Set<number>>(new Set());

  const toggleCollapse = (index: number) => {
    setCollapsedSections((prev) => {
      const next = new Set(prev);
      if (next.has(index)) next.delete(index);
      else next.add(index);
      return next;
    });
  };

  useEffect(() => {
    let active = true;
    apiClient
      .listScenarios()
      .then((list) => {
        if (active) setTemplates(list);
      })
      .catch(() => {
        // 取不到场景模板时保持快捷插入的默认顺序
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const uid = getUser()?.userId ?? null;
    setUserId(uid);
    setLoadError(null);
    setSaveError(null);
    setSaveMessage(null);
    setUndoDoc(null);
    setExportError(null);
    setExportMessage(null);
    setScenarioError(null);
    setReferenceOpen(false);
    if (!resumeId) {
      setLoading(true);
      return;
    }
    if (!uid) {
      setLoading(false);
      setLoadError("登录会话缺失，请重新登录。");
      return;
    }
    let active = true;
    const load = async () => {
      setLoading(true);
      setLoadError(null);
      try {
        const [snap, source] = await Promise.all([
          apiClient.getResumeSnapshot(uid, resumeId),
          apiClient.getResumeSource(uid, resumeId),
        ]);
        if (!active) return;
        // 后端 `source` 接口按契约逐字返回原 markup；纯文本简历只在编辑页内存中转换为源码格式，
        // 保存时由 handleSave 写回转换后的源码，不自动保存。
        const editorSource = convertPlainTextToResumeSource(source.content);
        setSnapshot(snap);
        setSourceText(editorSource);
        setSavedContent(source.content);
        setDoc(parseResumeSource(editorSource));
      } catch (error) {
        if (active) setLoadError(errorMessage(error));
      } finally {
        if (active) setLoading(false);
      }
    };
    void load();
    return () => {
      active = false;
    };
  }, [resumeId, reloadToken]);

  const readOnly = snapshot !== null && snapshot.status !== "draft";
  const dirty = sourceText !== savedContent;

  useEffect(() => {
    onDirtyChange?.(dirty);
  }, [dirty, onDirtyChange]);

  const quickModules = useMemo(() => {
    const template = templates.find((item) => item.key === snapshot?.scenario) ?? null;
    return orderQuickModules(template);
  }, [templates, snapshot?.scenario]);

  // 场景选项跟随后端模板，后端加场景时这里不用改；取不到模板时退回内置三项。
  const scenarioOptions = useMemo<ReadonlyArray<{ value: ScenarioKey; label: string }>>(
    () =>
      templates.length > 0
        ? templates.map((template) => ({ value: template.key, label: template.name }))
        : SCENARIO_OPTIONS,
    [templates]
  );

  const handleSourceChange = (next: string) => {
    if (readOnly) return;
    setSourceText(next);
    setDoc(parseResumeSource(next));
    setSaveMessage(null);
    setSaveError(null);
  };

  const handleDocChange = (nextDoc: ResumeDocument) => {
    if (readOnly) return;
    setDoc(nextDoc);
    setSourceText(serializeResumeDocument(nextDoc));
    setSaveMessage(null);
    setSaveError(null);
  };

  const handleDeleteDoc = (nextDoc: ResumeDocument) => {
    if (readOnly) return;
    setUndoDoc(doc);
    handleDocChange(nextDoc);
  };

  const handleUndoDelete = () => {
    if (!undoDoc) return;
    handleDocChange(undoDoc);
    setUndoDoc(null);
  };

  useEffect(() => {
    if (!undoDoc) return;
    const timer = window.setTimeout(() => setUndoDoc(null), 10000);
    return () => window.clearTimeout(timer);
  }, [undoDoc]);

  const handleLoadReference = () => {
    if (readOnly) return;
    if (
      sourceText.trim() !== "" &&
      !window.confirm("载入参考案例会覆盖当前草稿的源码，且不会自动保存。确定继续吗？")
    ) {
      return;
    }
    handleSourceChange(REFERENCE_RESUME_SOURCE);
    setReferenceOpen(false);
  };

  const handleQuickInsert = (module: QuickModule) => {
    if (readOnly) return;
    if (mode === "form") {
      formEditorRef.current?.appendQuickModule(module);
    } else {
      codeEditorRef.current?.insertQuickModule(module);
    }
  };

  const handleScenarioChange = async (value: string) => {
    if (!userId || !resumeId || !snapshot || scenarioSaving) return;
    const next = value as ScenarioKey;
    if (next === snapshot.scenario) return;
    setScenarioSaving(true);
    setScenarioError(null);
    try {
      const updated = await apiClient.updateResumeSnapshot(userId, resumeId, { scenario: next });
      setSnapshot(updated);
      // 切换模板自动适配：按新场景模板的 modules 顺序重排已有模块，不改字段、不删模块、不丢内容
      const template = templates.find((item) => item.key === next) ?? null;
      const ordered = reorderSectionsByTemplate(doc.sections, template);
      const prevKeys = doc.sections.map((s) => s.key);
      const nextKeys = ordered.map((s) => s.key);
      if (prevKeys.join("\u0000") !== nextKeys.join("\u0000")) {
        setDoc((prev) => ({ ...prev, sections: ordered }));
        setCollapsedSections(new Set()); // 折叠状态按索引记录，顺序变更后重置
      }
      onSnapshotChanged?.();
    } catch (error) {
      setScenarioError(errorMessage(error));
    } finally {
      setScenarioSaving(false);
    }
  };

  const handleSave = async () => {
    if (!userId || !resumeId || readOnly || saving) return;
    setSaving(true);
    setSaveError(null);
    setSaveMessage(null);
    try {
      const result = await apiClient.saveResumeSource(userId, resumeId, sourceText);
      setSavedContent(result.content);
      setSourceText(result.content);
      setDoc(parseResumeSource(result.content));
      setSaveMessage(`已保存 ${formatTimeOfDay(new Date().toISOString())}`);
    } catch (error) {
      setSaveError(errorMessage(error));
    } finally {
      setSaving(false);
    }
  };

  const handleExport = async (action: ExportAction) => {
    if (!userId || !resumeId || !snapshot || exporting) return;
    setExporting(true);
    setExportError(null);
    setExportMessage(null);
    try {
      if (action === "markdown" || action === "text") {
        const format = action === "markdown" ? "markup" : "text";
        const content = await apiClient.exportResumeSnapshot(userId, resumeId, format);
        const info = TEXT_EXPORT_INFO[format];
        const filename = exportFilename(snapshot.title, resumeId, info.extension);
        downloadText(filename, content, info.mime);
        setExportMessage(`已导出“${filename}”`);
        setExporting(false);
        return;
      }
      const content = await apiClient.exportResumeSnapshot(userId, resumeId, "markup");
      const doc = parseResumeSource(content);
      if (action === "pdf") {
        setExportRender({
          mode: "print",
          doc,
          title: exportFilename(snapshot.title, resumeId, "pdf"),
        });
      } else {
        setExportRender({
          mode: "png",
          doc,
          title: exportFilename(snapshot.title, resumeId, "png"),
        });
      }
    } catch (error) {
      setExportError(errorMessage(error));
      setExporting(false);
    }
  };

  // PDF：离屏打印根渲染完成后临时改标题并触发浏览器打印，afterprint / 5 秒兜底恢复。
  useEffect(() => {
    if (exportRender?.mode !== "print") return;
    const task = exportRender;
    const previousTitle = document.title;
    document.title = task.title;
    let cancelled = false;
    const frame = window.requestAnimationFrame(() => {
      if (cancelled) return;
      try {
        window.print();
      } catch (error) {
        setExportError(errorMessage(error));
      } finally {
        setExportRender(null);
        setExporting(false);
      }
    });
    const restoreTitle = () => {
      document.title = previousTitle;
    };
    window.addEventListener("afterprint", restoreTitle, { once: true });
    const fallback = window.setTimeout(restoreTitle, 5000);
    return () => {
      cancelled = true;
      window.cancelAnimationFrame(frame);
      window.clearTimeout(fallback);
      window.removeEventListener("afterprint", restoreTitle);
      document.title = previousTitle;
    };
  }, [exportRender]);

  // PNG：等离屏节点渲染后捕获为完整长图并下载；失败归一为可读错误，不影响其它格式。
  useEffect(() => {
    if (exportRender?.mode !== "png") return;
    const task = exportRender;
    let active = true;
    const run = async () => {
      try {
        const node = pngRootRef.current;
        if (!node) throw new Error("PNG 导出失败：渲染节点未就绪");
        const blob = await captureResumePng(node);
        if (!active) return;
        downloadBlob(task.title, blob);
        setExportMessage(`已导出“${task.title}”`);
      } catch (error) {
        if (active) setExportError(errorMessage(error));
      } finally {
        if (active) {
          setExportRender(null);
          setExporting(false);
        }
      }
    };
    void run();
    return () => {
      active = false;
    };
  }, [exportRender]);

  if (loading && snapshot === null) {
    return <WorkspaceLoadingScreen label="正在加载简历…" />;
  }

  if (!snapshot) {
    return (
      <main className="min-h-screen bg-canvas">
        <div className="mx-auto max-w-5xl space-y-4 px-4 py-8">
          <div
            role="alert"
            className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
          >
            {loadError || "加载简历失败"}
          </div>
          <div className="flex flex-wrap gap-2">
            {userId && resumeId && (
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => setReloadToken((value) => value + 1)}
              >
                重试
              </Button>
            )}
            <Link
              href="/resumes"
              className="flex items-center gap-0.5 text-sm text-slate-500 hover:text-slate-900"
            >
              <ChevronLeft className="h-4 w-4" aria-hidden />
              我的简历
            </Link>
          </div>
        </div>
      </main>
    );
  }

  const savedTime = formatTimeOfDay(snapshot.updated_at);
  const statusText = saving
    ? "保存中…"
    : dirty && !readOnly
      ? "有未保存的修改"
      : saveMessage ?? (savedTime ? `已保存 ${savedTime}` : "");
  const statusTone =
    saving || (dirty && !readOnly) ? "text-amber-600" : "text-emerald-600";

  return (
    <main className="flex min-h-screen flex-col bg-canvas xl:h-screen xl:overflow-hidden">
      <header className="flex min-h-14 shrink-0 flex-col gap-2 border-b border-hairline bg-elevated px-4 py-2 sm:flex-row sm:flex-wrap sm:items-center sm:justify-between sm:gap-3 xl:h-14 xl:flex-nowrap xl:py-0">
        <div className="flex w-full min-w-0 items-center gap-3 sm:w-auto sm:flex-1">
          <Link
            href="/resumes"
            onClick={(event) => {
              if (
                dirty &&
                !readOnly &&
                !window.confirm("当前简历有未保存的修改，离开后会丢失。确定前往简历管理吗？")
              ) {
                event.preventDefault();
              }
            }}
            className="flex shrink-0 items-center gap-0.5 text-sm text-slate-500 transition hover:text-slate-900"
          >
            <ChevronLeft className="h-4 w-4" aria-hidden />
            我的简历
          </Link>
          <span className="h-4 w-px shrink-0 bg-slate-200" aria-hidden />
          <h1 className="truncate text-base font-semibold text-slate-900">{snapshot.title}</h1>
          <Badge variant="secondary" className="shrink-0">
            {STATUS_LABELS[snapshot.status]}
          </Badge>
          {statusText && (
            <span
              role="status"
              className={`flex shrink-0 items-center gap-1 text-xs ${statusTone}`}
            >
              {statusTone === "text-emerald-600" && (
                <CheckCircle2 className="h-3.5 w-3.5" aria-hidden />
              )}
              {statusText}
            </span>
          )}
        </div>
        <div className="flex w-full flex-wrap items-center gap-2 sm:w-auto">
          {headerActions}
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void handleSave()}
            disabled={readOnly || saving || !dirty}
            className="h-8 gap-1.5"
          >
            <Save className="h-4 w-4" aria-hidden />
            {saving ? "保存中…" : "保存"}
          </Button>
          <ExportMenu onSelect={(action) => void handleExport(action)} busy={exporting} />
        </div>
      </header>

      {(readOnly || undoDoc || saveError || exportError || exportMessage) && (
        <div className="shrink-0 space-y-2 px-4 pt-3">
          {undoDoc && !readOnly && (
            <div
              role="status"
              className="flex items-center justify-between gap-3 rounded-md border border-slate-200 bg-elevated px-3 py-2 text-sm text-slate-700"
            >
              <span>已删除，可撤销</span>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={handleUndoDelete}
                className="h-7 px-2.5 text-xs"
              >
                撤销
              </Button>
            </div>
          )}
          {readOnly && (
            <div
              role="status"
              className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800"
            >
              当前快照状态为“{STATUS_LABELS[snapshot.status]}”，内容只读，可查看预览与源码，不能修改或保存。
            </div>
          )}
          {saveError && (
            <div
              role="alert"
              className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
            >
              {saveError}
            </div>
          )}
          {exportError && (
            <div
              role="alert"
              className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
            >
              {exportError}
            </div>
          )}
          {exportMessage && (
            <p role="status" className="text-xs text-emerald-700">
              {exportMessage}
            </p>
          )}
        </div>
      )}

      <div className="grid min-h-0 flex-1 gap-4 p-4 xl:grid-cols-[minmax(0,1fr)_minmax(0,900px)] xl:overflow-hidden">
        <aside className="min-w-0 space-y-3 xl:min-h-0 xl:overflow-y-auto xl:pr-1">
          <section className="rounded-xl border border-slate-200/70 bg-white p-3 shadow-level-1">
            <div className="flex items-center gap-2">
              <Tabs
                value={mode}
                onValueChange={(value) => setMode(value as EditorMode)}
                className="min-w-0 flex-1"
              >
                <TabsList className="grid h-9 w-full grid-cols-2 rounded-pill bg-hairline-soft p-1">
                  <TabsTrigger
                    value="form"
                    className="rounded-full text-sm text-mute data-[state=active]:bg-elevated data-[state=active]:text-ink data-[state=active]:shadow-level-1"
                  >
                    编辑模式
                  </TabsTrigger>
                  <TabsTrigger
                    value="source"
                    className="rounded-full text-sm text-mute data-[state=active]:bg-elevated data-[state=active]:text-ink data-[state=active]:shadow-level-1"
                  >
                    源码模式
                  </TabsTrigger>
                </TabsList>
              </Tabs>
              <Button
                type="button"
                variant="outline"
                size="sm"
                aria-haspopup="dialog"
                aria-expanded={referenceOpen}
                onClick={() => setReferenceOpen(true)}
                className="h-9 shrink-0 gap-1.5 border-slate-200 px-2.5 text-xs font-normal text-slate-600 hover:border-link/40 hover:bg-link-soft/60 hover:text-link"
              >
                <BookOpen className="h-3.5 w-3.5" aria-hidden />
                参考案例
              </Button>
            </div>

            {isBlankDraft(snapshot) && (
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <label htmlFor="resume-scenario" className="text-xs text-slate-500">
                  简历场景
                </label>
                <Select
                  value={snapshot.scenario}
                  onValueChange={(value) => void handleScenarioChange(value)}
                  disabled={scenarioSaving}
                >
                  <SelectTrigger id="resume-scenario" className="h-8 w-28 text-xs">
                    <SelectValue placeholder="选择场景" />
                  </SelectTrigger>
                  <SelectContent>
                    {scenarioOptions.map((option) => (
                      <SelectItem key={option.value} value={option.value}>
                        {option.label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                <span className="text-xs text-slate-400">决定快捷插入的顺序</span>
              </div>
            )}
            {scenarioError && (
              <p role="alert" className="mt-2 text-xs text-red-600">
                {scenarioError}
              </p>
            )}

            <div className="mt-3 flex flex-wrap gap-2">
              {quickModules.map((module) => (
                <Button
                  key={module.key}
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={readOnly}
                  onMouseDown={(event) => event.preventDefault()}
                  onClick={() => handleQuickInsert(module)}
                  className="h-8 gap-1 rounded-md border-slate-200 bg-white px-3 text-xs font-normal text-slate-700 hover:border-link/40 hover:bg-link-soft/60 hover:text-link"
                >
                  <Plus className="h-3.5 w-3.5" aria-hidden />
                  {module.title}
                </Button>
              ))}
            </div>
          </section>

          <SectionOutline
            sections={doc.sections}
            collapsedSections={collapsedSections}
            onToggleCollapse={toggleCollapse}
            onSectionClick={(index) => {
              const cards = document.querySelectorAll<HTMLElement>(
                "[data-resume-section]"
              );
              cards[index]?.scrollIntoView({ block: "nearest" });
            }}
          />

          {mode === "form" ? (
            <ResumeFormEditor
              ref={formEditorRef}
              doc={doc}
              onChange={handleDocChange}
              onDeleteDocument={handleDeleteDoc}
              readOnly={readOnly}
              collapsedSections={collapsedSections}
              onToggleCollapse={toggleCollapse}
            />
          ) : (
            <section className="rounded-xl border border-slate-200/70 bg-white p-4 shadow-level-1">
              <ResumeCodeEditor
                ref={codeEditorRef}
                value={sourceText}
                onChange={handleSourceChange}
                readOnly={readOnly}
              />
            </section>
          )}
        </aside>

        <section className="min-w-0 space-y-3 xl:sticky xl:top-4 xl:h-[calc(100vh-4rem)] xl:overflow-y-auto xl:pl-1">
          <ResumeStyleControls value={styleSettings} onChange={setStyleSettings} />
          <div className="min-w-0 overflow-x-auto rounded-xl bg-hairline-soft p-4">
            <ResumePreview document={doc} styleSettings={styleSettings} />
          </div>
        </section>
      </div>

      <ReferenceResumeDialog
        open={referenceOpen}
        onOpenChange={setReferenceOpen}
        readOnly={readOnly}
        onApply={handleLoadReference}
      />

      {exportRender?.mode === "png" && (
        <div ref={pngRootRef} className="fluxcv-png-root" aria-hidden>
          <ResumePreview document={exportRender.doc} styleSettings={DEFAULT_RESUME_STYLE} />
        </div>
      )}
      {exportRender?.mode === "print" &&
        typeof document !== "undefined" &&
        createPortal(
          <div className="fluxcv-print-root" aria-hidden>
            <h1 className="fluxcv-print-title">{exportRender.title}</h1>
            <ResumePreview document={exportRender.doc} styleSettings={DEFAULT_RESUME_STYLE} />
          </div>,
          document.body
        )}
    </main>
  );
}
