/**
 * 纯文本→源码转换纯函数测试（node --experimental-strip-types 可直接运行）。
 * 运行：node --experimental-strip-types frontend/src/lib/plain-text-to-source.test.ts
 */

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { convertPlainTextToResumeSource } from "./plain-text-to-source.ts";
import { DEFAULT_MODULE_TITLES, parseResumeSource, serializeResumeDocument } from "./resume-source.ts";

let passed = 0;
function test(name: string, fn: () => void) {
  fn();
  passed += 1;
  console.log(`PASS ${name}`);
}

function stripWhitespace(text: string): string {
  return text.replace(/\s+/g, "");
}

const BULLET_PREFIX_RE = /^(·|•|▪|◦|●|○|\*|-|—|\d+[.)、])\s*/m;

test("源码格式与空文本原样返回", () => {
  const source = "@[name](姓名: 张明)\n\n::education\n@[school](南京大学)\n- GPA：3.8\n";
  assert.equal(convertPlainTextToResumeSource(source), source);
  assert.equal(convertPlainTextToResumeSource(""), "");
  assert.equal(convertPlainTextToResumeSource("   \n  "), "   \n  ");
  assert.equal(convertPlainTextToResumeSource("# 算法工程师\n\n简介\n"), "# 算法工程师\n\n简介\n");
});

test("NFKC 归一化与错位基本信息归位", () => {
  const raw = [
    "教育经历",
    "南京⼤学 · 地球探测与信息技术 · 硕⼠ 2024.09 - 2027.06",
    "孙建昊",
    "年龄： 23 15166516373 jianhaosun@smail.nju.edu.cn",
    "政治⾯貌：中共预备党员 籍贯：⼭东聊城 微信：jinjianhaosun",
  ].join("\n");
  const out = convertPlainTextToResumeSource(raw);
  assert.match(out, /^@\[name\]\(姓名: 孙建昊\)/);
  assert.match(out, /@\[phone\]\(电话: 15166516373\)/);
  assert.match(out, /@\[email\]\(邮箱: jianhaosun@smail\.nju\.edu\.cn\)/);
  assert.match(out, /@\[age\]\(年龄: 23\)/);
  assert.match(out, /@\[political_status\]\(政治面貌: 中共预备党员\)/);
  assert.match(out, /@\[native_place\]\(籍贯: 山东聊城\)/);
  assert.match(out, /::education/);
  assert.match(out, /@\[school\]\(南京大学\) @\[major\]\(地球探测与信息技术\) @\[degree\]\(硕士\) @\[time\]\(2024\.09 - 2027\.06\)/);
  const doc = parseResumeSource(out);
  assert.equal(doc.basicFields.length >= 6, true);
  assert.equal(doc.sections.length, 1);
  assert.equal(doc.sections[0].key, "education");
  assert.equal(doc.sections[0].entries[0].fields.find((f) => f.key === "school")?.value, "南京大学");
});

test("中文模块标题与项目/实践抬头拆字段，要点转 - ", () => {
  const raw = [
    "项目经历",
    "CurveSaliencyFormer ⾼光谱岩性智能识别模型 2025.06 - 2026.09",
    "南京⼤学硕⼠学位论⽂研究课题",
    "⾼光谱遥感 · 岩性识别 · 深度学习 · transformer · GF-5",
    "· 数据构建与岩性识别： 基于花⽜⼭矿集区 GF-5 ⾼光谱影像",
    "实践经历",
    "南京⼤学 地球科学与⼯程学院研究⽣会 · ⽂联部⼲事 2024.09 - 2025.09",
    "· 参与筹办七院联谊活动",
  ].join("\n");
  const out = convertPlainTextToResumeSource(raw);
  const doc = parseResumeSource(out);
  assert.equal(doc.sections.length, 2);
  assert.equal(doc.sections[0].key, "project_experience");
  assert.equal(doc.sections[1].key, "campus_experience");
  assert.equal(doc.sections[0].entries[0].fields.find((f) => f.key === "time")?.value, "2025.06 - 2026.09");
  assert.ok(doc.sections[0].entries[0].fields.some((f) => f.key === "project" && f.value.includes("CurveSaliencyFormer")));
  assert.equal(doc.sections[0].entries[0].blocks[0].kind, "bullet");
  assert.equal(doc.sections[1].entries[0].fields.find((f) => f.key === "role")?.value, "文联部干事");
});

