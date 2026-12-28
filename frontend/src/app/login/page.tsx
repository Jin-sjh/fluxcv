"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { APIError, apiClient } from "@/lib/api-client";
import { formatRateLimitMessage } from "@/lib/api-error";
import { getSession, setSession } from "@/lib/session";

/** Only same-site absolute paths are accepted as a ?next= target. */
function safeNext(raw: string | null): string {
  if (raw !== null && raw.startsWith("/") && !raw.startsWith("//")) return raw;
  return "/workspace";
}

/** Read once on the client; keeps the page out of Suspense/CSR-bailout territory at build time. */
function readNextParam(): string {
  if (typeof window === "undefined") return "/workspace";
  return safeNext(new URLSearchParams(window.location.search).get("next"));
}

export default function LoginPage() {
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [next, setNext] = useState("/workspace");

  useEffect(() => {
    const target = readNextParam();
    setNext(target);
    if (getSession() !== null) router.replace(target);
  }, [router]);

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (submitting) return;
    setError(null);
    setSubmitting(true);
    try {
      const res = await apiClient.authLogin(username.trim(), password);
      setSession({ token: res.token, userId: res.user_id, username: res.username });
      // 登录身份取代了旧版本地用户选择键（change user-auth，design Compatibility）。
      window.localStorage.removeItem("fluxcv_current_user");
      router.replace(next);
    } catch (err) {
      setError(
        err instanceof APIError
          ? formatRateLimitMessage(err.message, err.status === 429 ? err.details?.retry_after : undefined)
          : "登录失败，请稍后重试"
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-canvas px-4 py-12">
      <Card className="w-full max-w-sm rounded-panel">
        <CardHeader className="p-8 pb-4">
          <CardTitle>登录 fluxCV</CardTitle>
          <CardDescription>使用用户名和密码登录你的简历工作台</CardDescription>
        </CardHeader>
        <CardContent className="p-8 pt-0">
          <form className="space-y-4" onSubmit={onSubmit}>
            {error !== null && (
              <p role="alert" className="rounded-md border border-error/20 bg-error/5 px-3 py-2 text-sm text-error">
                {error}
              </p>
            )}
            <div className="space-y-1.5">
              <label htmlFor="login-username" className="text-sm font-medium text-ink">
                用户名
              </label>
              <Input
                id="login-username"
                autoComplete="username"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                required
              />
            </div>
            <div className="space-y-1.5">
              <label htmlFor="login-password" className="text-sm font-medium text-ink">
                密码
              </label>
              <Input
                id="login-password"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>
            <Button type="submit" className="w-full" disabled={submitting || username.trim() === "" || password === ""}>
              {submitting ? "登录中…" : "登录"}
            </Button>
            <p className="text-center text-sm text-body">
              还没有账号？{" "}
              <Link
                href={next === "/workspace" ? "/register" : `/register?next=${encodeURIComponent(next)}`}
                className="font-medium text-link-deep underline underline-offset-4 hover:text-link"
              >
                注册
              </Link>
            </p>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
