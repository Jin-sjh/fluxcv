"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ChevronLeft, FileText, Pencil, Plus, RefreshCw } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { apiClient } from "@/lib/api-client";
import {
  SCENARIO_LABELS,
  STATUS_LABELS,
  defaultScenario,
  defaultSnapshotTitle,
  formatDateTime,
} from "@/lib/resume-meta";
import { ensureCurrentUserId } from "@/lib/storage";
import type { ResumeSummary } from "@/types";

function errorMessage(error: unknown): string {
  if (error instanceof Error) return error.message || "请求失败";
  return "请求失败";
}

function jdLabel(snapshot: ResumeSummary): string {
  const parts = [snapshot.jd.company, snapshot.jd.position].filter(Boolean);
  return parts.length > 0 ? parts.join(" · ") : "无 JD / 岗位";
}

function appliedLabel(snapshot: ResumeSummary): string | null {
  const applied = snapshot.applied_to;
  if (!applied) return null;
  return [
    [applied.company, applied.position].filter(Boolean).join(" · "),
    applied.channel,
    formatDateTime(applied.applied_at),
  ]
    .filter(Boolean)
    .join(" · ");
}

export default function ResumesPage() {
  const router = useRouter();
  const [userId, setUserId] = useState<string | null>(null);
  const [snapshots, setSnapshots] = useState<ResumeSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);
  const seqRef = useRef(0);

  const loadSnapshots = useCallback(async (uid: string) => {
    const seq = ++seqRef.current;
    setLoading(true);
    setLoadError(null);
    try {
      const list = await apiClient.listResumeSnapshots(uid);
      if (seq === seqRef.current) setSnapshots(list);
    } catch (error) {
      if (seq === seqRef.current) setLoadError(errorMessage(error));
    } finally {
      if (seq === seqRef.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    const uid = ensureCurrentUserId();
    setUserId(uid);
    void loadSnapshots(uid);
  }, [loadSnapshots]);

  const handleCreate = async () => {
    if (!userId || creating) return;
    setCreating(true);
    setCreateError(null);
    try {
      const created = await apiClient.createResumeSnapshot(userId, {
        title: defaultSnapshotTitle(snapshots),
        scenario: await defaultScenario(userId),
        selection: [],
      });
      router.push(`/workspace?resume_id=${encodeURIComponent(created.id)}`);
    } catch (error) {
      setCreateError(errorMessage(error));
    } finally {
      setCreating(false);
    }
  };

  return (
    <main className="min-h-screen bg-[#f3f5f9]">
      <header className="flex min-h-14 shrink-0 flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white px-4 py-2">
        <div className="flex min-w-0 items-center gap-3">
          <Link
            href="/workspace"
            className="flex shrink-0 items-center gap-0.5 text-sm text-slate-500 transition hover:text-slate-900"
          >
            <ChevronLeft className="h-4 w-4" aria-hidden />
            返回编辑
          </Link>
          <span className="h-4 w-px shrink-0 bg-slate-200" aria-hidden />
          <h1 className="truncate text-base font-semibold text-slate-900">我的简历</h1>
          {!loading && !loadError && (
            <span className="shrink-0 text-xs text-slate-500">{snapshots.length} 份</span>
          )}
        </div>
        <Button
          type="button"
          size="sm"
          onClick={() => void handleCreate()}
          disabled={creating || !userId}
          className="h-8 gap-1.5 bg-[#3b66f5] text-white hover:bg-[#2c55e0]"
        >
          <Plus className="h-4 w-4" aria-hidden />
          {creating ? "创建中…" : "新建简历"}
        </Button>
      </header>

      <div className="mx-auto max-w-5xl space-y-4 px-4 py-6">
        {createError && (
          <div
            role="alert"
            className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
          >
            {createError}
          </div>
        )}

        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <CardTitle>全部简历</CardTitle>
                <CardDescription>
                  新建、打开、重命名、标记投递或淘汰、复制与删除你的简历。
                </CardDescription>
              </div>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => {
                  if (userId) void loadSnapshots(userId);
                }}
                disabled={loading || !userId}
                className="gap-2"
              >
                <RefreshCw className="h-4 w-4" aria-hidden />
                刷新
              </Button>
            </div>
          </CardHeader>
          <CardContent className="space-y-3">
            {loadError ? (
              <div
                role="alert"
                className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
              >
                <span>{loadError}</span>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    if (userId) void loadSnapshots(userId);
                  }}
                >
                  重试
                </Button>
              </div>
            ) : loading && snapshots.length === 0 ? (
              <p className="text-sm text-slate-600">正在加载简历…</p>
            ) : snapshots.length === 0 ? (
              <div className="space-y-3 rounded-md border border-dashed border-slate-300 p-4">
                <p className="text-sm text-slate-600">还没有简历。</p>
                <Button
                  type="button"
                  size="sm"
                  onClick={() => void handleCreate()}
                  disabled={creating || !userId}
                  className="gap-1.5 bg-[#3b66f5] text-white hover:bg-[#2c55e0]"
                >
                  <Plus className="h-4 w-4" aria-hidden />
                  {creating ? "创建中…" : "新建简历"}
                </Button>
              </div>
            ) : (
              <ul className="space-y-3">
                {snapshots.map((snapshot) => {
                  const applied = appliedLabel(snapshot);
                  const isDraft = snapshot.status === "draft";
                  return (
                    <li
                      key={snapshot.id}
                      className="rounded-lg border border-slate-200 bg-white p-4"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div className="min-w-0 space-y-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <p className="break-words font-medium text-slate-900">
                              {snapshot.title}
                            </p>
                            <Badge variant="secondary">{STATUS_LABELS[snapshot.status]}</Badge>
                            <Badge variant="outline">{SCENARIO_LABELS[snapshot.scenario]}</Badge>
                          </div>
                          <p className="text-sm text-slate-600">{jdLabel(snapshot)}</p>
                          {applied && (
                            <p className="text-sm text-slate-600">投递信息：{applied}</p>
                          )}
                          <p className="text-xs text-slate-500">
                            创建于 {formatDateTime(snapshot.created_at)} · 更新于{" "}
                            {formatDateTime(snapshot.updated_at)}
                          </p>
                        </div>
                        <div className="flex flex-wrap gap-2">
                          <Link
                            href={`/workspace?resume_id=${encodeURIComponent(snapshot.id)}`}
                          >
                            <Button type="button" variant="outline" size="sm" className="gap-1.5">
                              {isDraft ? (
                                <Pencil className="h-3.5 w-3.5" aria-hidden />
                              ) : (
                                <FileText className="h-3.5 w-3.5" aria-hidden />
                              )}
                              {isDraft ? "编辑" : "查看"}
                            </Button>
                          </Link>
                        </div>
                      </div>
                    </li>
                  );
                })}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>
    </main>
  );
}
