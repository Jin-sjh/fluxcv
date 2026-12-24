"use client";

import { useEffect, useState } from "react";
import { Download, FileText, Printer, RefreshCw } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { apiClient } from "@/lib/api-client";
import { parseResumeSource, type ResumeDocument } from "@/lib/resume-source";
import type { ExportFormat, ResumeStatus, ResumeSummary } from "@/types";
import { errorMessage } from "./errors";

const STATUS_LABELS: Record<ResumeStatus, string> = {
  draft: "草稿",
  submitted: "已投递",
  archived: "已淘汰",
};

const FORMATS: Record<
  ExportFormat,
  { label: string; extension: string; mime: string }
> = {
  markup: { label: "Markdown (.md)", extension: "md", mime: "text/markdown;charset=utf-8" },
  text: { label: "纯文本 (.txt)", extension: "txt", mime: "text/plain;charset=utf-8" },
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

interface ExportPanelProps {
  userId: string;
  snapshots: ResumeSummary[];
  snapshotsLoading: boolean;
  snapshotsError: string | null;
  onRetrySnapshots: () => void;
  onGoSnapshot: () => void;
  onPreparePrint: (doc: ResumeDocument, title: string) => void;
}

export function ExportPanel({
  userId,
  snapshots,
  snapshotsLoading,
  snapshotsError,
  onRetrySnapshots,
  onGoSnapshot,
  onPreparePrint,
}: ExportPanelProps) {
  const [exportingKey, setExportingKey] = useState<string | null>(null);
  const [exportError, setExportError] = useState<string | null>(null);
  const [exportMessage, setExportMessage] = useState<string | null>(null);
  const [pendingPrint, setPendingPrint] = useState<{ doc: ResumeDocument; title: string } | null>(
    null
  );

  useEffect(() => {
    if (!pendingPrint) return;
    const previousTitle = document.title;
    document.title = pendingPrint.title;
    const frame = window.requestAnimationFrame(() => {
      window.print();
    });
    const restoreTitle = () => {
      document.title = previousTitle;
    };
    window.addEventListener("afterprint", restoreTitle, { once: true });
    const fallback = window.setTimeout(restoreTitle, 5000);
    return () => {
      window.cancelAnimationFrame(frame);
      window.clearTimeout(fallback);
      window.removeEventListener("afterprint", restoreTitle);
      document.title = previousTitle;
    };
  }, [pendingPrint]);

  const handleExport = async (snapshot: ResumeSummary, format: ExportFormat) => {
    const key = `${snapshot.id}:${format}`;
    setExportingKey(key);
    setExportError(null);
    setExportMessage(null);
    try {
      const content = await apiClient.exportResumeSnapshot(userId, snapshot.id, format);
      const formatInfo = FORMATS[format];
      const filename = `${safeFilename(snapshot.title, snapshot.id)}.${formatInfo.extension}`;
      downloadText(filename, content, formatInfo.mime);
      setExportMessage(`已导出“${filename}”`);
    } catch (error) {
      setExportError(errorMessage(error));
    } finally {
      setExportingKey(null);
    }
  };

  const handlePrintPdf = async (snapshot: ResumeSummary) => {
    const key = `${snapshot.id}:pdf`;
    setExportingKey(key);
    setExportError(null);
    setExportMessage(null);
    try {
      const content = await apiClient.exportResumeSnapshot(userId, snapshot.id, "markup");
      const doc = parseResumeSource(content);
      const filename = `${safeFilename(snapshot.title, snapshot.id)}.pdf`;
      onPreparePrint(doc, safeFilename(snapshot.title, snapshot.id));
      setPendingPrint({ doc, title: filename });
    } catch (error) {
      setExportError(errorMessage(error));
    } finally {
      setExportingKey(null);
    }
  };

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <CardTitle>导出</CardTitle>
            <CardDescription>
              选择一份快照导出为 Markdown、纯文本或打印另存为 PDF，文件内容与接口返回一致。
            </CardDescription>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={onRetrySnapshots}
            disabled={snapshotsLoading}
            className="gap-2"
          >
            <RefreshCw className="w-4 h-4" />
            刷新
          </Button>
        </div>
      </CardHeader>
      <CardContent className="space-y-3">
        {snapshotsError && (
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
          >
            <span>{snapshotsError}</span>
            <Button variant="outline" size="sm" onClick={onRetrySnapshots}>
              重试
            </Button>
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
          <p role="status" className="text-sm text-emerald-700">
            {exportMessage}
          </p>
        )}

        {snapshotsLoading && snapshots.length === 0 ? (
          <p className="text-sm text-slate-600">正在加载快照…</p>
        ) : snapshots.length === 0 ? (
          <div className="space-y-3 rounded-md border border-dashed border-slate-300 p-6 text-center">
            <p className="text-sm text-slate-600">还没有可导出的快照。</p>
            <Button type="button" variant="outline" onClick={onGoSnapshot}>
              去创建快照
            </Button>
          </div>
        ) : (
          <ul className="space-y-3">
            {snapshots.map((snapshot) => (
              <li key={snapshot.id} className="rounded-lg border border-slate-200 p-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="font-medium text-slate-900">{snapshot.title}</p>
                      <Badge variant="secondary">{STATUS_LABELS[snapshot.status]}</Badge>
                    </div>
                    <p className="text-sm text-slate-600">
                      {[snapshot.jd.company, snapshot.jd.position].filter(Boolean).join(" · ") ||
                        "无 JD / 岗位"}
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {(["markup", "text"] as ExportFormat[]).map((format) => {
                      const key = `${snapshot.id}:${format}`;
                      const busy = exportingKey === key;
                      return (
                        <Button
                          key={format}
                          type="button"
                          variant={format === "markup" ? "default" : "outline"}
                          size="sm"
                          onClick={() => void handleExport(snapshot, format)}
                          disabled={exportingKey !== null}
                          className="gap-1.5"
                        >
                          {format === "markup" ? (
                            <Download className="w-3.5 h-3.5" />
                          ) : (
                            <FileText className="w-3.5 h-3.5" />
                          )}
                          {busy ? "导出中…" : `导出 ${FORMATS[format].label}`}
                        </Button>
                      );
                    })}
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => void handlePrintPdf(snapshot)}
                      disabled={exportingKey !== null}
                      className="gap-1.5"
                    >
                      <Printer className="w-3.5 h-3.5" />
                      {exportingKey === `${snapshot.id}:pdf` ? "准备打印…" : "导出 PDF (.pdf)"}
                    </Button>
                  </div>
                </div>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
