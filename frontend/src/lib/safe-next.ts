/**
 * 登录/注册页 `?next=` 校验：只接受同站绝对路径，防止跳转外站。
 * 反斜杠与控制字符会被浏览器按 `/` 解析成协议相对 URL（如 `/\evil.com`），必须拒绝。
 */
const FALLBACK = "/resumes";
const VALIDATION_BASE = "https://fluxcv.invalid";

export function safeNext(raw: string | null): string {
  if (raw === null || !raw.startsWith("/") || raw.startsWith("//")) return FALLBACK;
  if (/[\\\u0000-\u001f\u007f]/.test(raw)) return FALLBACK;
  try {
    const decoded = decodeURIComponent(raw);
    if (decoded.startsWith("//") || /[\\\u0000-\u001f\u007f]/.test(decoded)) return FALLBACK;
    const url = new URL(raw, VALIDATION_BASE);
    if (url.origin !== VALIDATION_BASE) return FALLBACK;
  } catch {
    return FALLBACK;
  }
  return raw;
}
