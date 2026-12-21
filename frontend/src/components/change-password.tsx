"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { APIError, apiClient } from "@/lib/api-client";
import { clearSession } from "@/lib/session";

/**
 * 修改密码入口（change user-auth）：成功后服务端已使全部会话失效，
 * 本地清会话并回登录页重新登录。auth 面 401/400 走内联错误，不触发会话失效跳转。
 */
export function ChangePasswordButton() {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [oldPassword, setOldPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (submitting) return;
    setError(null);
    if (newPassword !== confirmPassword) {
      setError("两次输入的新密码不一致");
      return;
    }
    setSubmitting(true);
    try {
      await apiClient.authChangePassword(oldPassword, newPassword);
      clearSession();
      router.replace("/login");
    } catch (err) {
      setError(err instanceof APIError ? err.message : "修改失败，请稍后重试");
      setSubmitting(false);
    }
  };

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        setOpen(next);
        if (!next) {
          setError(null);
          setOldPassword("");
          setNewPassword("");
          setConfirmPassword("");
        }
      }}
    >
      <DialogTrigger asChild>
        <Button type="button" variant="outline" size="sm" className="h-8">
          修改密码
        </Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-sm">
        <DialogHeader>
          <DialogTitle>修改密码</DialogTitle>
          <DialogDescription>修改成功后需要用新密码重新登录</DialogDescription>
        </DialogHeader>
        <form className="space-y-4" onSubmit={onSubmit}>
          {error !== null && (
            <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">
              {error}
            </p>
          )}
          <div className="space-y-1.5">
            <label htmlFor="change-old-password" className="text-sm font-medium">
              原密码
            </label>
            <Input
              id="change-old-password"
              type="password"
              autoComplete="current-password"
              value={oldPassword}
              onChange={(e) => setOldPassword(e.target.value)}
              required
            />
          </div>
          <div className="space-y-1.5">
            <label htmlFor="change-new-password" className="text-sm font-medium">
              新密码
            </label>
            <Input
              id="change-new-password"
              type="password"
              autoComplete="new-password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              required
            />
          </div>
          <div className="space-y-1.5">
            <label htmlFor="change-confirm-password" className="text-sm font-medium">
              确认新密码
            </label>
            <Input
              id="change-confirm-password"
              type="password"
              autoComplete="new-password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              required
            />
          </div>
          <Button
            type="submit"
            className="w-full"
            disabled={submitting || oldPassword === "" || newPassword === "" || confirmPassword === ""}
          >
            {submitting ? "提交中…" : "确认修改"}
          </Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}
