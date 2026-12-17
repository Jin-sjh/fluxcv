"use client";

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { ArrowLeft, Download, Save } from "lucide-react";
import { ResumeCodeEditor } from "@/components/resume-code-editor";
import { ResumeFormEditor } from "@/components/resume-form-editor";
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
  parseResumeSource,
  serializeResumeDocument,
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
            <Link href="/workspace?tab=snapshot">
              <Button type="button" variant="outline" size="sm" className="gap-1.5">
                <ArrowLeft className="w-4 h-4" />
                返回工作区
              </Button>
            </Link>
          </div>
        </div>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-slate-50">
      <div className="mx-auto max-w-[1680px] space-y-3 px-4 py-4">
        <header className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex min-w-0 flex-wrap items-center gap-2">
            <Link href="/workspace?tab=snapshot">
              <Button type="button" variant="outline" size="sm" className="gap-1.5">
                <ArrowLeft className="w-4 h-4" />
                返回工作区
              </Button>
            </Link>
            <div className="flex min-w-0 flex-wrap items-center gap-2">
              <h1 className="truncate text-lg font-bold text-slate-900">{snapshot.title}</h1>
              <Badge variant="secondary">{STATUS_LABELS[snapshot.status]}</Badge>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => void handleExport()}
              disabled={exporting}
              className="gap-1.5"
            >
              <Download className="w-4 h-4" />
              {exporting ? "导出中…" : "导出 .md"}
            </Button>
            <Button
              type="button"
              size="sm"
              onClick={() => void handleSave()}
              disabled={readOnly || saving || !dirty}
              className="gap-1.5"
            >
              <Save className="w-4 h-4" />
              {saving ? "保存中…" : "保存"}
            </Button>
          </div>
        </header>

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
        {!readOnly && (
          <div className="flex flex-wrap items-center gap-3 text-xs">
            {saveMessage && (
              <p role="status" className="text-emerald-700">
                {saveMessage}
              </p>
            )}
            {!saveMessage && dirty && (
              <p role="status" className="text-amber-600">
                有未保存的修改
              </p>
            )}
            {exportMessage && (
              <p role="status" className="text-emerald-700">
                {exportMessage}
              </p>
            )}
          </div>
        )}
        {readOnly && exportMessage && (
          <p role="status" className="text-xs text-emerald-700">
            {exportMessage}
          </p>
        )}

        <div className="grid gap-4 xl:grid-cols-[minmax(0,440px)_minmax(0,1fr)]">
          <section className="min-w-0 space-y-3 rounded-lg border border-slate-200 bg-white p-3">
            <Tabs value={mode} onValueChange={(value) => setMode(value as EditorMode)}>
              <TabsList className="grid h-9 w-full grid-cols-2">
                <TabsTrigger value="form">编辑模式</TabsTrigger>
                <TabsTrigger value="source">源码模式</TabsTrigger>
              </TabsList>
            </Tabs>
            {mode === "form" ? (
              <ResumeFormEditor doc={doc} onChange={handleDocChange} readOnly={readOnly} />
            ) : (
              <ResumeCodeEditor value={sourceText} onChange={handleSourceChange} readOnly={readOnly} />
            )}
          </section>

          <section className="min-w-0 space-y-3 xl:sticky xl:top-4 xl:self-start">
            <ResumeStyleControls value={styleSettings} onChange={setStyleSettings} />
            <div className="max-h-[calc(100vh-170px)] min-h-[320px] overflow-auto rounded-lg border border-slate-200 bg-slate-100 p-3">
              <ResumePreview document={doc} styleSettings={styleSettings} />
            </div>
          </section>
        </div>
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
