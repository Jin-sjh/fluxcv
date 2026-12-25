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
import { AI_SECTIONS, sectionLabel, type AiSection } from "./ai-intent";

interface AiIntentDialogProps {
  open: boolean;
  initialSection: AiSection;
  reason: string;
  onConfirm: (section: AiSection) => void;
  onCancel: () => void;
}

/**
 * 意图确认弹窗：显示功能名 + 判断理由 + 四个功能单选（默认判断结果），
 * 「确认」进入对应面板，「取消」保留输入不切换。
 */
export function AiIntentDialog({
  open,
  initialSection,
  reason,
  onConfirm,
  onCancel,
}: AiIntentDialogProps) {
  const [selected, setSelected] = useState<AiSection>(initialSection);

  useEffect(() => {
    if (open) setSelected(initialSection);
  }, [open, initialSection]);

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (!next) onCancel();
      }}
    >
      <DialogContent
        className="max-w-lg"
        aria-label={sectionLabel(initialSection)}
      >
        <DialogHeader>
          <DialogTitle>确认要使用的 AI 功能</DialogTitle>
          <DialogDescription>
            根据你的输入，AI 判断需要使用「{sectionLabel(initialSection)}」。
          </DialogDescription>
        </DialogHeader>

        <div className="space-y-2">
          <div className="rounded-md border border-blue-200 bg-blue-50 px-3 py-2 text-sm text-blue-900">
            <span className="font-medium">判断理由：</span>
            {reason}
          </div>
          <p className="text-xs text-muted-foreground">
            如果判断不符合你的需求，可以在下面改选其它功能。
          </p>
          <div role="radiogroup" aria-label="选择 AI 功能" className="grid gap-2">
            {AI_SECTIONS.map((option) => {
              const checked = selected === option.value;
              return (
                <label
                  key={option.value}
                  className={
                    checked
                      ? "flex cursor-pointer items-start gap-2 rounded-md border border-slate-900 bg-slate-50 px-3 py-2"
                      : "flex cursor-pointer items-start gap-2 rounded-md border border-slate-200 px-3 py-2 hover:bg-slate-50"
                  }
                >
                  <input
                    type="radio"
                    name="ai-intent-section"
                    value={option.value}
                    checked={checked}
                    onChange={() => setSelected(option.value)}
                    className="mt-1"
                  />
                  <span className="space-y-0.5">
                    <span className="block text-sm font-medium">{option.label}</span>
                    <span className="block text-xs text-muted-foreground">{option.description}</span>
                  </span>
                </label>
              );
            })}
          </div>
        </div>

        <DialogFooter>
          <Button type="button" variant="outline" onClick={onCancel}>
            取消
          </Button>
          <Button type="button" onClick={() => onConfirm(selected)}>
            确认并切换
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

interface AiSwitchConflictDialogProps {
  open: boolean;
  currentSection: AiSection | null;
  targetSection: AiSection;
  /** 确认意图/点选后待带入的输入（非空时说明会覆盖并预填） */
  pendingText?: string;
  onKeep: () => void;
  onOverwrite: () => void;
}

/**
 * 切换冲突弹窗：当前功能已有输入/未完成结果/已保存内容时，
 * 询问「保留当前」还是「覆盖并切换」，不静默丢弃用户已有状态。
 */
export function AiSwitchConflictDialog({
  open,
  currentSection,
  targetSection,
  pendingText = "",
  onKeep,
  onOverwrite,
}: AiSwitchConflictDialogProps) {
  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        if (!next) onKeep();
      }}
    >
      <DialogContent className="max-w-lg" aria-label="切换功能确认">
        <DialogHeader>
          <DialogTitle>当前功能还有未完成内容</DialogTitle>
          <DialogDescription>
            {currentSection ? `「${sectionLabel(currentSection)}」` : "当前处理区"}
            里已有输入或未完成的结果。切换到「{sectionLabel(targetSection)}」
            {pendingText ? "并带入新输入，会覆盖这些内容。" : "会放弃这些内容。"}
          </DialogDescription>
        </DialogHeader>
        {pendingText && (
          <div className="rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-700">
            <span className="font-medium">待带入的输入：</span>
            <span className="break-words">
              {pendingText.length > 160 ? `${pendingText.slice(0, 160)}…` : pendingText}
            </span>
          </div>
        )}
        <DialogFooter>
          <Button type="button" variant="outline" onClick={onKeep}>
            保留当前
          </Button>
          <Button type="button" onClick={onOverwrite}>
            覆盖并切换
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
