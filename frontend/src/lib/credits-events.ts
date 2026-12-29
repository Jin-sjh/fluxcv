/**
 * Window event notified after a billable AI call changes credits or returns
 * 402 INSUFFICIENT_CREDITS, and when a suggestion task reaches a terminal state.
 * The balance component listens and refreshes without polling.
 */
export const CREDITS_CHANGED_EVENT = "fluxcv:credits-changed";

export function notifyCreditsChanged(): void {
  if (typeof window === "undefined") return;
  window.dispatchEvent(new Event(CREDITS_CHANGED_EVENT));
}
