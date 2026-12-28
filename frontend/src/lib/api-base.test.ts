/**
 * API 基地址解析单元测试：
 *   node --experimental-strip-types frontend/src/lib/api-base.test.ts
 */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { DEFAULT_API_BASE, resolveApiBase } from "./api-base.ts";

let passed = 0;
function test(name: string, fn: () => void): void {
  fn();
  passed += 1;
  console.log(`PASS ${name}`);
}

test("未设置变量时回退本地默认地址", () => {
  assert.equal(resolveApiBase(undefined), "http://localhost:8000");
  assert.equal(DEFAULT_API_BASE, "http://localhost:8000");
});

test("显式空字符串解析为空基地址（同源相对路径）", () => {
  assert.equal(resolveApiBase(""), "");
});

test("非空地址去掉末尾多余的斜杠", () => {
  assert.equal(resolveApiBase("https://api.example.com"), "https://api.example.com");
  assert.equal(resolveApiBase("https://api.example.com/"), "https://api.example.com");
  assert.equal(resolveApiBase("https://api.example.com///"), "https://api.example.com");
  assert.equal(resolveApiBase("http://localhost:8000"), "http://localhost:8000");
});

test("同源基地址与路径拼接保持根相对路径", () => {
  const base = resolveApiBase("");
  assert.equal(`${base}/api/auth/login`, "/api/auth/login");
  assert.equal(`${base}/api/health`, "/api/health");
  assert.equal(`${base}/uploads/logo.png`, "/uploads/logo.png");
});

test("api-client 只读取 NEXT_PUBLIC_API_URL，不读取旧变量", () => {
  const source = readFileSync(new URL("./api-client.ts", import.meta.url), "utf8");
  assert.match(source, /resolveApiBase\(process\.env\.NEXT_PUBLIC_API_URL\)/);
  assert.equal(source.includes("NEXT_PUBLIC_API_BASE_URL"), false);
});

console.log(`\n${passed} tests passed`);
