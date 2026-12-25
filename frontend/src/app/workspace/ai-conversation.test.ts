/**
 * AI 增强对话记录持久化纯函数测试（node --experimental-strip-types 可直接运行）。
 * 运行：node --experimental-strip-types src/app/workspace/ai-conversation.test.ts
 */

import assert from "node:assert/strict";
import {
  AI_CONVERSATION_MAX_MESSAGES,
  AI_CONVERSATION_MAX_TEXT,
  appendMessage,
  capMessages,
  clearAiConversation,
  conversationStorageKey,
  loadAiConversation,
  makeMessage,
  parseAiConversation,
  saveAiConversation,
  summarizeInput,
  type AiConversationMessage,
  type StorageLike,
} from "./ai-conversation.ts";

let passed = 0;
function test(name: string, fn: () => void) {
  fn();
  passed += 1;
  console.log(`PASS ${name}`);
}

function memoryStorage(): StorageLike & { data: Map<string, string> } {
  const data = new Map<string, string>();
  return {
    data,
    getItem: (key) => data.get(key) ?? null,
    setItem: (key, value) => {
      data.set(key, value);
    },
    removeItem: (key) => {
      data.delete(key);
    },
  };
}

function msg(overrides: Partial<AiConversationMessage> = {}): AiConversationMessage {
  return {
    id: "m1",
    role: "user",
    section: null,
    kind: "input",
    text: "这是一段 JD",
    createdAt: 1_700_000_000_000,
    ...overrides,
  };
}

test("键按 userId 隔离", () => {
  const storage = memoryStorage();
  saveAiConversation("u1", [msg({ id: "a", text: "user1 的消息" })], { storage });
  saveAiConversation("u2", [msg({ id: "b", text: "user2 的消息" })], { storage });
  assert.ok(storage.data.has(conversationStorageKey("u1")));
  assert.ok(storage.data.has(conversationStorageKey("u2")));
  assert.equal(loadAiConversation("u1", { storage })[0].text, "user1 的消息");
  assert.equal(loadAiConversation("u2", { storage })[0].text, "user2 的消息");
  assert.deepEqual(loadAiConversation("u3", { storage }), []);
});

test("空 userId 不读不写", () => {
  const storage = memoryStorage();
  assert.equal(saveAiConversation("", [msg()], { storage }), false);
  assert.equal(saveAiConversation(null, [msg()], { storage }), false);
  assert.deepEqual(loadAiConversation(null, { storage }), []);
  assert.equal(storage.data.size, 0);
});

test("读写往返保留字段", () => {
  const storage = memoryStorage();
  const input = msg({ id: "m1", role: "user", kind: "input", section: "jd", text: "帮我解析 JD" });
  const reply = msg({
    id: "m2",
    role: "assistant",
    kind: "intent",
    section: "jd",
    text: "已切换到 JD 匹配选点",
    createdAt: 1_700_000_000_100,
  });
  assert.equal(saveAiConversation("u1", [input, reply], { storage }), true);
  assert.deepEqual(loadAiConversation("u1", { storage }), [input, reply]);
});

test("坏 JSON 容错为空数组", () => {
  const storage = memoryStorage();
  storage.data.set(conversationStorageKey("u1"), "{not json");
  assert.deepEqual(loadAiConversation("u1", { storage }), []);
});

test("错误结构容错：缺 messages 或非法项被丢弃", () => {
  const storage = memoryStorage();
  storage.data.set(conversationStorageKey("u1"), JSON.stringify({ version: 1 }));
  assert.deepEqual(loadAiConversation("u1", { storage }), []);
  storage.data.set(
    conversationStorageKey("u1"),
    JSON.stringify({
      version: 1,
      messages: [
        msg({ id: "ok" }),
        null,
        { id: "missing-fields" },
        msg({ id: "bad-role", role: "robot" as AiConversationMessage["role"] }),
        msg({ id: "bad-section", section: "unknown" as AiConversationMessage["section"] }),
        msg({ id: "bad-kind", kind: "other" as AiConversationMessage["kind"] }),
      ],
    })
  );
  const loaded = loadAiConversation("u1", { storage });
  assert.deepEqual(loaded.map((item) => item.id), ["ok"]);
});

test("超过上限丢最旧消息", () => {
  const messages: AiConversationMessage[] = [];
  for (let i = 0; i < AI_CONVERSATION_MAX_MESSAGES + 5; i += 1) {
    messages.push(msg({ id: `m-${i}`, text: `第 ${i} 条` }));
  }
  const capped = capMessages(messages);
  assert.equal(capped.length, AI_CONVERSATION_MAX_MESSAGES);
  assert.equal(capped[0].id, "m-5");
  assert.equal(capped[capped.length - 1].id, `m-${AI_CONVERSATION_MAX_MESSAGES + 4}`);
});

test("单条正文超长截断到上限", () => {
  const long = "长".repeat(AI_CONVERSATION_MAX_TEXT + 50);
  const stored = appendMessage([], msg({ id: "long", text: long }));
  assert.equal(stored.length, 1);
  assert.equal(stored[0].text.length, AI_CONVERSATION_MAX_TEXT);
  assert.equal(parseAiConversation(JSON.stringify({ version: 1, messages: [msg({ text: long })] }))[0].text.length, AI_CONVERSATION_MAX_TEXT);
});

test("清空只清当前用户的键", () => {
  const storage = memoryStorage();
  saveAiConversation("u1", [msg({ id: "a" })], { storage });
  saveAiConversation("u2", [msg({ id: "b" })], { storage });
  assert.equal(clearAiConversation("u1", { storage }), true);
  assert.deepEqual(loadAiConversation("u1", { storage }), []);
  assert.equal(loadAiConversation("u2", { storage }).length, 1);
});

test("存储不可用/抛错时静默降级", () => {
  const broken: StorageLike = {
    getItem: () => {
      throw new Error("disabled");
    },
    setItem: () => {
      throw new Error("quota");
    },
    removeItem: () => {
      throw new Error("disabled");
    },
  };
  assert.deepEqual(loadAiConversation("u1", { storage: broken }), []);
  assert.equal(saveAiConversation("u1", [msg()], { storage: broken }), false);
  assert.equal(clearAiConversation("u1", { storage: broken }), false);
  assert.deepEqual(loadAiConversation("u1", { storage: null }), []);
});

test("makeMessage 生成唯一 id 并截断正文", () => {
  const a = makeMessage("user", "input", "x".repeat(AI_CONVERSATION_MAX_TEXT + 10), null, 100);
  const b = makeMessage("assistant", "intent", "已切换", "jd", 100);
  assert.notEqual(a.id, b.id);
  assert.equal(a.text.length, AI_CONVERSATION_MAX_TEXT);
  assert.equal(b.section, "jd");
});

test("summarizeInput 压成一行并截断", () => {
  assert.equal(summarizeInput("  第一行\n第二行\t内容  "), "第一行 第二行 内容");
  const short = summarizeInput("1234567890", 4);
  assert.equal(short, "1234…");
});

console.log(`\n${passed} passed`);
