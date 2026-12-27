/**
 * 统一输入框上限与占位文案纯函数测试（node --experimental-strip-types 可直接运行）。
 * 运行：node --experimental-strip-types src/app/workspace/ai-composer.test.ts
 */

import assert from "node:assert/strict";
import {
  composerMaxChars,
  composerPlaceholder,
  targetMaxChars,
} from "./ai-composer.ts";
import { AI_IMPORT_PREFILL_MAX_CHARS, AI_INPUT_MAX_CHARS } from "./ai-intent.ts";

let passed = 0;
function test(name: string, fn: () => void) {
  fn();
  passed += 1;
  console.log(`PASS ${name}`);
}

test("首页与普通功能上限 10000", () => {
  assert.equal(composerMaxChars(null, "full", "requirement"), AI_INPUT_MAX_CHARS);
  assert.equal(composerMaxChars("jd", "full", "requirement"), AI_INPUT_MAX_CHARS);
  assert.equal(composerMaxChars("draft", "full", "requirement"), AI_INPUT_MAX_CHARS);
});

test("缺口回答阶段上限 2000", () => {
  assert.equal(composerMaxChars("gap", "full", "answer"), 2000);
  assert.equal(composerMaxChars("gap", "full", "requirement"), AI_INPUT_MAX_CHARS);
  assert.equal(composerMaxChars("gap", "full", "done"), AI_INPUT_MAX_CHARS);
});

test("完整简历导入模式上限 100000，单条模式 10000", () => {
  assert.equal(composerMaxChars("import", "full", "requirement"), AI_IMPORT_PREFILL_MAX_CHARS);
  assert.equal(composerMaxChars("import", "single", "requirement"), AI_INPUT_MAX_CHARS);
});

test("点击 Chip 带入目标功能的上限区分完整导入", () => {
  assert.equal(targetMaxChars("import", "full"), AI_IMPORT_PREFILL_MAX_CHARS);
  assert.equal(targetMaxChars("import", "single"), AI_INPUT_MAX_CHARS);
  assert.equal(targetMaxChars("jd", "full"), AI_INPUT_MAX_CHARS);
  assert.equal(targetMaxChars("gap", "full"), AI_INPUT_MAX_CHARS);
});

test("占位文案随功能与阶段变化", () => {
  assert.match(composerPlaceholder(null, "full", "requirement"), /JD/);
  assert.match(composerPlaceholder("jd", "full", "requirement"), /JD/);
  assert.match(composerPlaceholder("gap", "full", "requirement"), /需求/);
  assert.match(composerPlaceholder("gap", "full", "answer"), /回答/);
  assert.match(composerPlaceholder("gap", "full", "done"), /需求/);
  assert.match(composerPlaceholder("import", "full", "requirement"), /简历原文/);
  assert.match(composerPlaceholder("import", "full", "requirement"), /附件/);
  assert.match(composerPlaceholder("import", "single", "requirement"), /经历原文/);
  assert.match(composerPlaceholder("draft", "full", "requirement"), /草稿/);
});

console.log(`\n${passed} passed`);
