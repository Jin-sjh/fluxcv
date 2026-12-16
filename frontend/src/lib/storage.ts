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
