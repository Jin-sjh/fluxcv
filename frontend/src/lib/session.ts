/**
 * Login session for the backend's business /api routes (change user-auth).
 * Stored in localStorage after register/login; attached as a Bearer token
 * by api-client. Replaces the per-user fluxcv_current_user key (change core-workspace).
 */

const STORAGE_KEY = "fluxcv_session";

/** Window event dispatched at most once per session lifetime when a business request gets 401. */
export const SESSION_EXPIRED_EVENT = "fluxcv:session-expired";

export interface SessionData {
  token: string;
  userId: string;
  username: string;
}

export interface SessionUser {
  userId: string;
  username: string;
}

let expiredEmitted = false;

export function getSession(): SessionData | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed: unknown = JSON.parse(raw);
    if (
      parsed !== null &&
      typeof parsed === "object" &&
      "token" in parsed &&
      "userId" in parsed &&
      "username" in parsed &&
      typeof parsed.token === "string" &&
      parsed.token !== "" &&
      typeof parsed.userId === "string" &&
      parsed.userId !== "" &&
      typeof parsed.username === "string"
    ) {
      return { token: parsed.token, userId: parsed.userId, username: parsed.username };
    }
    return null;
  } catch {
    return null; // corrupt JSON or storage blocked
  }
}

export function setSession(session: SessionData): void {
  if (typeof window === "undefined") return;
  expiredEmitted = false; // a fresh session may legitimately expire again later
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(session));
  } catch {
    // storage blocked: the session simply will not persist
  }
}

export function clearSession(): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.removeItem(STORAGE_KEY);
  } catch {
    // nothing to clear
  }
}

/** userId and username of the saved session, without the token; null when logged out. */
export function getUser(): SessionUser | null {
  const session = getSession();
  return session ? { userId: session.userId, username: session.username } : null;
}

/** Authorization header for a business request: {} when no session is saved. */
export function sessionHeaders(): Record<string, string> {
  const session = getSession();
  return session ? { Authorization: `Bearer ${session.token}` } : {};
}

/**
 * Clear the session and tell SessionGate to redirect to /login.
 * Concurrent 401s dispatch the event only once until the next setSession.
 */
export function notifySessionExpired(): void {
  clearSession();
  if (expiredEmitted) return;
  expiredEmitted = true;
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT));
  }
}
