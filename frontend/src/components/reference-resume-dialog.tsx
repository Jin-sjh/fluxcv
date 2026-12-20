"use client";

import { useEffect, useState } from "react";
import { Check, Copy, FilePlus2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { DEFAULT_RESUME_STYLE, ResumePreview } from "@/components/resume-preview";
import { REFERENCE_RESUME_SOURCE } from "@/lib/reference-resume";
import { parseResumeSource } from "@/lib/resume-source";

const REFERENCE_DOCUMENT = parseResumeSource(REFERENCE_RESUME_SOURCE);

interface ReferenceResumeDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  readOnly: boolean;
  onApply: () => void;
}

type CopyState = "idle" | "copied" | "error";

export function ReferenceResumeDialog({
  open,
  onOpenChange,
  readOnly,
  onApply,
}: ReferenceResumeDialogProps) {
  const [copyState, setCopyState] = useState<CopyState>("idle");

  useEffect(() => {
    if (open) setCopyState("idle");
  }, [open]);

  const handleCopy = async () => {
    try {
      if (!navigator.clipboard?.writeText) {
        throw new Error("Clipboard API unavailable");
      }
      await navigator.clipboard.writeText(REFERENCE_RESUME_SOURCE);
      setCopyState("copied");
    } catch {
      setCopyState("error");
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="flex max-h-[92vh] w-[calc(100vw-2rem)] max-w-[1240px] flex-col gap-0 overflow-hidden p-0">
        <DialogHeader className="shrink-0 border-b border-slate-200 px-5 py-4 pr-12 text-left">
          <DialogTitle className="text-base">参考案例</DialogTitle>
          <DialogDescription className="text-xs">
            一份覆盖基本信息和常见模块的示例简历，可查看源码、复制，或载入到当前草稿后继续修改。
          </DialogDescription>
        </DialogHeader>

        <div className="grid min-h-0 flex-1 grid-cols-1 overflow-y-auto lg:grid-cols-[minmax(0,340px)_minmax(0,1fr)] lg:overflow-hidden">
          <section
            aria-label="参考案例源码"
            className="flex min-h-0 min-w-0 flex-col border-b border-slate-200 lg:border-b-0 lg:border-r"
          >
            <div className="flex shrink-0 items-center justify-between gap-2 px-4 py-2.5">
              <h3 className="text-xs font-semibold text-slate-700">源码</h3>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void handleCopy()}
                className="h-7 gap-1.5 px-2 text-xs"
              >
                {copyState === "copied" ? (
                  <Check className="h-3.5 w-3.5" aria-hidden />
                ) : (
                  <Copy className="h-3.5 w-3.5" aria-hidden />
                )}
                {copyState === "copied" ? "已复制" : "复制源码"}
              </Button>
            </div>
            {copyState === "error" && (
              <p role="alert" className="px-4 pb-2 text-xs text-red-600">
                复制失败，请手动选择源码复制。
              </p>
            )}
            <pre
              tabIndex={0}
              aria-label="参考案例源码文本"
              className="min-h-0 max-h-[45vh] flex-1 overflow-auto whitespace-pre-wrap break-words border-t border-slate-100 bg-[#f5f6f8] px-4 py-3 font-mono text-xs leading-6 text-slate-800 focus:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-[#2563EB] lg:max-h-none"
            >
              {REFERENCE_RESUME_SOURCE}
            </pre>
          </section>

          <section
            aria-label="参考案例预览"
            className="min-h-0 min-w-0 overflow-auto bg-[#e9ecf2] p-4"
          >
            <ResumePreview document={REFERENCE_DOCUMENT} styleSettings={DEFAULT_RESUME_STYLE} />
          </section>
        </div>

        <div className="flex shrink-0 flex-col gap-2 border-t border-slate-200 bg-white px-5 py-3 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-xs text-slate-500">
            {readOnly
              ? "当前简历只读，仅可查看和复制参考案例。"
              : "载入后会替换当前草稿源码，不会自动保存。"}
          </p>
          <div className="flex shrink-0 items-center justify-end gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => onOpenChange(false)}
              className="h-8 text-xs"
            >
              关闭
            </Button>
            <Button
              type="button"
              size="sm"
              disabled={readOnly}
              onClick={onApply}
              className="h-8 gap-1.5 bg-[#3b66f5] text-xs text-white hover:bg-[#2c55e0]"
            >
              <FilePlus2 className="h-3.5 w-3.5" aria-hidden />
              载入到当前草稿
            </Button>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}
