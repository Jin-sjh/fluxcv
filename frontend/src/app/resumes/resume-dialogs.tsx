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
import type { ResumeSubmitRequest, ResumeSummary } from "@/types";

function localDateTimeInput(date = new Date()): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  const hours = String(date.getHours()).padStart(2, "0");
  const minutes = String(date.getMinutes()).padStart(2, "0");
  return `${year}-${month}-${day}T${hours}:${minutes}`;
}

interface RenameResumeDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  initialTitle: string;
  saving: boolean;
  error: string | null;
  onSubmit: (title: string) => void;
}

export function RenameResumeDialog({
  open,
  onOpenChange,
  initialTitle,
  saving,
  error,
  onSubmit,
}: RenameResumeDialogProps) {
  const [title, setTitle] = useState(initialTitle);
  const [localError, setLocalError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setTitle(initialTitle);
    setLocalError(null);
  }, [open, initialTitle]);

  const handleSubmit = () => {
    if (saving) return;
    const next = title.trim();
    if (!next) {
      setLocalError("标题不能为空");
      return;
    }
    setLocalError(null);
    onSubmit(next);
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="w-[calc(100vw-2rem)] max-w-md">
        <DialogHeader>
          <DialogTitle>重命名简历</DialogTitle>
          <DialogDescription>修改简历标题，最多 100 个字符。</DialogDescription>
        </DialogHeader>
        <div className="space-y-1.5">
          <label htmlFor="rename-resume-title" className="text-sm font-medium text-slate-700">
            简历标题
          </label>
          <Input
            id="rename-resume-title"
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            maxLength={100}
            onKeyDown={(event) => {
              if (event.key === "Enter") handleSubmit();
            }}
          />
        </div>
        {localError && (
          <p role="alert" className="text-sm text-red-600">
            {localError}
          </p>
        )}
        {error && (
          <p role="alert" className="text-sm text-red-600">
            {error}
          </p>
        )}
        <DialogFooter>
          <Button
            type="button"
            variant="outline"
            onClick={() => onOpenChange(false)}
            disabled={saving}
          >
            取消
          </Button>
          <Button
            type="button"
            onClick={handleSubmit}
            disabled={saving}
            className="bg-[#3b66f5] text-white hover:bg-[#2c55e0]"
          >
            {saving ? "保存中…" : "保存"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

interface SubmitResumeDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  snapshot: ResumeSummary | null;
  submitting: boolean;
  error: string | null;
  onSubmit: (payload: ResumeSubmitRequest) => void;
}

export function SubmitResumeDialog({
  open,
  onOpenChange,
  snapshot,
  submitting,
  error,
  onSubmit,
}: SubmitResumeDialogProps) {
  const [company, setCompany] = useState("");
  const [position, setPosition] = useState("");
  const [appliedAt, setAppliedAt] = useState("");
  const [channel, setChannel] = useState("");
  const [localError, setLocalError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setCompany(snapshot?.jd.company ?? "");
    setPosition(snapshot?.jd.position ?? "");
    setAppliedAt(localDateTimeInput());
    setChannel("");
    setLocalError(null);
  }, [open, snapshot]);

  const handleSubmit = () => {
    if (submitting) return;
    const nextCompany = company.trim();
    const nextPosition = position.trim();
    if (!nextCompany) {
      setLocalError("请填写公司");
      return;
    }
    if (!nextPosition) {
      setLocalError("请填写岗位");
      return;
    }
    if (!appliedAt) {
      setLocalError("请选择投递时间");
      return;
    }
    const parsed = new Date(appliedAt);
    if (Number.isNaN(parsed.getTime())) {
      setLocalError("投递时间格式不正确");
      return;
    }
    setLocalError(null);
    onSubmit({
      company: nextCompany,
      position: nextPosition,
      applied_at: parsed.toISOString(),
      channel: channel.trim(),
    });
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="w-[calc(100vw-2rem)] max-w-md">
        <DialogHeader>
          <DialogTitle>标记已投递</DialogTitle>
          <DialogDescription>
            填写投递信息，确认后简历状态变为已投递并冻结，之后不能再编辑。
          </DialogDescription>
        </DialogHeader>
        <div className="space-y-3">
          <div className="space-y-1.5">
            <label htmlFor="submit-company" className="text-sm font-medium text-slate-700">
              公司
            </label>
            <Input
              id="submit-company"
              value={company}
              onChange={(event) => setCompany(event.target.value)}
              maxLength={100}
            />
          </div>
          <div className="space-y-1.5">
            <label htmlFor="submit-position" className="text-sm font-medium text-slate-700">
              岗位
            </label>
            <Input
              id="submit-position"
              value={position}
              onChange={(event) => setPosition(event.target.value)}
              maxLength={100}
            />
          </div>
          <div className="space-y-1.5">
            <label htmlFor="submit-applied-at" className="text-sm font-medium text-slate-700">
              投递时间
            </label>
            <Input
              id="submit-applied-at"
              type="datetime-local"
              value={appliedAt}
              onChange={(event) => setAppliedAt(event.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <label htmlFor="submit-channel" className="text-sm font-medium text-slate-700">
              渠道
            </label>
            <Input
              id="submit-channel"
              value={channel}
              onChange={(event) => setChannel(event.target.value)}
              maxLength={100}
              placeholder="如 官网 / 内推 / BOSS直聘（选填）"
            />
          </div>
        </div>
        {localError && (
          <p role="alert" className="text-sm text-red-600">
            {localError}
          </p>
        )}
        {error && (
          <p role="alert" className="text-sm text-red-600">
            {error}
          </p>
        )}
        <DialogFooter>
          <Button
            type="button"
            variant="outline"
            onClick={() => onOpenChange(false)}
            disabled={submitting}
          >
            取消
          </Button>
          <Button
            type="button"
            onClick={handleSubmit}
            disabled={submitting}
            className="bg-[#3b66f5] text-white hover:bg-[#2c55e0]"
          >
            {submitting ? "投递中…" : "确认投递"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
