import { APIError } from "@/lib/api-client";

export function errorMessage(error: unknown): string {
  if (error instanceof APIError || error instanceof Error) {
    return error.message || "请求失败";
  }
  return "请求失败";
}
