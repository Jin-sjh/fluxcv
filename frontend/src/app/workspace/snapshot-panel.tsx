"use client";

import { useState } from "react";
import Link from "next/link";
import { Eye, FileText, Pencil, RefreshCw, Trash2 } from "lucide-react";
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
import { apiClient } from "@/lib/api-client";
import type {
  ExperiencePoint,
  ResumeSnapshot,
  ResumeStatus,
  ResumeSummary,
  ScenarioKey,
  SelectionItem,
} from "@/types";
import { errorMessage } from "./errors";

const SCENARIO_OPTIONS: ReadonlyArray<{ value: ScenarioKey; label: string }> = [
  { value: "campus_recruit", label: "校招" },
  { value: "internship", label: "实习" },
  { value: "social_recruit", label: "社招" },
];

const STATUS_LABELS: Record<ResumeStatus, string> = {
  draft: "草稿",
  submitted: "已投递",
  archived: "已淘汰",
};

const SCENARIO_LABELS: Record<ScenarioKey, string> = {
  campus_recruit: "校招",
  internship: "实习",
  social_recruit: "社招",
};

function localDateKey(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function defaultSnapshotTitle(snapshots: ResumeSummary[], now = new Date()): string {
  const today = localDateKey(now);
  const count = snapshots.filter(
    (snapshot) => localDateKey(new Date(snapshot.created_at)) === today
  ).length;
  return `${today} #${count + 1}`;
}

function formatDateTime(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  const hours = String(date.getHours()).padStart(2, "0");
  const minutes = String(date.getMinutes()).padStart(2, "0");
  return `${localDateKey(date)} ${hours}:${minutes}`;
}

function jdLabel(snapshot: ResumeSummary): string {
  const parts = [snapshot.jd.company, snapshot.jd.position].filter(Boolean);
  return parts.length > 0 ? parts.join(" · ") : "无 JD / 岗位";
}

interface SnapshotPanelProps {
  userId: string;
  selection: SelectionItem[];
  selectedPoints: ExperiencePoint[];
  snapshots: ResumeSummary[];
  snapshotsLoading: boolean;
  snapshotsError: string | null;
  onRefreshSnapshots: () => Promise<void>;
  onRetrySnapshots: () => void;
  onGoSelect: () => void;
  /** 返回 false 时不跳转，用来在有未保存修改时先向用户确认 */
  onBeforeOpen?: () => boolean;
  /** 返回 false 时不删除，用来在删除当前正在编辑的简历前再确认一次 */
  onBeforeDelete?: (resumeId: string) => boolean;
  onSnapshotDeleted?: (resumeId: string) => void;
}

export function SnapshotPanel({
  userId,
  selection,
  selectedPoints,
  snapshots,
  snapshotsLoading,
  snapshotsError,
  onRefreshSnapshots,
  onRetrySnapshots,
  onGoSelect,
  onBeforeOpen,
  onBeforeDelete,
  onSnapshotDeleted,
}: SnapshotPanelProps) {
  const [title, setTitle] = useState("");
  const [scenario, setScenario] = useState<ScenarioKey>("campus_recruit");
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);
  const [createMessage, setCreateMessage] = useState<string | null>(null);

  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const [viewingId, setViewingId] = useState<string | null>(null);
  const [detail, setDetail] = useState<ResumeSnapshot | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);

  const generatedTitle = defaultSnapshotTitle(snapshots);

  const handleCreate = async () => {
    if (selection.length === 0) {
      setCreateError("请先在“手动选点”勾选至少一个点");
      return;
    }
    setCreating(true);
    setCreateError(null);
    setCreateMessage(null);
    try {
      const created = await apiClient.createResumeSnapshot(userId, {
        title: title.trim() || generatedTitle,
        scenario,
        selection,
      });
      setTitle("");
      await onRefreshSnapshots();
      setCreateMessage(`已创建快照“${created.title}”（${STATUS_LABELS[created.status]}）`);
    } catch (error) {
      setCreateError(errorMessage(error));
    } finally {
      setCreating(false);
    }
  };

  const handleView = async (resumeId: string) => {
    setViewingId(resumeId);
    setDetail(null);
    setDetailError(null);
    setDetailLoading(true);
    try {
      const snapshot = await apiClient.getResumeSnapshot(userId, resumeId);
      setDetail(snapshot);
    } catch (error) {
      setDetailError(errorMessage(error));
    } finally {
      setDetailLoading(false);
    }
  };

  const handleDelete = async (snapshot: ResumeSummary) => {
    if (!window.confirm(`确定删除快照“${snapshot.title}”吗？删除后不可恢复。`)) return;
    if (onBeforeDelete && !onBeforeDelete(snapshot.id)) return;
    setDeletingId(snapshot.id);
    setDeleteError(null);
    try {
      await apiClient.deleteResumeSnapshot(userId, snapshot.id);
      if (viewingId === snapshot.id) {
        setViewingId(null);
        setDetail(null);
        setDetailError(null);
      }
      onSnapshotDeleted?.(snapshot.id);
      await onRefreshSnapshots();
    } catch (error) {
      setDeleteError(errorMessage(error));
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>创建快照</CardTitle>
          <CardDescription>
            用“手动选点”的结果创建草稿快照，不需要填写 JD。标题留空时自动生成当天日期加序号。
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {selectedPoints.length === 0 ? (
            <div className="space-y-3 rounded-md border border-dashed border-slate-300 p-4">
              <p className="text-sm text-slate-600">当前还没有选择任何点。</p>
              <Button type="button" variant="outline" onClick={onGoSelect}>
                去手动选点
              </Button>
            </div>
          ) : (
            <div className="space-y-2 rounded-md border border-slate-200 bg-slate-50 p-3">
              <p className="text-sm font-medium text-slate-700">
                当前选择：{selectedPoints.length} 个点（{selection.length} 个项目）
              </p>
              <ul className="list-disc space-y-1 pl-5 text-sm text-slate-600">
                {selectedPoints.map((point) => (
                  <li key={point.id}>{point.line}</li>
                ))}
              </ul>
            </div>
          )}

          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1.5">
              <label htmlFor="snapshot-title" className="text-sm font-medium text-slate-700">
                快照标题
              </label>
              <Input
                id="snapshot-title"
                value={title}
                onChange={(event) => setTitle(event.target.value)}
                placeholder={generatedTitle}
                maxLength={100}
              />
              <p className="text-xs text-slate-500">留空将使用“{generatedTitle}”，可自行修改。</p>
            </div>
            <div className="space-y-1.5">
              <label htmlFor="snapshot-scenario" className="text-sm font-medium text-slate-700">
                简历场景
              </label>
              <Select
                value={scenario}
                onValueChange={(value) => setScenario(value as ScenarioKey)}
              >
                <SelectTrigger id="snapshot-scenario">
                  <SelectValue placeholder="选择场景" />
                </SelectTrigger>
                <SelectContent>
                  {SCENARIO_OPTIONS.map((option) => (
                    <SelectItem key={option.value} value={option.value}>
                      {option.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>

          {createError && (
            <div
              role="alert"
              className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
            >
              {createError}
            </div>
          )}
          {createMessage && (
            <p role="status" className="text-sm text-emerald-700">
              {createMessage}
            </p>
          )}

          <Button
            type="button"
            onClick={handleCreate}
            disabled={creating || selection.length === 0}
            className="gap-2"
          >
            <FileText className="w-4 h-4" />
            {creating ? "创建中…" : "创建快照"}
          </Button>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <CardTitle>快照列表</CardTitle>
              <CardDescription>查看或删除已保存的快照。</CardDescription>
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
          {deleteError && (
            <div
              role="alert"
              className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
            >
              {deleteError}
            </div>
          )}

          {snapshotsLoading && snapshots.length === 0 ? (
            <p className="text-sm text-slate-600">正在加载快照…</p>
          ) : snapshots.length === 0 ? (
            <p className="text-sm text-slate-600">还没有快照。</p>
          ) : (
            <ul className="space-y-3">
              {snapshots.map((snapshot) => (
                <li
                  key={snapshot.id}
                  className="rounded-lg border border-slate-200 p-4"
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="font-medium text-slate-900">{snapshot.title}</p>
                        <Badge variant="secondary">{STATUS_LABELS[snapshot.status]}</Badge>
                        <Badge variant="outline">{SCENARIO_LABELS[snapshot.scenario]}</Badge>
                      </div>
                      <p className="text-sm text-slate-600">{jdLabel(snapshot)}</p>
                      <p className="text-xs text-slate-500">
                        创建于 {formatDateTime(snapshot.created_at)}
                      </p>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <Link
                        href={`/workspace?resume_id=${encodeURIComponent(snapshot.id)}`}
                        onClick={(event) => {
                          if (onBeforeOpen && !onBeforeOpen()) event.preventDefault();
                        }}
                      >
                        <Button type="button" variant="outline" size="sm" className="gap-1.5">
                          <Pencil className="w-3.5 h-3.5" />
                          预览/编辑
                        </Button>
                      </Link>
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        onClick={() => void handleView(snapshot.id)}
                        disabled={detailLoading && viewingId === snapshot.id}
                        className="gap-1.5"
                      >
                        <Eye className="w-3.5 h-3.5" />
                        查看
                      </Button>
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        onClick={() => void handleDelete(snapshot)}
                        disabled={deletingId === snapshot.id}
                        className="gap-1.5 text-red-600 hover:text-red-700"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                        {deletingId === snapshot.id ? "删除中…" : "删除"}
                      </Button>
                    </div>
                  </div>
                </li>
              ))}
            </ul>
          )}

          {viewingId && (detailLoading || detailError || detail) && (
            <div className="space-y-3 rounded-lg border border-slate-200 bg-slate-50 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-medium text-slate-900">快照详情</p>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() => {
                    setViewingId(null);
                    setDetail(null);
                    setDetailError(null);
                  }}
                >
                  关闭
                </Button>
              </div>
              {detailLoading && <p className="text-sm text-slate-600">正在加载详情…</p>}
              {detailError && (
                <p role="alert" className="text-sm text-red-600">
                  {detailError}
                </p>
              )}
              {detail && (
                <div className="space-y-3 text-sm">
                  <p className="text-slate-700">
                    <span className="font-medium">标题：</span>
                    {detail.title}
                  </p>
                  <p className="text-slate-700">
                    <span className="font-medium">岗位：</span>
                    {detail.jd.company || detail.jd.position
                      ? [detail.jd.company, detail.jd.position].filter(Boolean).join(" · ")
                      : "未填写"}
                  </p>
                  {detail.jd.text && (
                    <p className="whitespace-pre-wrap text-slate-700">
                      <span className="font-medium">JD：</span>
                      {detail.jd.text}
                    </p>
                  )}
                  <div className="space-y-2">
                    <p className="font-medium text-slate-700">
                      模块（{detail.modules.length}）
                    </p>
                    {detail.modules.length === 0 ? (
                      <p className="text-slate-600">没有模块内容。</p>
                    ) : (
                      detail.modules.map((module) => (
                        <div key={module.key} className="rounded-md border border-slate-200 bg-white p-3">
                          <p className="font-medium text-slate-800">{module.title}</p>
                          <pre className="mt-2 max-h-60 overflow-auto whitespace-pre-wrap break-words rounded bg-slate-50 p-2 text-xs text-slate-700">
                            {JSON.stringify(module.content, null, 2)}
                          </pre>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
