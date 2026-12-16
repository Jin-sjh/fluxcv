import { APIError } from "@/lib/api-client";
import { errorMessage } from "./errors";

function fixedLlmError(error: APIError): string | null {
  if (error.status === 422) {
    return "输入不符合要求，请检查后重试";
  }
  if (error.status === 503 && error.code === "LLM_NOT_CONFIGURED") {
    return "服务端尚未配置模型密钥（FLUXCV_API_KEY），请配置后重试";
  }
  if (error.status === 502 && error.code === "LLM_FAILED") {
    const reason = error.details?.reason;
    if (reason === "timeout") return "AI 服务响应超时，请稍后重试";
    if (reason === "upstream_error") return "AI 服务调用失败，请稍后重试";
    if (reason === "invalid_output") return "AI 返回内容格式无效，请调整输入后重试";
    return "AI 服务调用失败，请稍后重试";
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
