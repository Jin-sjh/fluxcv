"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ChevronLeft,
  Loader2,
  RefreshCw,
  ShieldAlert,
  Trash2,
  UserCheck,
  UserX,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import { ADMIN_TOKEN_CHANGED_EVENT } from "@/lib/admin-token";
import { APIError, apiClient } from "@/lib/api-client";
import type {
  AdminAccount,
  AdminAccountEvent,
  AdminAccountEventAction,
} from "@/types";

type AccountAction = "disable" | "enable" | "revoke-sessions" | "delete";

const ACTION_LABELS: Record<AdminAccountEventAction, string> = {
  disable: "停用",
  enable: "解封",
  revoke_sessions: "撤销会话",
  delete: "删除",
};

const NO_CHANGE_NOTICE = "账号已是目标状态或无活跃会话，未产生变化";

function formatDateTime(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  const pad = (part: number) => String(part).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(
    date.getHours()
  )}:${pad(date.getMinutes())}`;
}

function errorMessage(error: unknown): string {
  if (error instanceof Error && error.message) return error.message;
  return "请求失败，请稍后重试";
}

function changedNotice(action: AccountAction, account: AdminAccount): string {
  switch (action) {
    case "disable":
      return `已停用账号 ${account.username}`;
    case "enable":
      return `已解封账号 ${account.username}`;
    case "revoke-sessions":
      return `已撤销 ${account.username} 的全部会话`;
    case "delete":
      return `已删除账号 ${account.username}`;
  }
}

interface DialogState {
  action: "disable" | "revoke-sessions" | "delete";
  account: AdminAccount;
}

interface PendingState {
  userId: string;
  action: AccountAction;
}

export function AdminAccountsView() {
  const [accounts, setAccounts] = useState<AdminAccount[] | null>(null);
  const [events, setEvents] = useState<AdminAccountEvent[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [pending, setPending] = useState<PendingState | null>(null);
  const [dialog, setDialog] = useState<DialogState | null>(null);
  const [reason, setReason] = useState("");
  const [dialogError, setDialogError] = useState<string | null>(null);
  const requestSeq = useRef(0);

  const load = useCallback(async (showLoading: boolean) => {
    const seq = ++requestSeq.current;
    if (showLoading) setLoading(true);
    setLoadError(null);
    try {
      const data = await Promise.all([
        apiClient.listAdminAccounts(),
        apiClient.listAdminAccountEvents(50),
      ]);
      if (seq !== requestSeq.current) return;
      setAccounts(data[0].accounts);
      setEvents(data[1].events);
    } catch (error) {
      if (seq !== requestSeq.current) return;
      // Never keep rendering account/event rows fetched with a stale or
      // rejected admin token (401/503) after a failed reload.
      setAccounts(null);
      setEvents(null);
      setLoadError(errorMessage(error));
      if (error instanceof APIError && (error.status === 401 || error.status === 503)) {
        setDialog(null);
        setReason("");
        setDialogError(null);
      }
    } finally {
      if (seq === requestSeq.current) setLoading(false);
    }
  }, []);

  // Load on mount, on same-tab admin token changes (AdminTokenGate), and on
  // cross-tab storage changes (the gate does not dispatch the changed event there).
  useEffect(() => {
    void load(true);
    const resetDialog = () => {
      setDialog(null);
      setReason("");
      setDialogError(null);
    };
    const onTokenChanged = () => {
      setNotice(null);
      setActionError(null);
      resetDialog();
      void load(true);
    };
    const onStorage = (event: StorageEvent) => {
      if (event.key === null || event.key === "fluxcv_admin_token") {
        setNotice(null);
        setActionError(null);
        resetDialog();
        void load(true);
      }
    };
    window.addEventListener(ADMIN_TOKEN_CHANGED_EVENT, onTokenChanged);
    window.addEventListener("storage", onStorage);
    return () => {
      window.removeEventListener(ADMIN_TOKEN_CHANGED_EVENT, onTokenChanged);
      window.removeEventListener("storage", onStorage);
    };
  }, [load]);

  const openDialog = (action: DialogState["action"], account: AdminAccount) => {
    setDialog({ action, account });
    setReason("");
    setDialogError(null);
    setActionError(null);
  };

  const closeDialog = () => {
    if (pending) return;
    setDialog(null);
    setReason("");
    setDialogError(null);
  };

  const submitAction = async (
    action: AccountAction,
    account: AdminAccount,
    reasonText: string | undefined,
    inDialog: boolean
  ) => {
    if (pending) return;
    setPending({ userId: account.user_id, action });
    setActionError(null);
    setNotice(null);
    if (inDialog) setDialogError(null);
    try {
      let response;
      switch (action) {
        case "disable":
          response = await apiClient.disableAdminAccount(account.user_id, reasonText);
          break;
        case "enable":
          response = await apiClient.enableAdminAccount(account.user_id, reasonText);
          break;
        case "revoke-sessions":
          response = await apiClient.revokeAdminAccountSessions(account.user_id, reasonText);
          break;
        case "delete":
          response = await apiClient.deleteAdminAccount(account.user_id, reasonText);
          break;
      }
      setNotice(response.changed ? changedNotice(action, account) : NO_CHANGE_NOTICE);
      setDialog(null);
      setReason("");
      setDialogError(null);
      await load(false);
    } catch (error) {
      const message = errorMessage(error);
      if (inDialog) {
        setDialogError(message);
      } else {
        setActionError(message);
      }
    } finally {
      setPending(null);
    }
  };

  const dialogSubmitting = dialog !== null && pending !== null;

  const rowAction = (userId: string): AccountAction | null =>
    pending !== null && pending.userId === userId ? pending.action : null;

  const renderDialog = () => {
    if (!dialog) return null;
    const { action, account } = dialog;
    const title =
      action === "disable"
        ? "停用账号"
        : action === "revoke-sessions"
          ? "撤销全部会话"
          : "删除账号";
    const confirmLabel =
      action === "disable"
        ? dialogSubmitting
          ? "停用中…"
          : "确认停用"
        : action === "revoke-sessions"
          ? dialogSubmitting
            ? "撤销中…"
            : "确认撤销"
          : dialogSubmitting
            ? "删除中…"
            : "确认删除";
    return (
      <Dialog open onOpenChange={(open) => (open ? undefined : closeDialog())}>
        <DialogContent className="w-[calc(100vw-2rem)] max-w-md">
          <DialogHeader>
            <DialogTitle>{title}</DialogTitle>
            <DialogDescription>
              {action === "disable" &&
                `停用后 ${account.username} 的登录会话会立即失效，且无法再登录。`}
              {action === "revoke-sessions" &&
                `将立即使 ${account.username} 的全部登录会话失效，账号密码与启用状态保持不变。`}
              {action === "delete" &&
                `删除 ${account.username} 后不可恢复，将同时清理该账号的档案、经历点库、点库备份与简历快照；治理事件记录会保留。`}
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-3">
            <div className="rounded-md border border-hairline bg-hairline-soft px-3 py-2 text-sm text-body break-all">
              <div>
                <span className="text-mute">用户名：</span>
                {account.username}
              </div>
              <div>
                <span className="text-mute">user_id：</span>
                {account.user_id}
              </div>
            </div>
            {action !== "delete" && (
              <div className="space-y-1.5">
                <label
                  htmlFor="admin-account-reason"
                  className="text-sm font-medium text-ink"
                >
                  {action === "disable" ? "停用原因（选填）" : "撤销原因（选填）"}
                </label>
                <Textarea
                  id="admin-account-reason"
                  value={reason}
                  onChange={(event) => setReason(event.target.value)}
                  maxLength={200}
                  placeholder="如 违规使用 / 用户申请"
                  disabled={dialogSubmitting}
                />
              </div>
            )}
            {action === "delete" && (
              <p className="flex items-start gap-2 text-sm text-error-deep">
                <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
                删除后用户名会释放，无法恢复账号与业务数据。
              </p>
            )}
            {dialogError && (
              <p role="alert" className="text-sm text-error-deep">
                {dialogError}
              </p>
            )}
          </div>
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={closeDialog}
              disabled={dialogSubmitting}
            >
              取消
            </Button>
            <Button
              type="button"
              variant={action === "delete" ? "destructive" : "default"}
              onClick={() =>
                void submitAction(
                  action,
                  account,
                  action === "delete" ? undefined : reason,
                  true
                )
              }
              disabled={dialogSubmitting}
            >
              {confirmLabel}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    );
  };

  return (
    <main className="min-h-screen bg-canvas">
      <header className="flex min-h-14 shrink-0 flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white px-4 py-2">
        <div className="flex min-w-0 flex-wrap items-center gap-3">
          <Link
            href="/"
            className="flex shrink-0 items-center gap-0.5 text-sm text-slate-500 transition hover:text-slate-900"
          >
            <ChevronLeft className="h-4 w-4" aria-hidden />
            返回首页
          </Link>
          <span className="hidden h-4 w-px shrink-0 bg-slate-200 sm:block" aria-hidden />
          <h1 className="truncate text-base font-semibold text-slate-900">账号管理</h1>
          <Badge variant="outline" className="shrink-0">
            运维面 · 需管理令牌
          </Badge>
        </div>
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={() => void load(true)}
          disabled={loading}
          className="gap-1.5"
        >
          <RefreshCw className="h-4 w-4" aria-hidden />
          刷新
        </Button>
      </header>

      <div className="mx-auto max-w-5xl space-y-4 px-4 py-6">
        {notice && (
          <p
            role="status"
            className="rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-700"
          >
            {notice}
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

        {loading && (
          <div
            role="status"
            className="flex items-center gap-2 rounded-md border border-hairline bg-elevated px-3 py-2 text-sm text-body"
          >
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
            正在加载账号与治理事件…
          </div>
        )}

        {!loading && loadError && (
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-red-200 bg-red-50 px-3 py-3 text-sm text-red-700"
          >
            <span className="flex min-w-0 items-start gap-2 break-words">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
              加载失败：{loadError}
            </span>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => void load(true)}
            >
              重试
            </Button>
          </div>
        )}

        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <CardTitle>账号</CardTitle>
                <CardDescription>
                  查看启用/停用状态，执行停用、解封、撤销全部会话与删除账号操作。
                </CardDescription>
              </div>
              {!loading && !loadError && accounts !== null && (
                <Badge variant="secondary" className="shrink-0">
                  共 {accounts.length} 个账号
                </Badge>
              )}
            </div>
          </CardHeader>
          <CardContent>
            {!loading && !loadError && accounts !== null && accounts.length === 0 && (
              <p className="text-sm text-body">当前没有账号。</p>
            )}
            {!loading && !loadError && accounts !== null && accounts.length > 0 && (
              <ul className="space-y-3">
                {accounts.map((account) => {
                  const currentAction = rowAction(account.user_id);
                  const actionDisabled = pending !== null;
                  const isDemo = account.is_demo;
                  return (
                    <li
                      key={account.user_id}
                      className="rounded-lg border border-hairline p-3 sm:p-4"
                    >
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div className="min-w-0 flex-1 space-y-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="min-w-0 break-all font-semibold text-ink">
                              {account.username}
                            </span>
                            <Badge
                              variant={account.status === "active" ? "secondary" : "destructive"}
                              className="shrink-0"
                            >
                              {account.status === "active" ? "启用" : "停用"}
                            </Badge>
                            {isDemo && (
                              <Badge variant="outline" className="shrink-0">
                                演示账号
                              </Badge>
                            )}
                          </div>
                          <p className="break-all text-xs text-body">
                            <span className="text-mute">user_id：</span>
                            {account.user_id}
                          </p>
                          <dl className="grid grid-cols-1 gap-x-6 gap-y-1 text-xs text-body sm:grid-cols-2">
                            <div>
                              <dt className="inline text-mute">创建时间：</dt>
                              <dd className="inline">{formatDateTime(account.created_at)}</dd>
                            </div>
                            <div>
                              <dt className="inline text-mute">活跃会话：</dt>
                              <dd className="inline">{account.active_session_count}</dd>
                            </div>
                            {account.disabled_at && (
                              <div>
                                <dt className="inline text-mute">停用时间：</dt>
                                <dd className="inline">{formatDateTime(account.disabled_at)}</dd>
                              </div>
                            )}
                            {account.disabled_reason && (
                              <div className="min-w-0 sm:col-span-2">
                                <dt className="inline text-mute">停用原因：</dt>
                                <dd className="inline break-words">{account.disabled_reason}</dd>
                              </div>
                            )}
                          </dl>
                        </div>
                        <div className="flex w-full flex-wrap gap-2 sm:w-auto sm:justify-end">
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() => openDialog("disable", account)}
                            disabled={actionDisabled}
                          >
                            <UserX className="h-4 w-4" aria-hidden />
                            {currentAction === "disable" ? "停用中…" : "停用"}
                          </Button>
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() =>
                              void submitAction("enable", account, undefined, false)
                            }
                            disabled={actionDisabled}
                          >
                            <UserCheck className="h-4 w-4" aria-hidden />
                            {currentAction === "enable" ? "解封中…" : "解封"}
                          </Button>
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() => openDialog("revoke-sessions", account)}
                            disabled={actionDisabled}
                          >
                            {currentAction === "revoke-sessions" ? "撤销中…" : "撤销全部会话"}
                          </Button>
                          <Button
                            type="button"
                            variant="destructive"
                            size="sm"
                            onClick={() => openDialog("delete", account)}
                            disabled={actionDisabled || isDemo}
                            title={isDemo ? "演示账号不可删除" : undefined}
                          >
                            <Trash2 className="h-4 w-4" aria-hidden />
                            {currentAction === "delete" ? "删除中…" : "删除"}
                          </Button>
                          {isDemo && (
                            <span className="w-full text-xs text-mute sm:text-right">
                              演示账号不可删除
                            </span>
                          )}
                        </div>
                      </div>
                    </li>
                  );
                })}
              </ul>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <CardTitle>治理事件</CardTitle>
                <CardDescription>最近 50 条停用、解封、撤销会话与删除记录。</CardDescription>
              </div>
              {!loading && !loadError && events !== null && (
                <Badge variant="secondary" className="shrink-0">
                  共 {events.length} 条
                </Badge>
              )}
            </div>
          </CardHeader>
          <CardContent>
            {!loading && !loadError && events !== null && events.length === 0 && (
              <p className="text-sm text-body">暂无治理事件。</p>
            )}
            {!loading && !loadError && events !== null && events.length > 0 && (
              <ul className="space-y-2">
                {events.map((event) => (
                  <li
                    key={event.id}
                    className="rounded-lg border border-hairline px-3 py-2 text-sm"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex min-w-0 flex-wrap items-center gap-2">
                        <Badge variant="outline" className="shrink-0">
                          {ACTION_LABELS[event.action] ?? event.action}
                        </Badge>
                        <span className="min-w-0 break-all font-medium text-ink">
                          {event.username}
                        </span>
                      </div>
                      <time className="shrink-0 text-xs text-mute" dateTime={event.created_at}>
                        {formatDateTime(event.created_at)}
                      </time>
                    </div>
                    <p className="mt-1 break-all text-xs text-body">
                      <span className="text-mute">user_id：</span>
                      {event.user_id}
                    </p>
                    <p className="mt-1 break-words text-xs text-body">
                      <span className="text-mute">原因：</span>
                      {event.reason ?? "未填写"}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>

      {renderDialog()}
    </main>
  );
}
