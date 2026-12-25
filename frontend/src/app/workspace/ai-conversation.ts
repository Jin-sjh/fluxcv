/**
 * AI 增强对话记录持久化纯函数（变更 ai-enhancement-single-window）。
 *
 * 只写浏览器 localStorage，键 `fluxcv_ai_conversation:<userId>`，不写服务端。
 * 存储不可用 / 坏 JSON / 结构不对 / 超长时静默降级，不抛错。
 * 无 React 依赖，供 ai-panel 与单测复用。
 *
 * 运行：node --experimental-strip-types src/app/workspace/ai-conversation.test.ts
 */

import type { AiSection } from "./ai-intent.ts";

export const AI_CONVERSATION_VERSION = 1;
export const AI_CONVERSATION_MAX_MESSAGES = 50;
export const AI_CONVERSATION_MAX_TEXT = 2000;
export const AI_CONVERSATION_PREFIX = "fluxcv_ai_conversation:";

export type AiConversationKind = "input" | "intent" | "system" | "result";

export interface AiConversationMessage {
  id: string;
  role: "user" | "assistant";
  /** 该消息关联的功能；首页/未识别为 null */
  section: AiSection | null;
  kind: AiConversationKind;
  text: string;
  /** 毫秒时间戳 */
  createdAt: number;
}

export interface AiConversationStore {
  version: number;
  messages: AiConversationMessage[];
}

export interface StorageLike {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  removeItem(key: string): void;
}

function defaultStorage(): StorageLike | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

export function conversationStorageKey(userId: string): string {
  return `${AI_CONVERSATION_PREFIX}${userId}`;
}

function isSection(value: unknown): value is AiSection {
  return value === "jd" || value === "gap" || value === "import" || value === "draft";
}

function isKind(value: unknown): value is AiConversationKind {
  return value === "input" || value === "intent" || value === "system" || value === "result";
}

function sanitizeMessage(raw: unknown): AiConversationMessage | null {
  if (raw === null || typeof raw !== "object") return null;
  const item = raw as Record<string, unknown>;
  if (typeof item.id !== "string" || !item.id) return null;
  if (item.role !== "user" && item.role !== "assistant") return null;
  if (!isKind(item.kind)) return null;
  if (typeof item.text !== "string") return null;
  if (item.section !== null && item.section !== undefined && !isSection(item.section)) {
    return null;
  }
  if (typeof item.createdAt !== "number" || !Number.isFinite(item.createdAt)) return null;
  return {
    id: item.id,
    role: item.role,
    section: item.section === undefined ? null : (item.section as AiSection | null),
    kind: item.kind,
    text: item.text.slice(0, AI_CONVERSATION_MAX_TEXT),
    createdAt: item.createdAt,
  };
}

/** 解析并清洗存储文本；坏 JSON / 结构不对返回空数组。 */
export function parseAiConversation(raw: string | null | undefined): AiConversationMessage[] {
  if (!raw) return [];
  let parsed: unknown;
  try {
    parsed = JSON.parse(raw);
  } catch {
    return [];
  }
  const list =
    parsed !== null && typeof parsed === "object" && Array.isArray((parsed as AiConversationStore).messages)
      ? (parsed as AiConversationStore).messages
      : null;
  if (!list) return [];
  const messages: AiConversationMessage[] = [];
  for (const item of list) {
    const message = sanitizeMessage(item);
    if (message) messages.push(message);
  }
  return capMessages(messages);
}

/** 超过上限丢最旧消息，单条正文截断 2000 字。 */
export function capMessages(messages: ReadonlyArray<AiConversationMessage>): AiConversationMessage[] {
  const capped = messages.slice(-AI_CONVERSATION_MAX_MESSAGES).map((message) => ({
    ...message,
    text: message.text.slice(0, AI_CONVERSATION_MAX_TEXT),
  }));
  return capped;
}

export interface AiConversationStorageOptions {
  storage?: StorageLike | null;
}

export function loadAiConversation(
  userId: string | null | undefined,
  options: AiConversationStorageOptions = {}
): AiConversationMessage[] {
  if (!userId) return [];
  const storage = options.storage === undefined ? defaultStorage() : options.storage;
  if (!storage) return [];
  try {
    return parseAiConversation(storage.getItem(conversationStorageKey(userId)));
  } catch {
    return [];
  }
}

/** 写入成功返回 true；存储不可用、配额满或被禁用时返回 false，不抛错。 */
export function saveAiConversation(
  userId: string | null | undefined,
  messages: ReadonlyArray<AiConversationMessage>,
  options: AiConversationStorageOptions = {}
): boolean {
  if (!userId) return false;
  const storage = options.storage === undefined ? defaultStorage() : options.storage;
  if (!storage) return false;
  const store: AiConversationStore = {
    version: AI_CONVERSATION_VERSION,
    messages: capMessages(messages),
  };
  try {
    storage.setItem(conversationStorageKey(userId), JSON.stringify(store));
    return true;
  } catch {
    return false;
  }
}

export function clearAiConversation(
  userId: string | null | undefined,
  options: AiConversationStorageOptions = {}
): boolean {
  if (!userId) return false;
  const storage = options.storage === undefined ? defaultStorage() : options.storage;
  if (!storage) return false;
  try {
    storage.removeItem(conversationStorageKey(userId));
    return true;
  } catch {
    return false;
  }
}

let sequence = 0;

export function nextMessageId(createdAt: number): string {
  sequence += 1;
  return `msg-${createdAt}-${sequence}`;
}

export function makeMessage(
  role: AiConversationMessage["role"],
  kind: AiConversationKind,
  text: string,
  section: AiSection | null,
  now: number = Date.now()
): AiConversationMessage {
  return {
    id: nextMessageId(now),
    role,
    section,
    kind,
    text: text.slice(0, AI_CONVERSATION_MAX_TEXT),
    createdAt: now,
  };
}

/** 追加一条消息并返回新数组（不超过上限、单条截断）。 */
export function appendMessage(
  messages: ReadonlyArray<AiConversationMessage>,
  message: AiConversationMessage
): AiConversationMessage[] {
  return capMessages([...messages, { ...message, text: message.text.slice(0, AI_CONVERSATION_MAX_TEXT) }]);
}

/** 压成一行摘要，避免长文本撑爆对话区与存储。 */
export function summarizeInput(text: string, maxChars = 80): string {
  const oneLine = text.replace(/\s+/g, " ").trim();
  if (oneLine.length <= maxChars) return oneLine;
  return `${oneLine.slice(0, maxChars)}…`;
}
