function formatValidationItem(item: unknown): string | null {
  if (item === null || typeof item !== "object" || Array.isArray(item)) return null;
  const { msg, loc } = item as { msg?: unknown; loc?: unknown };
  if (typeof msg !== "string" || msg.trim().length === 0) return null;
  const text = msg.trim();
  if (!Array.isArray(loc)) return text;
  const prefix = loc
    .filter((part): part is string | number => typeof part === "string" || typeof part === "number")
    .map(String)
    .join(".");
  return prefix.length > 0 ? `${prefix}: ${text}` : text;
}

/** Surface the server's retry hint on 429 responses (change prod-foundation). */
export function formatRateLimitMessage(message: string, retryAfter: unknown): string {
  if (typeof retryAfter === "number" && Number.isFinite(retryAfter) && retryAfter > 0) {
    return `${message}（约 ${Math.ceil(retryAfter)} 秒后可重试）`;
  }
  return message;
}

export function formatAPIErrorMessage(body: unknown, statusText: string, status: number): string {
  const record =
    body !== null && typeof body === "object" && !Array.isArray(body)
      ? (body as { message?: unknown; detail?: unknown })
      : null;
  if (record) {
    if (typeof record.message === "string" && record.message.length > 0) return record.message;
    if (typeof record.detail === "string" && record.detail.length > 0) return record.detail;
    if (Array.isArray(record.detail)) {
      const messages = record.detail
        .map(formatValidationItem)
        .filter((item): item is string => item !== null);
      return messages.length > 0 ? messages.join("；") : "请求参数不合法";
    }
  }
  if (statusText.length > 0) return statusText;
  return `HTTP ${status}`;
}
