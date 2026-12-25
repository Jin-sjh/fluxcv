/**
 * 缺口补点统一输入预填映射（变更 ai-enhancement-single-window）。
 * 从 gap-fill-panel 抽出的纯函数，供面板与单测复用（不依赖 React / 组件库）。
 */

export const GAP_MAX_REQUIREMENT = 200;

export interface GapPrefillShape {
  requirement: string;
  jdText: string;
  nonce: number;
}

/** 来自 AI 增强主窗口统一输入框的缺口预填：超过 200 字时截断需求并把全文作为可选 JD。 */
export function gapPrefillFromInput(text: string, nonce: number): GapPrefillShape {
  const trimmed = text.trim();
  return {
    requirement: trimmed.slice(0, GAP_MAX_REQUIREMENT),
    jdText: trimmed.length > GAP_MAX_REQUIREMENT ? trimmed : "",
    nonce,
  };
}
