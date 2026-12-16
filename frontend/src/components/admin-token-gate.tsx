"use client";

import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { ADMIN_TOKEN_REQUIRED_EVENT, ADMIN_TOKEN_UNCONFIGURED_EVENT } from "@/lib/api-client";
import {
  ADMIN_TOKEN_CHANGED_EVENT,
  clearAdminToken,
  getAdminToken,
  setAdminToken,
} from "@/lib/admin-token";

const UNCONFIGURED_MESSAGE = "服务端未设置 FLUXCV_ADMIN_TOKEN，请在服务端 .env 中配置后重启";

/**
 * Listens for auth events from the api-client (change api-access-control).
 * 401: asks for the admin token once (state is shared, so concurrent 401s open one dialog).
 * 503 (server has no token): shows a configuration notice, no prompt.
 */
export function AdminTokenGate() {
  const [promptOpen, setPromptOpen] = useState(false);
  const [unconfigured, setUnconfigured] = useState(false);
  const [draft, setDraft] = useState("");
  const [hasToken, setHasToken] = useState(false);

  useEffect(() => {
    setHasToken(getAdminToken() !== null);
    const onRequired = () => setPromptOpen(true);
    const onUnconfigured = () => setUnconfigured(true);
    window.addEventListener(ADMIN_TOKEN_REQUIRED_EVENT, onRequired);
    window.addEventListener(ADMIN_TOKEN_UNCONFIGURED_EVENT, onUnconfigured);
    // Another tab may save or clear the token; keep the clear button in step.
    const onStorage = (e: StorageEvent) => {
      if (e.key === null || e.key === "fluxcv_admin_token") setHasToken(getAdminToken() !== null);
    };
    window.addEventListener("storage", onStorage);
    return () => {
      window.removeEventListener(ADMIN_TOKEN_REQUIRED_EVENT, onRequired);
      window.removeEventListener(ADMIN_TOKEN_UNCONFIGURED_EVENT, onUnconfigured);
      window.removeEventListener("storage", onStorage);
    };
  }, []);

  const save = () => {
    const value = draft.trim();
    if (!value) return;
    setAdminToken(value);
    setDraft("");
    setHasToken(true);
    setUnconfigured(false);
    setPromptOpen(false);
    window.dispatchEvent(new Event(ADMIN_TOKEN_CHANGED_EVENT));
  };

  const clear = () => {
    clearAdminToken();
    setHasToken(false);
    window.dispatchEvent(new Event(ADMIN_TOKEN_CHANGED_EVENT));
  };

  return (
    <>
      {unconfigured && (
        <div
          role="alert"
          className="fixed inset-x-0 top-0 z-50 flex items-center justify-between gap-4 bg-amber-100 px-4 py-2 text-sm text-amber-900 border-b border-amber-300"
        >
          <span>{UNCONFIGURED_MESSAGE}</span>
          <Button variant="ghost" size="sm" onClick={() => setUnconfigured(false)}>
            关闭
          </Button>
        </div>
      )}

      {hasToken && (
        <div className="fixed bottom-3 left-3 z-40">
          <Button variant="outline" size="sm" onClick={clear}>
            清除管理令牌
          </Button>
        </div>
      )}

      <Dialog open={promptOpen} onOpenChange={setPromptOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>请输入管理令牌</DialogTitle>
            <DialogDescription>
              服务端要求管理令牌（FLUXCV_ADMIN_TOKEN）。保存后只保存在本浏览器中。
            </DialogDescription>
          </DialogHeader>
          <Input
            type="password"
            autoComplete="off"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") save();
            }}
            placeholder="管理令牌"
          />
          <DialogFooter>
            <Button onClick={save} disabled={!draft.trim()}>
              保存
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
