/**
 * 登录/注册 ?next= 校验单元测试：
 *   node --experimental-strip-types frontend/src/lib/safe-next.test.ts
 */

import assert from "node:assert/strict";
import { safeNext } from "./safe-next.ts";

let passed = 0;
function test(name: string, fn: () => void): void {
  fn();
  passed += 1;
  console.log(`PASS ${name}`);
}

test("缺少 next 时回退用户中心", () => {
  assert.equal(safeNext(null), "/resumes");
  assert.equal(safeNext(""), "/resumes");
});

test("同站绝对路径与带查询的深链保持原样", () => {
  assert.equal(safeNext("/demo"), "/demo");
  assert.equal(safeNext("/resumes"), "/resumes");
  assert.equal(safeNext("/workspace?resume_id=abc"), "/workspace?resume_id=abc");
});

test("协议相对与外部 URL 回退用户中心", () => {
  assert.equal(safeNext("//evil.com"), "/resumes");
  assert.equal(safeNext("https://evil.com"), "/resumes");
  assert.equal(safeNext("http://evil.com/resumes"), "/resumes");
  assert.equal(safeNext("javascript:alert(1)"), "/resumes");
});

test("反斜杠与编码后的控制字符不能绕过校验", () => {
  assert.equal(safeNext("/\\evil.com"), "/resumes");
  assert.equal(safeNext("/%5Cevil.com"), "/resumes");
  assert.equal(safeNext("/\\/evil.com"), "/resumes");
  assert.equal(safeNext("/\t/evil.com"), "/resumes");
  assert.equal(safeNext("/\n/evil.com"), "/resumes");
  assert.equal(safeNext("/\r\n//evil.com"), "/resumes");
});

console.log(`\n${passed} tests passed`);
