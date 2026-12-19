"use client";

import { Suspense, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { CheckCircle2, ChevronLeft, Download, Plus, Save } from "lucide-react";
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
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { apiClient } from "@/lib/api-client";
import {
  QUICK_MODULES,
  parseResumeSource,
  serializeResumeDocument,
  type QuickModule,
  type ResumeDocument,
} from "@/lib/resume-source";
import { getCurrentUserId } from "@/lib/storage";
import type { ResumeSnapshot, ResumeStatus } from "@/types";
import { errorMessage } from "../errors";

type EditorMode = "form" | "source";

const STATUS_LABELS: Record<ResumeStatus, string> = {
  draft: "草稿",
  submitted: "已投递",
  archived: "已淘汰",
};

const EMPTY_DOCUMENT: ResumeDocument = {
  basicFields: [],
  headline: "",
  summary: [],
  sections: [],
};

function safeFilename(title: string, resumeId: string): string {
  const cleaned = title.replace(/[\\/:*?"<>|]/g, "_").trim();
  return cleaned || `resume-${resumeId}`;
}

function formatTimeOfDay(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  const hours = String(date.getHours()).padStart(2, "0");
  const minutes = String(date.getMinutes()).padStart(2, "0");
  const seconds = String(date.getSeconds()).padStart(2, "0");
  return `${hours}:${minutes}:${seconds}`;
}

function downloadText(filename: string, content: string, mime: string): void {
  const blob = new Blob([content], { type: mime });
  const url = window.URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  window.URL.revokeObjectURL(url);
  document.body.removeChild(anchor);
}

function ResumeEditorContent() {
  const searchParams = useSearchParams();
  const resumeIdParam = searchParams.get("resume_id");

  const [userId, setUserId] = useState<string | null>(null);
  const [resumeId, setResumeId] = useState<string | null>(null);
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
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);
  const [exportMessage, setExportMessage] = useState<string | null>(null);
  const formEditorRef = useRef<ResumeFormEditorHandle>(null);
  const codeEditorRef = useRef<ResumeCodeEditorHandle>(null);

  useEffect(() => {
    const rid = resumeIdParam?.trim() ?? "";
    const uid = getCurrentUserId();
    setResumeId(rid || null);
    setUserId(uid);
    setLoadError(null);
    setSaveError(null);
    setSaveMessage(null);
    setExportError(null);
    setExportMessage(null);
    if (!rid) {
      setLoading(false);
      setLoadError("缺少简历编号（resume_id）。");
      return;
    }
    if (!uid) {
      setLoading(false);
      setLoadError("未找到本地当前用户，请先在工作区打开或创建一份简历快照。");
      return;
    }
    let active = true;
    const load = async () => {
      setLoading(true);
      setLoadError(null);
      try {
        const [snap, source] = await Promise.all([
          apiClient.getResumeSnapshot(uid, rid),
          apiClient.getResumeSource(uid, rid),
        ]);
        if (!active) return;
        setSnapshot(snap);
        setSourceText(source.content);
        setSavedContent(source.content);
        setDoc(parseResumeSource(source.content));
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
  }, [resumeIdParam, reloadToken]);

  const readOnly = snapshot !== null && snapshot.status !== "draft";
  const dirty = sourceText !== savedContent;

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

  const handleQuickInsert = (module: QuickModule) => {
    if (readOnly) return;
    if (mode === "form") {
      formEditorRef.current?.appendQuickModule(module);
    } else {
      codeEditorRef.current?.insertQuickModule(module);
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
      const now = new Date();
      const hours = String(now.getHours()).padStart(2, "0");
      const minutes = String(now.getMinutes()).padStart(2, "0");
      const seconds = String(now.getSeconds()).padStart(2, "0");
      setSaveMessage(`已保存 ${hours}:${minutes}:${seconds}`);
    } catch (error) {
      setSaveError(errorMessage(error));
    } finally {
      setSaving(false);
    }
  };

  const handleExport = async () => {
    if (!userId || !resumeId || !snapshot || exporting) return;
    setExporting(true);
    setExportError(null);
    setExportMessage(null);
    try {
      const content = await apiClient.exportResumeSnapshot(userId, resumeId, "markup");
      const filename = `${safeFilename(snapshot.title, resumeId)}.md`;
      downloadText(filename, content, "text/markdown;charset=utf-8");
      setExportMessage(`已导出“${filename}”`);
    } catch (error) {
      setExportError(errorMessage(error));
    } finally {
      setExporting(false);
    }
  };

  if (loading && snapshot === null) {
    return (
      <main className="min-h-screen bg-slate-50">
        <div className="mx-auto max-w-5xl px-4 py-8 text-sm text-slate-600">
          正在加载简历…
        </div>
      </main>
    );
  }

  if (!snapshot) {
    return (
      <main className="min-h-screen bg-slate-50">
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
              href="/workspace?tab=snapshot"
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
    <main className="flex min-h-screen flex-col bg-[#f3f5f9] xl:h-screen xl:overflow-hidden">
      <header className="flex h-14 shrink-0 items-center justify-between gap-3 border-b border-slate-200 bg-white px-4">
        <div className="flex min-w-0 items-center gap-3">
          <Link
            href="/workspace?tab=snapshot"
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
        <div className="flex shrink-0 items-center gap-2">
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
          <Button
            type="button"
            size="sm"
            onClick={() => void handleExport()}
            disabled={exporting}
            className="h-8 gap-1.5 bg-[#3b66f5] text-white hover:bg-[#2c55e0]"
          >
            <Download className="h-4 w-4" aria-hidden />
            {exporting ? "导出中…" : "导出 .md"}
          </Button>
        </div>
      </header>

      {(readOnly || saveError || exportError || exportMessage) && (
        <div className="shrink-0 space-y-2 px-4 pt-3">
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

      <div className="grid min-h-0 flex-1 grid-cols-1 gap-4 p-4 xl:grid-cols-[minmax(0,480px)_minmax(0,1fr)] xl:overflow-hidden">
        <aside className="min-w-0 space-y-3 xl:min-h-0 xl:overflow-y-auto xl:pr-1">
          <section className="rounded-xl border border-slate-200/70 bg-white p-3 shadow-[0_1px_2px_rgba(15,23,42,0.04)]">
            <Tabs value={mode} onValueChange={(value) => setMode(value as EditorMode)}>
              <TabsList className="grid h-9 w-full grid-cols-2 rounded-lg bg-[#f5f6f8] p-1">
                <TabsTrigger
                  value="form"
                  className="rounded-md text-sm text-slate-600 data-[state=active]:bg-white data-[state=active]:text-[#2563EB] data-[state=active]:shadow-sm"
                >
                  编辑模式
                </TabsTrigger>
                <TabsTrigger
                  value="source"
                  className="rounded-md text-sm text-slate-600 data-[state=active]:bg-white data-[state=active]:text-[#2563EB] data-[state=active]:shadow-sm"
                >
                  源码模式
                </TabsTrigger>
              </TabsList>
            </Tabs>
            <div className="mt-3 flex flex-wrap gap-2">
              {QUICK_MODULES.map((module) => (
                <Button
                  key={module.key}
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={readOnly}
                  onMouseDown={(event) => event.preventDefault()}
                  onClick={() => handleQuickInsert(module)}
                  className="h-8 gap-1 rounded-md border-slate-200 bg-white px-3 text-xs font-normal text-slate-700 hover:border-[#2563EB]/40 hover:bg-[#eef4ff] hover:text-[#2563EB]"
                >
                  <Plus className="h-3.5 w-3.5" aria-hidden />
                  {module.title}
                </Button>
              ))}
            </div>
          </section>

          {mode === "form" ? (
            <ResumeFormEditor
              ref={formEditorRef}
              doc={doc}
              onChange={handleDocChange}
              readOnly={readOnly}
            />
          ) : (
            <section className="rounded-xl border border-slate-200/70 bg-white p-4 shadow-[0_1px_2px_rgba(15,23,42,0.04)]">
              <ResumeCodeEditor
                ref={codeEditorRef}
                value={sourceText}
                onChange={handleSourceChange}
                readOnly={readOnly}
              />
            </section>
          )}
        </aside>

        <section className="min-w-0 space-y-3 xl:min-h-0 xl:overflow-y-auto xl:pl-1">
          <ResumeStyleControls value={styleSettings} onChange={setStyleSettings} />
          <div className="min-w-0 overflow-x-auto rounded-xl bg-[#e9ecf2] p-4">
            <ResumePreview document={doc} styleSettings={styleSettings} />
          </div>
        </section>
      </div>
    </main>
  );
}

function ResumeEditorLoading() {
  return (
    <main className="min-h-screen bg-slate-50">
      <div className="mx-auto max-w-5xl px-4 py-8 text-sm text-slate-600">
        正在加载编辑页…
      </div>
    </main>
  );
}

export default function ResumeEditorPage() {
  return (
    <Suspense fallback={<ResumeEditorLoading />}>
      <ResumeEditorContent />
    </Suspense>
  );
}