test("PDF 折行合并与序列化往返不丢字", () => {
  const raw = [
    "项目经历",
    "示例项目 2025.01 - 2025.06",
    "面向甘肃北山花牛山矿集区岩性智能填图任务，基于 GF-5 AHSI 高光谱遥感影像开展多类别岩性识别研究，构建融合",
    "光谱特征与空间信息的智能分类方法。",
    "· 数据构建：构建约 18 万像元样本，针对不同岩石类型的光谱吸收",
    "反射及连续谱差异开展岩性智能分类。",
  ].join("\n");
  const out = convertPlainTextToResumeSource(raw);
  const doc = parseResumeSource(out);
  const allText = doc.sections[0].entries[0].blocks.map((b) => b.text).join("");
  assert.match(allText, /构建融合光谱特征与空间信息的智能分类方法/);
  assert.match(allText, /开展岩性智能分类/);
  const roundTrip = serializeResumeDocument(doc);
  assert.equal(parseResumeSource(roundTrip).sections[0].entries[0].blocks.length, doc.sections[0].entries[0].blocks.length);
});

test("括号与反斜杠转义往返", () => {
  const raw = [
    "教育经历",
    "中国地质大学(武汉) · 地质学(地球信息方向) · 本科 2020.09 - 2024.06",
  ].join("\n");
  const out = convertPlainTextToResumeSource(raw);
  const doc = parseResumeSource(out);
  assert.equal(doc.sections[0].entries[0].fields.find((f) => f.key === "school")?.value, "中国地质大学(武汉)");
  assert.equal(doc.sections[0].entries[0].fields.find((f) => f.key === "major")?.value, "地质学(地球信息方向)");
});

test("两份真实纯文本样本：结构化且非空白文字不丢", () => {
  const samples = [
    "backend/data/resumes/user_1798036151206_c5n1pm.json",
    "backend/data/resumes/user_demo_showcase.json",
  ];
  const targets = [
    "e84893f6-2b83-4902-8daa-415692274f33",
    "d3df10b5-7c4a-489e-8451-2a5730e41a1f",
  ];
  for (let i = 0; i < samples.length; i += 1) {
    const data = JSON.parse(readFileSync(samples[i], "utf8"));
    const raw: string = data.resumes[targets[i]].markup;
    const out = convertPlainTextToResumeSource(raw);
    const doc = parseResumeSource(out);
    assert.ok(doc.basicFields.length >= 3, `${samples[i]} 基本信息项不足`);
    assert.ok(doc.sections.length >= 3, `${samples[i]} 模块不足`);
    assert.ok(doc.sections.some((s) => s.key === "education"), `${samples[i]} 缺 education`);
    assert.match(out, /^::/m);
    assert.match(out, /@\[[a-z_]+\]\(/);
    if (BULLET_PREFIX_RE.test(raw)) assert.match(out, /^- /m);
    // 已映射的中文模块标题由 `::key` 表示（预览/表单按默认标题还原同名中文），不计入字符差集
    const canonicalTitles = Object.values(DEFAULT_MODULE_TITLES);
    let strippedRaw = raw.normalize("NFKC").replace(/\u0000/g, "");
    for (const title of canonicalTitles) {
      strippedRaw = strippedRaw.split(title).join("");
    }
    const normalizedRaw = stripWhitespace(strippedRaw);
    const chars = Array.from(normalizedRaw);
    const outChars = new Set(Array.from(stripWhitespace(out)));
    const missing = chars.filter((ch) => !outChars.has(ch));
    assert.deepEqual(missing, [], `${samples[i]} 丢失字符: ${missing.slice(0, 20).join("")}`);
    const roundTrip = serializeResumeDocument(doc);
    const roundTripChars = new Set(Array.from(stripWhitespace(roundTrip)));
    const missingRoundTrip = chars.filter((ch) => !roundTripChars.has(ch));
    assert.deepEqual(missingRoundTrip, [], `${samples[i]} 往返丢失字符: ${missingRoundTrip.slice(0, 20).join("")}`);
  }
});

console.log(`\n${passed} tests passed`);
