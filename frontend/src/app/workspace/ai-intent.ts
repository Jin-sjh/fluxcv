/**
 * AI 增强单窗口意图判断纯函数（变更 ai-enhancement-single-window）。
 *
 * 规则优先、不调后端 LLM：按 import → jd → gap → draft 的顺序匹配明确信号，
 * 命中返回「功能 + 判断理由」；识别不了返回 null，由界面让用户从四个功能里点选。
 * 无 I/O、无状态，供 ai-panel 与单测复用。
 *
 * 运行：node --experimental-strip-types src/app/workspace/ai-intent.test.ts
 */

export type AiSection = "jd" | "gap" | "import" | "draft";

export const AI_SECTIONS: ReadonlyArray<{
  value: AiSection;
  label: string;
  description: string;
}> = [
  {
    value: "jd",
    label: "JD 匹配选点",
    description: "粘贴岗位 JD，拆解要求并匹配推荐点",
  },
  {
    value: "gap",
    label: "缺口追问补点",
    description: "针对未覆盖的要求多轮追问，补出经历细节",
  },
  {
    value: "import",
    label: "完整简历导入",
    description: "粘贴或上传简历原文，抽取经历与档案建议",
  },
  {
    value: "draft",
    label: "AI 草稿审阅",
    description: "审阅、编辑并确认待确认的草稿点与建议点",
  },
];

export function sectionLabel(section: AiSection): string {
  return AI_SECTIONS.find((item) => item.value === section)?.label ?? section;
}

export interface AiIntent {
  section: AiSection;
  reason: string;
  /** 0–1；规则命中越明确越高 */
  confidence: number;
}

export const AI_INPUT_MAX_CHARS = 10000;
export const AI_IMPORT_PREFILL_MAX_CHARS = 100000;

interface SignalRule {
  section: AiSection;
  confidence: number;
  reason: string;
  test: (text: string, lower: string) => boolean;
}

function hasAny(lower: string, patterns: ReadonlyArray<string>): boolean {
  return patterns.some((pattern) => lower.includes(pattern));
}

function countAny(lower: string, patterns: ReadonlyArray<string>): number {
  return patterns.reduce((count, pattern) => count + (lower.includes(pattern) ? 1 : 0), 0);
}

const IMPORT_STRONG = [
  "完整简历",
  "导入简历",
  "导入完整",
  "上传简历",
  "解析简历",
  "简历导入",
  "导入我的简历",
  "单条经历导入",
  "完整简历导入",
];

const IMPORT_EXT = [".pdf", ".docx", ".md", ".txt"];

const RESUME_SECTION_HINTS = [
  "基本信息",
  "教育经历",
  "教育背景",
  "工作经历",
  "项目经历",
  "实习经历",
  "专业技能",
  "技能清单",
  "自我评价",
  "获奖情况",
  "荣誉奖项",
  "证书",
  "求职意向",
  "gpa",
];

const JD_STRONG = [
  "jd",
  "岗位描述",
  "职位描述",
  "招聘要求",
  "任职要求",
  "岗位职责",
  "职位要求",
  "岗位要求",
  "匹配选点",
  "匹配推荐点",
  "匹配一下",
];

const JD_WEAK = ["招聘", "岗位", "职位", "校招", "社招", "实习", "任职资格", "优先", "负责", "熟悉", "掌握"];

const GAP_STRONG = [
  "缺口",
  "追问",
  "补点",
  "补充项目",
  "补充细节",
  "补充经历",
  "补充一下",
  "补充项目细节",
  "补充一段项目经历",
  "丰富项目",
  "项目细节",
  "经历细节",
  "追问补点",
  "缺口追问",
];

const GAP_WEAK = ["补充", "项目的细节", "细化", "多问", "挖掘经历"];

const DRAFT_STRONG = [
  "草稿审阅",
  "审阅草稿",
  "草稿",
  "待确认",
  "确认点",
  "建议点",
  "审核建议",
  "确认草稿",
  "看下草稿",
  "看看草稿",
  "审一下",
];

const DRAFT_WEAK = [
  "待审",
  "审核",
  "确认一下",
  // 与 chip「优化项目描述」一致：短句「优化项目描述/优化项目经历」归草稿审阅
  "优化项目描述",
  "优化项目经历",
  "优化描述",
  "优化一下经历",
];

const RULES: ReadonlyArray<SignalRule> = [
  {
    section: "import",
    confidence: 0.92,
    reason: "检测到简历导入意图，将把原文保存为草稿快照并抽取经历与档案建议",
    test: (text, lower) => {
      if (hasAny(lower, IMPORT_STRONG)) return true;
      // 文件扩展名必须是独立词尾，避免 "article.md 里的内容" 之类误判
      if (IMPORT_EXT.some((ext) => new RegExp(`[\\w\\u4e00-\\u9fff]\\${ext}(?![a-z0-9])`).test(lower))) {
        return true;
      }
      const sections = countAny(lower, RESUME_SECTION_HINTS);
      return text.trim().length >= 200 && sections >= 2;
    },
  },
  {
    section: "jd",
    confidence: 0.9,
    reason: "检测到岗位 JD 文本或匹配意图，将拆解要求并匹配推荐点",
    test: (text, lower) => {
      if (hasAny(lower, JD_STRONG)) return true;
      const weak = countAny(lower, JD_WEAK);
      return text.trim().length >= 80 && weak >= 2;
    },
  },
  {
    section: "gap",
    confidence: 0.86,
    reason: "检测到补充项目经历细节的意图，将通过多轮追问补点",
    test: (_text, lower) => hasAny(lower, GAP_STRONG) || hasAny(lower, GAP_WEAK),
  },
  {
    section: "draft",
    confidence: 0.86,
    reason: "检测到草稿审阅意图，将打开待确认的草稿点与建议点",
    test: (_text, lower) => hasAny(lower, DRAFT_STRONG) || hasAny(lower, DRAFT_WEAK),
  },
];

/**
 * 按规则判断输入属于哪个 AI 功能。
 * 空输入、过短且无明确信号、或识别不了时返回 null（调用方让用户点选）。
 */
export function detectAiIntent(rawText: string): AiIntent | null {
  const text = rawText.trim();
  if (!text) return null;
  const lower = text.toLowerCase();
  for (const rule of RULES) {
    if (rule.test(text, lower)) {
      return { section: rule.section, reason: rule.reason, confidence: rule.confidence };
    }
  }
  return null;
}

/**
 * 快捷 chips：根据输入猜一个最可能的快捷入口（不弹「意图确认」，用于点击 chip 时预填）；
 * chip 本身已指定功能，这里只做文案/预填用途。
 */
export function defaultPromptForSection(section: AiSection): string {
  switch (section) {
    case "jd":
      return "粘贴一段岗位 JD，我来拆解要求并匹配推荐点。";
    case "gap":
      return "补充一下我某段项目经历的细节，生成建议点。";
    case "import":
      return "导入一份完整简历，抽取经历与档案建议。";
    case "draft":
      return "帮我看下草稿，审阅待确认的建议点。";
  }
}
