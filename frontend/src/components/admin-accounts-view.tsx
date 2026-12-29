"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ChevronLeft,
  History,
  Loader2,
  Pencil,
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
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { ADMIN_TOKEN_CHANGED_EVENT } from "@/lib/admin-token";
import { APIError, apiClient } from "@/lib/api-client";
import type {
  AdminAccount,
  AdminAccountEvent,
  AdminAccountEventAction,
  AdminCreditAccount,
  AdminCreditTransaction,
  CreditTransactionAction,
} from "@/types";

type AccountAction = "disable" | "enable" | "revoke-sessions" | "delete";
type PendingAction = AccountAction | "adjust";

const ACTION_LABELS: Record<AdminAccountEventAction, string> = {
  disable: "停用",
  enable: "解封",
  revoke_sessions: "撤销会话",
  delete: "删除",
};

const CREDIT_ACTION_LABELS: Record<CreditTransactionAction, string> = {
  signup: "初始发放",
  usage: "调用扣费",
  admin_adjust: "人工调整",
};

const NO_CHANGE_NOTICE = "账号已是目标状态或无活跃会话，未产生变化";
const MAX_ADJUST_DELTA = 1_000_000;
const MAX_REASON_LENGTH = 200;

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

function formatSignedDelta(delta: number): string {
  return delta > 0 ? `+${delta}` : String(delta);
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

function validateAdjust(
  deltaText: string,
  reasonText: string
): { delta: number; reason: string } | { error: string } {
  if (!/^[+-]?\d+$/.test(deltaText)) {
    return { error: "积分变动必须是整数（如 50 或 -30）" };
  }
  const delta = Number(deltaText);
  if (!Number.isSafeInteger(delta)) {
    return { error: "积分变动必须是整数（如 50 或 -30）" };
  }
  if (delta === 0) {
    return { error: "积分变动不能为 0" };
  }
  if (Math.abs(delta) > MAX_ADJUST_DELTA) {
    return { error: `积分变动绝对值不能超过 ${MAX_ADJUST_DELTA}` };
  }
  const reason = reasonText.trim();
  if (!reason) {
    return { error: "请填写调整原因" };
  }
  if (reason.length > MAX_REASON_LENGTH) {
    return { error: `调整原因不能超过 ${MAX_REASON_LENGTH} 字` };
  }
  return { delta, reason };
}

interface DialogState {
  action: "disable" | "revoke-sessions" | "delete";
  account: AdminAccount;
}

interface PendingState {
  userId: string;
  action: PendingAction;
}

interface CreditDialogTarget {
  account: AdminAccount;
}

export function AdminAccountsView() {
  const [accounts, setAccounts] = useState<AdminAccount[] | null>(null);
  const [events, setEvents] = useState<AdminAccountEvent[] | null>(null);
  const [creditAccounts, setCreditAccounts] = useState<AdminCreditAccount[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [pending, setPending] = useState<PendingState | null>(null);
  const [dialog, setDialog] = useState<DialogState | null>(null);
  const [reason, setReason] = useState("");
  const [dialogError, setDialogError] = useState<string | null>(null);
  const [adjustDialog, setAdjustDialog] = useState<CreditDialogTarget | null>(null);
  const [delta, setDelta] = useState("");
  const [adjustReason, setAdjustReason] = useState("");
  const [adjustError, setAdjustError] = useState<string | null>(null);
  const [transactionsDialog, setTransactionsDialog] = useState<CreditDialogTarget | null>(null);
  const [transactions, setTransactions] = useState<AdminCreditTransaction[] | null>(null);
  const [transactionsLoading, setTransactionsLoading] = useState(false);
  const [transactionsError, setTransactionsError] = useState<string | null>(null);
  const requestSeq = useRef(0);
  const transactionsSeq = useRef(0);

  const resetAllDialogs = useCallback(() => {
    transactionsSeq.current += 1;
    setDialog(null);
    setReason("");
    setDialogError(null);
    setAdjustDialog(null);
    setDelta("");
    setAdjustReason("");
    setAdjustError(null);
    setTransactionsDialog(null);
    setTransactions(null);
    setTransactionsLoading(false);
    setTransactionsError(null);
  }, []);

  const load = useCallback(
    async (showLoading: boolean) => {
      const seq = ++requestSeq.current;
      if (showLoading) setLoading(true);
      setLoadError(null);
      try {
        const data = await Promise.all([
          apiClient.listAdminAccounts(),
          apiClient.listAdminAccountEvents(50),
          apiClient.listAdminCredits(),
        ]);
        if (seq !== requestSeq.current) return;
        setAccounts(data[0].accounts);
        setEvents(data[1].events);
        setCreditAccounts(data[2].accounts);
      } catch (error) {
        if (seq !== requestSeq.current) return;
        // Never keep rendering account/event/credit rows fetched with a stale or
        // rejected admin token (401/503) after a failed reload.
        setAccounts(null);
        setEvents(null);
        setCreditAccounts(null);
        setLoadError(errorMessage(error));
        if (error instanceof APIError && (error.status === 401 || error.status === 503)) {
          resetAllDialogs();
        }
      } finally {
        if (seq === requestSeq.current) setLoading(false);
      }
    },
    [resetAllDialogs]
  );

  const loadTransactions = useCallback(
    async (account: AdminAccount) => {
      const seq = ++transactionsSeq.current;
      setTransactionsLoading(true);
      setTransactionsError(null);
      try {
        const data = await apiClient.listAdminCreditTransactions(account.user_id, 100);
        if (seq !== transactionsSeq.current) return;
        setTransactions(data.transactions);
      } catch (error) {
        if (seq !== transactionsSeq.current) return;
        setTransactions(null);
        if (error instanceof APIError && (error.status === 401 || error.status === 503)) {
          resetAllDialogs();
          return;
        }
        setTransactionsError(errorMessage(error));
      } finally {
        if (seq === transactionsSeq.current) setTransactionsLoading(false);
      }
    },
    [resetAllDialogs]
  );

  // Load on mount, on same-tab admin token changes (AdminTokenGate), and on
  // cross-tab storage changes (the gate does not dispatch the changed event there).
  useEffect(() => {
    void load(true);
    const onTokenChanged = () => {
      setNotice(null);
      setActionError(null);
      resetAllDialogs();
      void load(true);
    };
    const onStorage = (event: StorageEvent) => {
      if (event.key === null || event.key === "fluxcv_admin_token") {
        setNotice(null);
        setActionError(null);
        resetAllDialogs();
        void load(true);
      }
    };
    window.addEventListener(ADMIN_TOKEN_CHANGED_EVENT, onTokenChanged);
    window.addEventListener("storage", onStorage);
    return () => {
      window.removeEventListener(ADMIN_TOKEN_CHANGED_EVENT, onTokenChanged);
      window.removeEventListener("storage", onStorage);
    };
  }, [load, resetAllDialogs]);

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

  const openAdjustDialog = (account: AdminAccount) => {
    if (account.is_demo) return;
    setAdjustDialog({ account });
    setDelta("");
    setAdjustReason("");
    setAdjustError(null);
    setActionError(null);
  };

  const adjustSubmitting = pending !== null && pending.action === "adjust";

  const closeAdjustDialog = () => {
    if (adjustSubmitting) return;
    setAdjustDialog(null);
    setDelta("");
    setAdjustReason("");
    setAdjustError(null);
  };

  const submitAdjust = async () => {
    if (!adjustDialog || pending) return;
    const parsed = validateAdjust(delta, adjustReason);
    if ("error" in parsed) {
      setAdjustError(parsed.error);
      return;
    }
    const account = adjustDialog.account;
    setPending({ userId: account.user_id, action: "adjust" });
    setAdjustError(null);
    setActionError(null);
    setNotice(null);
    try {
      const response = await apiClient.adjustAdminCredits(
        account.user_id,
        parsed.delta,
        parsed.reason
      );
      setNotice(`已调整 ${account.username} 积分，当前余额 ${response.balance}`);
      setAdjustDialog(null);
      setDelta("");
      setAdjustReason("");
      setAdjustError(null);
      await load(false);
      if (transactionsDialog && transactionsDialog.account.user_id === account.user_id) {
        await loadTransactions(transactionsDialog.account);
      }
    } catch (error) {
      if (error instanceof APIError && (error.status === 401 || error.status === 503)) {
        resetAllDialogs();
      } else {
        setAdjustError(errorMessage(error));
      }
    } finally {
      setPending(null);
    }
  };

  const openTransactionsDialog = (account: AdminAccount) => {
    setTransactionsDialog({ account });
    setTransactions(null);
    setTransactionsError(null);
    setActionError(null);
    void loadTransactions(account);
  };

  const closeTransactionsDialog = () => {
    transactionsSeq.current += 1;
    setTransactionsDialog(null);
    setTransactions(null);
    setTransactionsError(null);
    setTransactionsLoading(false);
  };

  const dialogSubmitting = dialog !== null && pending !== null;

  const rowAction = (userId: string): PendingAction | null =>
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
                `删除 ${account.username} 后不可恢复，将同时清理该账号的档案、经历点库、点库备份、简历快照、积分钱包与积分流水；治理事件记录会保留。`}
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

  const renderAdjustDialog = () => {
    if (!adjustDialog) return null;
    const { account } = adjustDialog;
    const credit = creditAccounts?.find((item) => item.user_id === account.user_id);
    return (
      <Dialog open onOpenChange={(open) => (open ? undefined : closeAdjustDialog())}>
        <DialogContent className="w-[calc(100vw-2rem)] max-w-md">
          <DialogHeader>
            <DialogTitle>调整积分</DialogTitle>
            <DialogDescription>
              为 {account.username} 人工调整积分，正数增加、负数扣减，调整会写入积分流水。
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
              <div>
                <span className="text-mute">当前积分：</span>
                {credit && credit.balance !== null
                  ? `${credit.balance} 积分`
                  : "积分未知"}
              </div>
            </div>
            <div className="space-y-1.5">
              <label
                htmlFor="admin-credit-delta"
                className="text-sm font-medium text-ink"
              >
                积分变动（整数，非 0）
              </label>
              <Input
                id="admin-credit-delta"
                type="text"
                inputMode="numeric"
                autoComplete="off"
                value={delta}
                onChange={(event) => setDelta(event.target.value)}
                placeholder="如 50 或 -30"
                disabled={adjustSubmitting}
              />
              <p className="text-xs text-mute">
                可填 -{MAX_ADJUST_DELTA} 至 {MAX_ADJUST_DELTA}，调减后余额不能为负。
              </p>
            </div>
            <div className="space-y-1.5">
              <label
                htmlFor="admin-credit-reason"
                className="text-sm font-medium text-ink"
              >
                调整原因（必填）
              </label>
              <Textarea
                id="admin-credit-reason"
                value={adjustReason}
                onChange={(event) => setAdjustReason(event.target.value)}
                placeholder="如 体验套餐 A / 人工补偿"
                disabled={adjustSubmitting}
              />
              <p className="text-xs text-mute">去除首尾空白后不超过 {MAX_REASON_LENGTH} 字。</p>
            </div>
            {adjustError && (
              <p role="alert" className="text-sm text-error-deep">
                {adjustError}
              </p>
            )}
          </div>
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              onClick={closeAdjustDialog}
              disabled={adjustSubmitting}
            >
              取消
            </Button>
            <Button
              type="button"
              onClick={() => void submitAdjust()}
              disabled={adjustSubmitting}
            >
              {adjustSubmitting ? "提交中…" : "确认调整"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    );
  };

  const renderTransactionsDialog = () => {
    if (!transactionsDialog) return null;
    const { account } = transactionsDialog;
    return (
      <Dialog open onOpenChange={(open) => (open ? undefined : closeTransactionsDialog())}>
        <DialogContent className="max-h-[85vh] w-[calc(100vw-2rem)] max-w-2xl overflow-y-auto p-4 sm:p-6">
          <DialogHeader>
            <DialogTitle>积分流水</DialogTitle>
            <DialogDescription className="break-all">
              {account.username}（user_id：{account.user_id}）最近 100 条积分流水。
            </DialogDescription>
          </DialogHeader>
          {transactionsLoading && (
            <div
              role="status"
              className="flex items-center gap-2 rounded-md border border-hairline bg-elevated px-3 py-2 text-sm text-body"
            >
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
              正在加载积分流水…
            </div>
          )}
          {!transactionsLoading && transactionsError && (
            <div
              role="alert"
              className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-red-200 bg-red-50 px-3 py-3 text-sm text-red-700"
            >
              <span className="flex min-w-0 items-start gap-2 break-words">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
                加载失败：{transactionsError}
              </span>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void loadTransactions(account)}
                disabled={transactionsLoading}
              >
                重试
              </Button>
            </div>
          )}
          {!transactionsLoading && !transactionsError && transactions !== null && (
            transactions.length === 0 ? (
              <p className="text-sm text-body">暂无积分流水记录。</p>
            ) : (
              <ul className="space-y-2">
                {transactions.map((transaction) => (
                  <li
                    key={transaction.id}
                    className="rounded-lg border border-hairline p-3 text-xs"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex min-w-0 flex-wrap items-center gap-2">
                        <Badge variant="outline" className="shrink-0">
                          {CREDIT_ACTION_LABELS[transaction.action] ?? transaction.action}
                        </Badge>
                        <span
                          className={
                            transaction.delta > 0
                              ? "font-semibold text-emerald-700"
                              : "font-semibold text-red-700"
                          }
                        >
                          {formatSignedDelta(transaction.delta)}
                        </span>
                        <span className="text-body">
                          变动后余额：{transaction.balance_after}
                        </span>
                      </div>
                      <time
                        className="shrink-0 text-xs text-mute"
                        dateTime={transaction.created_at}
                      >
                        {formatDateTime(transaction.created_at)}
                      </time>
                    </div>
                    <dl className="mt-2 grid grid-cols-1 gap-x-4 gap-y-1 text-body sm:grid-cols-2">
                      <div className="min-w-0">
                        <dt className="inline text-mute">原因：</dt>
                        <dd className="inline break-words">{transaction.reason ?? "—"}</dd>
                      </div>
                      <div className="min-w-0">
                        <dt className="inline text-mute">用途：</dt>
                        <dd className="inline break-all">{transaction.purpose ?? "—"}</dd>
                      </div>
                      <div className="min-w-0">
                        <dt className="inline text-mute">模型：</dt>
                        <dd className="inline break-all">{transaction.model ?? "—"}</dd>
                      </div>
                      <div className="min-w-0">
                        <dt className="inline text-mute">总 token 数：</dt>
                        <dd className="inline">
                          {transaction.total_tokens === null
                            ? "—"
                            : transaction.total_tokens}
                        </dd>
                      </div>
                      <div className="min-w-0">
                        <dt className="inline text-mute">关联用量事件 id：</dt>
                        <dd className="inline">
                          {transaction.usage_event_id === null
                            ? "—"
                            : transaction.usage_event_id}
                        </dd>
                      </div>
                      <div className="min-w-0">
                        <dt className="inline text-mute">流水 id：</dt>
                        <dd className="inline">{transaction.id}</dd>
                      </div>
                    </dl>
                  </li>
                ))}
              </ul>
            )
          )}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={closeTransactionsDialog}>
              关闭
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    );
  };

  const creditByUser = new Map(
    (creditAccounts ?? []).map((credit) => [credit.user_id, credit])
  );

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
            正在加载账号、积分与治理事件…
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
                  查看启用/停用状态与积分余额，执行停用、解封、撤销全部会话、删除账号、调整积分与查看流水操作。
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
                  const credit = creditByUser.get(account.user_id);
                  const creditText = isDemo || credit?.exempt
                    ? "免扣"
                    : credit && credit.balance !== null
                      ? `${credit.balance} 积分`
                      : "积分未知";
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
                            <Badge
                              variant={isDemo || credit?.exempt ? "outline" : "secondary"}
                              className="shrink-0"
                            >
                              {creditText}
                            </Badge>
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
                            onClick={() => openTransactionsDialog(account)}
                            disabled={actionDisabled}
                          >
                            <History className="h-4 w-4" aria-hidden />
                            流水
                          </Button>
                          {!isDemo && (
                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              onClick={() => openAdjustDialog(account)}
                              disabled={actionDisabled}
                            >
                              <Pencil className="h-4 w-4" aria-hidden />
                              {currentAction === "adjust" ? "调整中…" : "调整积分"}
                            </Button>
                          )}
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
                              演示账号免扣，不可调整积分；演示账号不可删除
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
      {renderAdjustDialog()}
      {renderTransactionsDialog()}
    </main>
  );
}
