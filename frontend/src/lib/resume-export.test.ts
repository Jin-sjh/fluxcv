/**
 * 简历导出共享工具单元测试：
 *   node --experimental-strip-types frontend/src/lib/resume-export.test.ts
 */

import assert from "node:assert/strict";
import {
  MAX_CANVAS_HEIGHT,
  TEXT_EXPORT_INFO,
  captureResumePng,
  computePixelRatio,
  exportFilename,
  normalizePngError,
  safeFilename,
} from "./resume-export.ts";

let passed = 0;
function test(name: string, fn: () => void): void {
  fn();
  passed += 1;
  console.log(`PASS ${name}`);
}

test("safeFilename 净化非法文件名字符并保留中文", () => {
  assert.equal(safeFilename('张明/简历:2026*?"<>|', "r1"), "张明_简历_2026______");
});

test("safeFilename 去掉首尾空白", () => {
  assert.equal(safeFilename("  我的简历  ", "r1"), "我的简历");
});

test("safeFilename 净化后为空时回退 resume-<id>", () => {
  assert.equal(safeFilename("   ", "abc123"), "resume-abc123");
  assert.equal(safeFilename("///", "abc123"), "___");
  assert.equal(safeFilename("", "abc123"), "resume-abc123");
});

test("文本导出格式的扩展名与 MIME 正确", () => {
  assert.deepEqual(TEXT_EXPORT_INFO.markup, {
    extension: "md",
    mime: "text/markdown;charset=utf-8",
  });
  assert.deepEqual(TEXT_EXPORT_INFO.text, {
    extension: "txt",
    mime: "text/plain;charset=utf-8",
  });
});

test("exportFilename 组合净化标题与扩展名", () => {
  assert.equal(exportFilename("张明 校招", "r1", "md"), "张明 校招.md");
  assert.equal(exportFilename("a/b", "r1", "txt"), "a_b.txt");
  assert.equal(exportFilename("张明 校招", "r1", "png"), "张明 校招.png");
  assert.equal(exportFilename("", "r9", "png"), "resume-r9.png");
});

test("computePixelRatio 短内容默认 2 倍", () => {
  assert.equal(computePixelRatio(1123), 2);
  assert.equal(computePixelRatio(4000), 2);
  assert.equal(computePixelRatio(5000), 2);
});

test("computePixelRatio 高度超过安全阈值时降为 1 倍", () => {
  assert.equal(MAX_CANVAS_HEIGHT, 16000);
  assert.equal(computePixelRatio(8001), 1);
  assert.equal(computePixelRatio(12000), 1);
  assert.equal(computePixelRatio(30000), 1);
});

test("computePixelRatio 高度未超限但 2 倍画布面积超过上限时降为 1 倍", () => {
  assert.equal(computePixelRatio(6000), 1);
  assert.equal(computePixelRatio(7000), 1);
  assert.equal(computePixelRatio(7000, 16000, 400), 2);
});

test("computePixelRatio 支持自定义阈值并处理非法高度", () => {
  assert.equal(computePixelRatio(600, 1000), 1);
  assert.equal(computePixelRatio(400, 1000), 2);
  assert.equal(computePixelRatio(0), 2);
  assert.equal(computePixelRatio(Number.NaN), 2);
  assert.equal(computePixelRatio(-10), 2);
});

test("normalizePngError 输出统一可读错误", () => {
  assert.equal(normalizePngError(new Error("boom")), "PNG 导出失败，请稍后重试");
  assert.equal(normalizePngError("boom"), "PNG 导出失败，请稍后重试");
  assert.equal(
    normalizePngError(new Error("PNG 导出失败：图片生成超时")),
    "PNG 导出失败：图片生成超时"
  );
});

const pngError = await captureResumePng({} as HTMLElement).then(
  () => null,
  (error: unknown) => error
);
assert.ok(pngError instanceof Error);
assert.match(pngError.message, /^PNG 导出失败/);
console.log("PASS captureResumePng 失败时返回归一的可读错误");
passed += 1;

console.log(`\n${passed} tests passed`);
