import { APIError } from "@/lib/api-client";
import type { SuggestionFailureReason } from "@/types";
import { errorMessage } from "./errors";

export const IMPORT_INPUT_INVALID_MESSAGE = "输入不符合要求，请检查后重试";
export const SUGGESTION_INTERRUPTED_MESSAGE = "建议分析已中断，请重试";
export const SUGGESTION_FAILED_MESSAGE = "建议分析失败，请稍后重试";
export const INSUFFICIENT_CREDITS_MESSAGE = "积分不足，请联系管理员调整后再试";

const LLM_FAILURE_MESSAGES: Record<SuggestionFailureReason, string> = {
  not_configured: "服务端尚未配置模型密钥（FLUXCV_API_KEY），请配置后重试",
  timeout: "AI 服务响应超时，请稍后重试",
  upstream_error: "AI 服务调用失败，请稍后重试",
  invalid_output: "AI 返回内容格式无效，请调整输入后重试",
  insufficient_credits: INSUFFICIENT_CREDITS_MESSAGE,
};

export function fixedLlmReasonMessage(reason: unknown): string {
  if (
    typeof reason === "string" &&
    Object.prototype.hasOwnProperty.call(LLM_FAILURE_MESSAGES, reason)
  ) {
    return LLM_FAILURE_MESSAGES[reason as SuggestionFailureReason];
  }
  return LLM_FAILURE_MESSAGES.upstream_error;
}

export function suggestionTaskErrorMessage(error: unknown): string {
  if (
    error instanceof APIError &&
    error.status === 402 &&
    error.code === "INSUFFICIENT_CREDITS"
  ) {
    return INSUFFICIENT_CREDITS_MESSAGE;
  }
  if (
    error instanceof APIError &&
    (error.status === 404 || error.code === "SUGGESTION_TASK_NOT_FOUND")
  ) {
    return SUGGESTION_INTERRUPTED_MESSAGE;
  }
  return SUGGESTION_FAILED_MESSAGE;
}

function fixedLlmError(error: APIError): string | null {
  if (error.status === 402 && error.code === "INSUFFICIENT_CREDITS") {
    return INSUFFICIENT_CREDITS_MESSAGE;
  }
  if (error.status === 422) {
    return IMPORT_INPUT_INVALID_MESSAGE;
  }
  if (error.status === 503 && error.code === "LLM_NOT_CONFIGURED") {
    return fixedLlmReasonMessage("not_configured");
  }
  if (error.status === 502 && error.code === "LLM_FAILED") {
    return fixedLlmReasonMessage(error.details?.reason);
  }
  return null;
}

export function aiErrorMessage(error: unknown): string {
  if (error instanceof APIError) {
    const fixed = fixedLlmError(error);
    if (fixed) return fixed;
  }
  return errorMessage(error);
}
