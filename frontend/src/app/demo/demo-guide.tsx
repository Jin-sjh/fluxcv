"use client";

import Link from "next/link";
import { ChevronLeft, RotateCcw, XCircle } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { DemoStep } from "./demo-steps";

interface DemoGuideProps {
  stepIndex: number;
  totalSteps: number;
  step: DemoStep | null;
  hint: string | null;
  onPrev: () => void;
  onRestart: () => void;
}

/**
 * 演示引导面板：始终可用（桌面左侧固定、窄屏上方引导卡），
 * 不随舞台模态框被遮挡；进度、说明与错误点击提示通过 aria-live 播报。
 */
export function DemoGuide({
  stepIndex,
  totalSteps,
  step,
  hint,
  onPrev,
  onRestart,
}: DemoGuideProps) {
  const complete = step === null;

  return (
    <aside
      aria-label="演示引导"
      data-demo-guide
      className="relative z-[70] min-w-0 rounded-xl border border-hairline bg-elevated p-4 shadow-level-1 lg:sticky lg:top-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Badge variant="secondary" className="gap-1.5">
          <span className="inline-block h-1.5 w-1.5 rounded-full bg-link" aria-hidden />
          演示模式
        </Badge>
        <span
          data-demo-progress
          role="status"
          aria-live="polite"
          className="text-xs font-medium text-slate-600"
        >
          {complete ? `演示完成，共 ${totalSteps} 步` : `第 ${stepIndex + 1} / ${totalSteps} 步`}
        </span>
      </div>

      <div aria-live="polite" data-demo-instruction className="mt-3 space-y-2">
        {complete ? (
          <>
            <h1 className="text-base font-semibold text-ink">演示完成</h1>
            <p className="text-sm text-body">已完成全部 {totalSteps} 步流程体验，可查看右侧全流程摘要。</p>
          </>
        ) : step ? (
          <>
            <h1 className="text-base font-semibold text-ink">{step.title}</h1>
            <p className="text-sm text-body">{step.instruction}</p>
          </>
        ) : null}
        {hint && (
          <p
            data-demo-hint
            className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-800"
          >
            请点击高亮的「{hint}」继续
          </p>
        )}
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-2">
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={onPrev}
          disabled={stepIndex === 0}
          className="h-8 gap-1"
        >
          <ChevronLeft className="h-4 w-4" aria-hidden />
          上一步
        </Button>
        <Button type="button" variant="outline" size="sm" onClick={onRestart} className="h-8 gap-1">
          <RotateCcw className="h-4 w-4" aria-hidden />
          重新开始
        </Button>
        <Button asChild variant="ghost" size="sm" className="h-8 gap-1">
          <Link href="/resumes">
            <XCircle className="h-4 w-4" aria-hidden />
            退出演示
          </Link>
        </Button>
      </div>

      <p className="mt-3 text-xs text-muted-foreground">
        演示使用预置只读数据，不调用真实 AI、不扣积分、不写入真实账号数据；刷新页面将回到第 1 步。
      </p>
    </aside>
  );
}
