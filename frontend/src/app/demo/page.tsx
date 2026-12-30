"use client";

import { useCallback, useEffect, useState } from "react";
import { SessionGate } from "@/components/session-gate";
import { DemoGuide } from "./demo-guide";
import { DemoStage } from "./demo-stage";
import {
  DEMO_COMPLETE_INDEX,
  DEMO_TOTAL_STEPS,
  demoStepAt,
  deriveDemoView,
  nextStepIndex,
  prevStepIndex,
} from "./demo-steps";

/**
 * 独立演示页 `/demo`：只保存 stepIndex 与提示文本，全部预置内容由
 * deriveDemoView(stepIndex) 确定性派生；不导入 apiClient，不调用真实 AI、
 * 不读写真实账号数据、不写浏览器存储、不调用打印或真实下载。
 */
function DemoContent() {
  const [stepIndex, setStepIndex] = useState(0);
  const [hint, setHint] = useState<string | null>(null);
  const view = deriveDemoView(stepIndex);
  const step = demoStepAt(view.stepIndex);
  const complete = view.stepIndex >= DEMO_COMPLETE_INDEX;

  useEffect(() => {
    const selector = complete ? "[data-demo-complete]" : '[data-demo-active="true"]';
    const target = document.querySelector(selector);
    if (target instanceof HTMLElement) {
      target.scrollIntoView({ block: "nearest", inline: "nearest", behavior: "auto" });
    }
  }, [complete, view.stepIndex]);

  const handleAdvance = useCallback(() => {
    setHint(null);
    setStepIndex((current) => nextStepIndex(current));
  }, []);

  const handleWrongClick = useCallback(() => {
    const current = demoStepAt(stepIndex);
    if (current) setHint(current.hintName);
  }, [stepIndex]);

  const handlePrev = useCallback(() => {
    setHint(null);
    setStepIndex((current) => prevStepIndex(current));
  }, []);

  const handleRestart = useCallback(() => {
    setHint(null);
    setStepIndex(0);
  }, []);

  return (
    <main className="min-h-screen bg-canvas">
      <div className="mx-auto w-full max-w-[1680px] px-3 py-4 sm:px-4 lg:grid lg:grid-cols-[300px_minmax(0,1fr)] lg:items-start lg:gap-4">
        <div className="mb-4 min-w-0 lg:mb-0">
          <DemoGuide
            stepIndex={view.stepIndex}
            totalSteps={DEMO_TOTAL_STEPS}
            step={step}
            hint={hint}
            onPrev={handlePrev}
            onRestart={handleRestart}
          />
        </div>
        <div className="min-w-0">
          <DemoStage
            stepIndex={view.stepIndex}
            view={view}
            onAdvance={handleAdvance}
            onWrongClick={handleWrongClick}
          />
        </div>
      </div>
    </main>
  );
}

export default function DemoPage() {
  return (
    <SessionGate>
      <DemoContent />
    </SessionGate>
  );
}
