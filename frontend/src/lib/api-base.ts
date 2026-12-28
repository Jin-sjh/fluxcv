/**
 * Resolve the backend base address from NEXT_PUBLIC_API_URL (change prod-foundation).
 *
 * - undefined (variable not set at build time) -> local development default.
 * - "" (explicit empty string) -> same-origin relative paths (production container behind Caddy).
 * - any other value -> that absolute base without trailing slashes.
 */
export const DEFAULT_API_BASE = "http://localhost:8000";

export function resolveApiBase(configured: string | undefined): string {
  if (configured === undefined) return DEFAULT_API_BASE;
  return configured.replace(/\/+$/, "");
}
