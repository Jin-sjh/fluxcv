const CURRENT_USER_KEY = "fluxcv_current_user";

function hasStorage(): boolean {
  return typeof window !== "undefined" && typeof window.localStorage !== "undefined";
}

export function getCurrentUserId(): string | null {
  return hasStorage() ? window.localStorage.getItem(CURRENT_USER_KEY) : null;
}

export function setCurrentUserId(userId: string): void {
  if (hasStorage()) window.localStorage.setItem(CURRENT_USER_KEY, userId);
}

export function ensureCurrentUserId(): string {
  const existing = getCurrentUserId();
  if (existing) return existing;
  const generated = `user_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
  setCurrentUserId(generated);
  return generated;
}
