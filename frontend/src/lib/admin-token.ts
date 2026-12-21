/**
 * Admin token for the backend's ops face only (change user-auth):
 * /api/config, /api/config/api-key, /api/test-connection.
 * Business /api routes no longer send it — they use the login session (lib/session.ts).
 * Saved once in localStorage by the user; api-client attaches it to ops-face requests.
 */

const STORAGE_KEY = "fluxcv_admin_token";

/** Window event dispatched after the admin token is saved or cleared. */
export const ADMIN_TOKEN_CHANGED_EVENT = "fluxcv:admin-token-changed";

export function getAdminToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    const value = window.localStorage.getItem(STORAGE_KEY)?.trim();
    return value ? value : null;
  } catch {
    return null; // storage blocked (e.g. privacy mode)
  }
}

export function setAdminToken(token: string): void {
  if (typeof window === "undefined") return;
  const value = token.trim();
  try {
    if (value) {
      window.localStorage.setItem(STORAGE_KEY, value);
    } else {
      window.localStorage.removeItem(STORAGE_KEY);
    }
  } catch {
    // storage blocked: the token simply will not persist
  }
}

export function clearAdminToken(): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.removeItem(STORAGE_KEY);
  } catch {
    // nothing to clear
  }
}

/** Header to attach to a protected request: {} when no token is saved. */
export function adminHeaders(): Record<string, string> {
  const token = getAdminToken();
  return token ? { "X-Admin-Token": token } : {};
}
