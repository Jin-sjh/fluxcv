/**
 * 意图判断纯函数测试（node --experimental-strip-types 可直接运行）。
 * 运行：node --experimental-strip-types src/app/workspace/ai-intent.test.ts
 */

import assert from "node:assert/strict";
import {
  AI_SECTIONS,
  detectAiIntent,
  sectionLabel,
  type AiSection,
} from "./ai-intent.ts";

let passed = 0;
function test(name: string, fn: () => void) {
  fn();
  passed += 1;
  console.log(`PASS ${name}`);
}

test("四个功能都有标签且值域正确", () => {
  assert.deepEqual(
    AI_SECTIONS.map((item) => item.value),
    ["jd", "gap", "import", "draft"]
  );
  for (const item of AI_SECTIONS) {
    assert.equal(sectionLabel(item.value as AiSection), item.label);
  }
});

test("空输入与纯空白返回 null", () => {
  assert.equal(detectAiIntent(""), null);
  assert.equal(detectAiIntent("   \n\t "), null);
});

test("识别不了的口语返回 null（兜底让用户点选）", () => {
  assert.equal(detectAiIntent("你好"), null);
  assert.equal(detectAiIntent("今天天气不错"), null);
});

function intentFor(text: string) {
  const intent = detectAiIntent(text);
  assert.ok(intent !== null, `应识别：${text.slice(0, 20)}`);
  return intent;
}

test("明确 JD 文案命中 jd", () => {
  const intent = intentFor("帮我解析一下这个 JD，匹配推荐点");
  assert.equal(intent.section, "jd");
  assert.ok(intent.reason.length > 0);
});

test("没有 JD 字样但含多个岗位要求的文本命中 jd", () => {
  const jd = [
    "岗位职责：负责核心业务服务的设计与开发，参与系统性能优化。",
    "任职要求：熟悉 Java、Spring Boot，掌握 MySQL 与 Redis；有高并发经验优先。",
    "工作地点：南京。",
  ].join("\n");
  assert.equal(intentFor(jd).section, "jd");
});

test("长的非 JD 普通文本不误判为 jd", () => {
  const prose = "今年秋天我去了趟杭州，西湖边人很多，断桥附近的桂花开了，风一吹整条街都是香味。傍晚在湖边走了两个小时，拍了不少照片，晚上找了一家小馆子吃了东坡肉和龙井虾仁，味道不错。第二天去了灵隐寺，山路有点陡，但空气很清新。";
  assert.equal(detectAiIntent(prose), null);
});

test("明确简历导入意图命中 import", () => {
  assert.equal(intentFor("我想导入完整简历").section, "import");
  assert.equal(intentFor("上传简历 pdf 给你").section, "import");
  assert.equal(intentFor("from my resume.docx").section, "import");
});

test("长简历正文（含多个简历段特征）命中 import", () => {
  const resume = [
    "张三 13800138000 zhang@example.com",
    "教育经历：南京大学 计算机科学 本科 2020-2024 GPA 3.8/4.0",
    "工作经历：某公司 后端开发实习 2023.06-2023.09",
    "负责订单服务重构，接口响应时间降低 40%",
    "项目经历：校园二手交易平台，负责推荐模块",
    "专业技能：Java、Python、MySQL、Redis、Docker",
    "自我评价：学习能力强，善于沟通与合作",
    "荣誉奖项：国家奖学金、优秀学生干部",
  ].join("\n");
  assert.equal(intentFor(resume).section, "import");
});

test("短文本含单一简历关键词不误判为 import", () => {
  assert.equal(intentFor("我有一段项目经历，想补充项目细节").section, "gap");
});

test("缺口补点意图命中 gap", () => {
  assert.equal(intentFor("帮我补充一段项目经历细节").section, "gap");
  assert.equal(intentFor("这处缺口怎么追问补点").section, "gap");
});

test("草稿审阅意图命中 draft", () => {
  assert.equal(intentFor("帮我看下草稿").section, "draft");
  assert.equal(intentFor("有哪些待确认的点").section, "draft");
  assert.equal(intentFor("审阅一下待确认的建议点").section, "draft");
  // 与 chip「优化项目描述」一致
  assert.equal(intentFor("优化项目描述").section, "draft");
  assert.equal(intentFor("帮我优化项目经历").section, "draft");
});

test("混合文本按优先级：导入 > JD > 缺口 > 草稿", () => {
  assert.equal(intentFor("导入完整简历，顺便看下 JD 匹配").section, "import");
  assert.equal(intentFor("这段 JD 要求里还有缺口，要追问补点").section, "jd");
  assert.equal(intentFor("补充项目细节后帮我看下草稿").section, "gap");
});

test("大小写不敏感", () => {
  assert.equal(intentFor("帮我看看这个 Jd").section, "jd");
  assert.equal(intentFor("RESUME.PDF 上传").section, "import");
});

console.log(`\n${passed} passed`);
