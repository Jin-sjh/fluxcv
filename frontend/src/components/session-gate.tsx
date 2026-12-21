"use client";

import { useEffect, useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";

import { Button } from "@/components/ui/button";
import { apiClient } from "@/lib/api-client";
import { SESSION_EXPIRED_EVENT, clearSession, getSession } from "@/lib/session";

function loginTarget(): string {
  const next = encodeURIComponent(`${window.location.pathname}${window.location.search}`);
  return `/login?next=${next}`;
}

/**
 * Client-side gate for pages that need a login session (change user-auth).
 * Renders children unchanged; redirects to /login (carrying the current path as
 * ?next=) when no session is saved and when the api-client reports an expired
 * session via fluxcv:session-expired. Concurrent expiries redirect only once.
 */
export function SessionGate({ children }: { children: ReactNode }) {
  const router = useRouter();

  useEffect(() => {
    if (getSession() === null) {
      router.replace(loginTarget());
      return;
    }
    let redirecting = false;
    const onExpired = () => {
      if (redirecting) return;
      redirecting = true;
      // notifySessionExpired already cleared the session; this covers other dispatchers.
      clearSession();
      router.replace(loginTarget());
    };
    window.addEventListener(SESSION_EXPIRED_EVENT, onExpired);
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, onExpired);
  }, [router]);

  return <>{children}</>;
}

/** 登出：服务端会话立即失效，本地清会话并回登录页。 */
export function LogoutButton() {
  const router = useRouter();
  const [busy, setBusy] = useState(false);

  const logout = async () => {
    if (busy) return;
    setBusy(true);
    try {
      await apiClient.authLogout();
    } catch {
      // 会话可能已失效（401）或网络故障：无论服务端结果如何都完成本地登出。
    }
    clearSession();
    router.replace("/login");
  };

  return (
    <Button
      type="button"
      variant="outline"
      size="sm"
      className="h-8"
      onClick={() => void logout()}
      disabled={busy}
    >
      {busy ? "登出中…" : "登出"}
    </Button>
  );
}
