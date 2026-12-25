import { APIError } from "@/lib/api-client";
import { errorMessage } from "./errors";

/** 档案应用失败时的前端固定中文映射，绝不回显后端英文原文。 */
export function profileApplyErrorMessage(error: unknown): string {
  if (error instanceof APIError) {
    if (error.status === 422) return "档案内容不符合要求，请检查后重试";
    if (error.status === 403) return "无权修改该档案，请检查访问权限";
    if (error.status === 404) return "档案不存在，请刷新页面后重试";
    if (error.status === 401) return "登录状态已失效，请重新登录";
    if (error.status >= 500) return "保存档案失败，请稍后重试";
  }
  if (error instanceof TypeError) return "网络连接失败，请检查网络后重试";
  return errorMessage(error);
}
