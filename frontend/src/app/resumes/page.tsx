"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Archive,
  ChevronLeft,
  Copy,
  Eye,
  Pencil,
  Plus,
  RefreshCw,
  Send,
  Trash2,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { apiClient } from "@/lib/api-client";
import { getUser } from "@/lib/session";
import { ChangePasswordButton } from "@/components/change-password";
import { CreditsBalance } from "@/components/credits-balance";
import { LogoutButton, SessionGate } from "@/components/session-gate";
import {
  SCENARIO_LABELS,
  STATUS_LABELS,
  defaultScenario,
  defaultSnapshotTitle,
  formatDateTime,
} from "@/lib/resume-meta";
import type { ResumeSubmitRequest, ResumeSummary } from "@/types";
import { RenameResumeDialog, SubmitResumeDialog } from "./resume-dialogs";

type RowAction = "rename" | "submit" | "archive" | "copy" | "delete";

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
  return (
    <SessionGate>
      <ResumesContent />
    </SessionGate>
  );
}

function ResumesContent() {
  const router = useRouter();
  const [userId, setUserId] = useState<string | null>(null);
  const [username, setUsername] = useState<string | null>(null);
  const [snapshots, setSnapshots] = useState<ResumeSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);
  const [pending, setPending] = useState<{ id: string; action: RowAction } | null>(null);
  const [actionMessage, setActionMessage] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [renameTarget, setRenameTarget] = useState<ResumeSummary | null>(null);
  const [submitTarget, setSubmitTarget] = useState<ResumeSummary | null>(null);
  const [dialogError, setDialogError] = useState<string | null>(null);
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
    const user = getUser();
    const uid = user?.userId ?? null;
    setUserId(uid);
    setUsername(user?.username ?? null);
    if (!uid) return; // SessionGate 会在无会话时跳登录，这里不发起请求
    void loadSnapshots(uid);
  }, [loadSnapshots]);

  const handleCreate = async () => {
    if (!userId || creating || loading || loadError || pending) return;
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

  const openRename = (snapshot: ResumeSummary) => {
    if (pending || creating) return;
    setActionMessage(null);
    setActionError(null);
    setDialogError(null);
    setRenameTarget(snapshot);
  };

  const handleRename = async (title: string) => {
    if (!userId || !renameTarget || pending || creating) return;
    const id = renameTarget.id;
    setPending({ id, action: "rename" });
    setDialogError(null);
    try {
      const updated = await apiClient.updateResumeSnapshot(userId, id, { title });
      setRenameTarget(null);
      setActionMessage(`已重命名为“${updated.title}”`);
      await loadSnapshots(userId);
    } catch (error) {
      setDialogError(errorMessage(error));
    } finally {
      setPending(null);
    }
  };

  const openSubmit = (snapshot: ResumeSummary) => {
    if (pending || creating) return;
    setActionMessage(null);
    setActionError(null);
    setDialogError(null);
    setSubmitTarget(snapshot);
  };

  const handleSubmit = async (payload: ResumeSubmitRequest) => {
    if (!userId || !submitTarget || pending || creating) return;
    const id = submitTarget.id;
    setPending({ id, action: "submit" });
    setDialogError(null);
    try {
      const updated = await apiClient.submitResumeSnapshot(userId, id, payload);
      setSubmitTarget(null);
      setActionMessage(`已将“${updated.title}”标记为已投递`);
      await loadSnapshots(userId);
    } catch (error) {
      setDialogError(errorMessage(error));
    } finally {
      setPending(null);
    }
  };

  const handleArchive = async (snapshot: ResumeSummary) => {
    if (!userId || pending || creating) return;
    if (!window.confirm(`确定把简历“${snapshot.title}”标记为已淘汰吗？`)) return;
    setPending({ id: snapshot.id, action: "archive" });
    setActionMessage(null);
    setActionError(null);
    try {
      await apiClient.archiveResumeSnapshot(userId, snapshot.id);
      setActionMessage(`已将“${snapshot.title}”标记为已淘汰`);
      await loadSnapshots(userId);
    } catch (error) {
      setActionError(errorMessage(error));
    } finally {
      setPending(null);
    }
  };

  const handleCopy = async (snapshot: ResumeSummary) => {
    if (!userId || pending || creating) return;
    setPending({ id: snapshot.id, action: "copy" });
    setActionMessage(null);
    setActionError(null);
    try {
      const copied = await apiClient.copyResumeSnapshot(userId, snapshot.id);
      setActionMessage(`已复制为“${copied.title}”`);
      await loadSnapshots(userId);
    } catch (error) {
      setActionError(errorMessage(error));
    } finally {
      setPending(null);
    }
  };

  const handleDelete = async (snapshot: ResumeSummary) => {
    if (!userId || pending || creating) return;
    if (!window.confirm(`确定删除简历“${snapshot.title}”吗？删除后不可恢复。`)) return;
    setPending({ id: snapshot.id, action: "delete" });
    setActionMessage(null);
    setActionError(null);
    try {
      await apiClient.deleteResumeSnapshot(userId, snapshot.id);
      setActionMessage(`已删除“${snapshot.title}”`);
      await loadSnapshots(userId);
    } catch (error) {
      setActionError(errorMessage(error));
    } finally {
      setPending(null);
    }
  };

  const rowActionFor = (id: string): RowAction | null =>
    pending?.id === id ? pending.action : null;

  return (
    <main className="min-h-screen bg-canvas">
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
          <h1 className="truncate text-base font-semibold text-slate-900">用户中心</h1>
          {!loading && !loadError && (
            <span className="shrink-0 text-xs text-slate-500">{snapshots.length} 份</span>
          )}
        </div>
        <div className="flex shrink-0 items-center gap-2">
          <Button
            type="button"
            size="sm"
            onClick={() => void handleCreate()}
            disabled={creating || !userId || loading || loadError !== null || pending !== null}
            className="h-8 gap-1.5 bg-ink text-white hover:bg-ink/85"
          >
            <Plus className="h-4 w-4" aria-hidden />
            {creating ? "创建中…" : "新建简历"}
          </Button>
        </div>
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
        {actionMessage && (
          <p
            role="status"
            className="rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-700"
          >
            {actionMessage}
          </p>
        )}
        {actionError && (
          <div
            role="alert"
            className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
          >
            {actionError}
          </div>
        )}

        <div className="grid gap-4 md:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>账号信息</CardTitle>
              <CardDescription>当前登录账号与积分余额。</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="min-w-0">
                  <p className="text-xs text-slate-500">用户名</p>
                  <p className="break-all font-medium text-slate-900">{username ?? "—"}</p>
                </div>
                <CreditsBalance />
              </div>
              <div className="flex flex-wrap gap-2">
                <ChangePasswordButton />
                <LogoutButton />
              </div>
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>演示使用</CardTitle>
              <CardDescription>
                使用预置数据跟随引导体验完整流程，不消耗积分、不调用真实 AI。
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Button asChild size="sm" className="h-8 gap-1.5">
                <Link href="/demo">进入演示</Link>
              </Button>
            </CardContent>
          </Card>
        </div>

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
                  disabled={creating || !userId || loading || loadError !== null || pending !== null}
                  className="gap-1.5 bg-ink text-white hover:bg-ink/85"
                >
                  <Plus className="h-4 w-4" aria-hidden />
                  {creating ? "创建中…" : "新建简历"}
                </Button>
              </div>
            ) : (
              <ul className="space-y-3">
                {snapshots.map((snapshot) => {
                  const applied = appliedLabel(snapshot);
                  const action = rowActionFor(snapshot.id);
                  const busy = pending !== null || creating;
                  const isDraft = snapshot.status === "draft";
                  const isSubmitted = snapshot.status === "submitted";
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
                            onClick={(event) => {
                              if (busy) event.preventDefault();
                            }}
                          >
                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              disabled={busy}
                              className="gap-1.5"
                            >
                              {isDraft ? (
                                <Pencil className="h-3.5 w-3.5" aria-hidden />
                              ) : (
                                <Eye className="h-3.5 w-3.5" aria-hidden />
                              )}
                              {isDraft ? "编辑" : "查看"}
                            </Button>
                          </Link>
                          {isDraft && (
                            <>
                              <Button
                                type="button"
                                variant="outline"
                                size="sm"
                                onClick={() => openRename(snapshot)}
                                disabled={busy}
                                className="gap-1.5"
                              >
                                <Pencil className="h-3.5 w-3.5" aria-hidden />
                                {action === "rename" ? "保存中…" : "重命名"}
                              </Button>
                              <Button
                                type="button"
                                variant="outline"
                                size="sm"
                                onClick={() => openSubmit(snapshot)}
                                disabled={busy}
                                className="gap-1.5"
                              >
                                <Send className="h-3.5 w-3.5" aria-hidden />
                                {action === "submit" ? "投递中…" : "标记已投递"}
                              </Button>
                            </>
                          )}
                          {isSubmitted && (
                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              onClick={() => void handleArchive(snapshot)}
                              disabled={busy}
                              className="gap-1.5"
                            >
                              <Archive className="h-3.5 w-3.5" aria-hidden />
                              {action === "archive" ? "淘汰中…" : "标记已淘汰"}
                            </Button>
                          )}
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() => void handleCopy(snapshot)}
                            disabled={busy}
                            className="gap-1.5"
                          >
                            <Copy className="h-3.5 w-3.5" aria-hidden />
                            {action === "copy" ? "复制中…" : "复制"}
                          </Button>
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() => void handleDelete(snapshot)}
                            disabled={busy}
                            className="gap-1.5 text-red-600 hover:text-red-700"
                          >
                            <Trash2 className="h-3.5 w-3.5" aria-hidden />
                            {action === "delete" ? "删除中…" : "删除"}
                          </Button>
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

      <RenameResumeDialog
        open={renameTarget !== null}
        onOpenChange={(open) => {
          if (!open && pending?.action !== "rename") {
            setRenameTarget(null);
            setDialogError(null);
          }
        }}
        initialTitle={renameTarget?.title ?? ""}
        saving={pending?.action === "rename"}
        error={dialogError}
        onSubmit={(title) => void handleRename(title)}
      />
      <SubmitResumeDialog
        open={submitTarget !== null}
        onOpenChange={(open) => {
          if (!open && pending?.action !== "submit") {
            setSubmitTarget(null);
            setDialogError(null);
          }
        }}
        snapshot={submitTarget}
        submitting={pending?.action === "submit"}
        error={dialogError}
        onSubmit={(payload) => void handleSubmit(payload)}
      />
    </main>
  );
}
