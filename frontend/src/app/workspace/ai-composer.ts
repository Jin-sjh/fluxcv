/**
 * AI 增强统一输入框的上下文上限与占位文案（纯函数，便于单测）。
 * 规则见 workspace-ai「统一输入上下文路由与只读处理区」。
 */

import {
  AI_IMPORT_PREFILL_MAX_CHARS,
  AI_INPUT_MAX_CHARS,
  type AiSection,
} from "./ai-intent.ts";

export type GapPhase = "requirement" | "answer" | "done";
export type ImportMode = "full" | "single";

export const GAP_ANSWER_MAX_CHARS = 2000;

/** 当前功能与阶段下统一输入框允许的最大字数。 */
export function composerMaxChars(
  section: AiSection | null,
  importMode: ImportMode,
  gapPhase: GapPhase
): number {
  if (section === "gap" && gapPhase === "answer") return GAP_ANSWER_MAX_CHARS;
  if (section === "import" && importMode === "full") return AI_IMPORT_PREFILL_MAX_CHARS;
  return AI_INPUT_MAX_CHARS;
}

/** 从统一输入框或快捷按钮带入某功能时该功能允许的最大字数。 */
export function targetMaxChars(target: AiSection, importMode: ImportMode): number {
  if (target === "import" && importMode === "full") return AI_IMPORT_PREFILL_MAX_CHARS;
  return AI_INPUT_MAX_CHARS;
}

/** 统一输入框占位文案，随当前功能与阶段变化。 */
export function composerPlaceholder(
  section: AiSection | null,
  importMode: ImportMode,
  gapPhase: GapPhase
): string {
  if (section === null) return "粘贴 JD 或简历原文，或描述你想做什么…";
  if (section === "jd") return "粘贴或更新岗位 JD，发送后自动重新匹配选点…";
  if (section === "gap") {
    if (gapPhase === "answer") return "输入你的回答（最多 2000 字）并发送…";
    if (gapPhase === "done") return "输入新的需求可开始下一轮追问（最多 200 字）…";
    return "输入要补充的经历需求（最多 200 字，超出部分会作为可选 JD）…";
  }
  if (section === "import") {
    return importMode === "single"
      ? "粘贴一段经历原文（最多 10000 字）并发送…"
      : "粘贴简历原文（最多 100000 字）或点击回形针添加附件，发送后点击「保存原文并抽取经历」…";
  }
  return "草稿审阅无需输入，可在右侧直接编辑和确认；输入新需求可切换其他功能。";
}
