/**
 * gapPrefillFromInput 纯函数测试（node --experimental-strip-types 可直接运行）。
 * 运行：node --experimental-strip-types src/app/workspace/gap-prefill.test.ts
 */

import assert from "node:assert/strict";
import { gapPrefillFromInput } from "./gap-prefill-helper.ts";

let passed = 0;
function test(name: string, fn: () => void) {
  fn();
  passed += 1;
  console.log(`PASS ${name}`);
}

test("短输入作为 requirement，不填 jdText", () => {
  assert.deepEqual(gapPrefillFromInput("  补充一段项目细节  ", 7), {
    requirement: "补充一段项目细节",
    jdText: "",
    nonce: 7,
  });
});

test("超过 200 字时 requirement 截断到 200，其余作为 jdText", () => {
  const long = "需".repeat(260);
  const result = gapPrefillFromInput(long, 3);
  assert.equal(result.requirement.length, 200);
  assert.equal(result.jdText, long);
  assert.equal(result.nonce, 3);
});

test("恰好 200 字不填 jdText", () => {
  const exact = "需".repeat(200);
  const result = gapPrefillFromInput(exact, 1);
  assert.equal(result.requirement, exact);
  assert.equal(result.jdText, "");
});

test("空输入得到空预填", () => {
  assert.deepEqual(gapPrefillFromInput("   ", 1), { requirement: "", jdText: "", nonce: 1 });
});

console.log(`\n${passed} passed`);
