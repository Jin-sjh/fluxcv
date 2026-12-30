"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Loader2, RefreshCw } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { apiClient } from "@/lib/api-client";
import { CREDITS_CHANGED_EVENT } from "@/lib/credits-events";
import { getSession } from "@/lib/session";
import type { CreditBalanceResponse } from "@/types";

/**
 * Workspace header credit balance (change credits-billing).
 * Refreshes on mount, window focus, tab visible, billable AI notifications and
 * manual click; keeps the last successful value when a read fails.
 */
export function CreditsBalance() {
  const [credit, setCredit] = useState<CreditBalanceResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState(false);
  const requestSeq = useRef(0);

  const load = useCallback(async () => {
    // 无会话时 SessionGate 正在跳登录页：不发起必然 401 的请求。
    if (getSession() === null) {
      setLoading(false);
      return;
    }
    const seq = ++requestSeq.current;
    setLoading(true);
    try {
      const result = await apiClient.getCreditBalance();
      if (seq !== requestSeq.current) return;
      setCredit(result);
      setLoadError(false);
    } catch {
      if (seq !== requestSeq.current) return;
      setLoadError(true);
    } finally {
      if (seq === requestSeq.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
    const onFocus = () => {
      void load();
    };
    const onVisibilityChange = () => {
      if (document.visibilityState === "visible") void load();
    };
    const onCreditsChanged = () => {
      void load();
    };
    window.addEventListener("focus", onFocus);
    document.addEventListener("visibilitychange", onVisibilityChange);
    window.addEventListener(CREDITS_CHANGED_EVENT, onCreditsChanged);
    return () => {
      // Discard any in-flight response after unmount when the seq check runs.
      requestSeq.current += 1;
      window.removeEventListener("focus", onFocus);
      document.removeEventListener("visibilitychange", onVisibilityChange);
      window.removeEventListener(CREDITS_CHANGED_EVENT, onCreditsChanged);
    };
  }, [load]);

  return (
    <div
      className="flex min-w-0 max-w-full flex-wrap items-center gap-2"
      aria-label="积分余额"
    >
      {credit === null && loading && (
        <span
          role="status"
          className="inline-flex items-center gap-1 whitespace-nowrap text-xs text-mute"
        >
          <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden />
          读取积分…
        </span>
      )}
      {credit !== null && credit.exempt && (
        <Badge variant="outline" className="shrink-0 whitespace-nowrap">
          免扣
        </Badge>
      )}
      {credit !== null && !credit.exempt && (
        <Badge variant="secondary" className="shrink-0 whitespace-nowrap">
          {credit.balance === null ? "积分未知" : `${credit.balance} 积分`}
        </Badge>
      )}
      {loadError && (
        <span className="inline-flex min-w-0 flex-wrap items-center gap-1 text-xs text-error-deep">
          <span role="alert">积分读取失败</span>
          <button
            type="button"
            className="shrink-0 underline underline-offset-2 hover:text-error disabled:opacity-50"
            onClick={() => void load()}
            disabled={loading}
          >
            重试
          </button>
        </span>
      )}
      <Button
        type="button"
        variant="ghost"
        size="icon"
        className="h-8 w-8 shrink-0"
        aria-label="刷新积分"
        title="刷新积分"
        onClick={() => void load()}
        disabled={loading}
      >
        <RefreshCw className={loading ? "animate-spin" : undefined} aria-hidden />
      </Button>
    </div>
  );
}
