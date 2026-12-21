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
      setError(err instanceof APIError ? err.message : "登录失败，请稍后重试");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center px-4">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <CardTitle>登录 fluxCV</CardTitle>
          <CardDescription>使用用户名和密码登录你的简历工作台</CardDescription>
        </CardHeader>
        <CardContent>
          <form className="space-y-4" onSubmit={onSubmit}>
            {error !== null && (
              <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">
                {error}
              </p>
            )}
            <div className="space-y-1.5">
              <label htmlFor="login-username" className="text-sm font-medium">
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
              <label htmlFor="login-password" className="text-sm font-medium">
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
            <p className="text-center text-sm text-slate-500">
              还没有账号？{" "}
              <Link
                href={next === "/workspace" ? "/register" : `/register?next=${encodeURIComponent(next)}`}
                className="text-slate-900 underline underline-offset-2"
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
