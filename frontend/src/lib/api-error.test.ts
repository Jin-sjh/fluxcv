/**
 * API 错误消息单元测试：
 *   node --experimental-strip-types frontend/src/lib/api-error.test.ts
 */

import assert from "node:assert/strict";
import { formatAPIErrorMessage, formatRateLimitMessage } from "./api-error.ts";

let passed = 0;
function test(name: string, fn: () => void): void {
  fn();
  passed += 1;
  console.log(`PASS ${name}`);
}

test("限流消息附带正整数秒等待提示", () => {
  assert.equal(
    formatRateLimitMessage("尝试过于频繁，请稍后再试", 900),
    "尝试过于频繁，请稍后再试（约 900 秒后可重试）"
  );
  assert.equal(
    formatRateLimitMessage("尝试过于频繁，请稍后再试", 1.2),
    "尝试过于频繁，请稍后再试（约 2 秒后可重试）"
  );
});

test("缺少或非法 retry_after 时保留原消息", () => {
  assert.equal(formatRateLimitMessage("尝试过于频繁，请稍后再试", undefined), "尝试过于频繁，请稍后再试");
  assert.equal(formatRateLimitMessage("尝试过于频繁，请稍后再试", 0), "尝试过于频繁，请稍后再试");
  assert.equal(formatRateLimitMessage("尝试过于频繁，请稍后再试", "60"), "尝试过于频繁，请稍后再试");
  assert.equal(formatRateLimitMessage("尝试过于频繁，请稍后再试", Number.NaN), "尝试过于频繁，请稍后再试");
});

test("常规错误消息格式不变", () => {
  assert.equal(formatAPIErrorMessage({ message: "用户名或密码不正确" }, "", 401), "用户名或密码不正确");
  assert.equal(formatAPIErrorMessage({}, "Too Many Requests", 429), "Too Many Requests");
});

console.log(`\n${passed} tests passed`);
