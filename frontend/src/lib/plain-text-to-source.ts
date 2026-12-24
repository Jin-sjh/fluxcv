/**
 * 纯文本简历 -> 简历源码格式（变更 plain-text-to-resume-source）。
 *
 * 仅用于编辑页加载非源码格式 `markup` 时的前端内存转换：
 * - 已含源码记号的文本原样返回，绝不改写源码简历；
 * - 转换保真：原文非空白文字内容全部保留（仅归一化、折行合并与添加源码记号）；
 * - 不调用后端或 LLM，不产生副作用。
 */

import {
  DEFAULT_BASIC_LABELS,
  DEFAULT_MODULE_TITLES,
  escapeDirective,
  escapeLine,
} from "./resume-source.ts";
import type { ResumeDocument } from "./resume-source.ts";

const SOURCE_MARKER_RE = /^(?:::([A-Za-z0-9_]+)(?:\s+.*)?$|@\[([A-Za-z0-9_]+)\]\(|# .+)/;
const TIME_RE = /(?:19|20)\d{2}\s*(?:[.\-/年]\s*(?:0?[1-9]|1[0-2])\s*月?)?\s*(?:[-–—~～‒]|至|到)\s*(?:(?:19|20)\d{2}\s*(?:[.\-/年]\s*(?:0?[1-9]|1[0-2])\s*月?)?|至今|现在|present)/i;
const PHONE_RE = /(?<!\d)1[3-9]\d{9}(?!\d)/;
const EMAIL_RE = /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/;
const DEGREE_RE = /博士后|博士|硕士|研究生|本科|学士|大专|专科|MBA/i;
const DEGREE_WORDS: ReadonlyArray<[RegExp, string]> = [
  [/博士后/i, "博士后"],
  [/博士/i, "博士"],
  [/硕士|研究生/i, "硕士"],
  [/本科|学士/i, "本科"],
  [/大专|专科/i, "大专"],
];
const BASIC_LABEL_PATTERN =
  "姓名|名字|电话|手机|联系方式|邮箱|电子邮箱|年龄|政治面貌|籍贯|求职意向|微信|性别|毕业院校|现居地|所在地|住址|身高|民族";
const BASIC_LABEL_RE = new RegExp(`^(${BASIC_LABEL_PATTERN})\\s*[:：]?\\s*(.*)$`);
const BASIC_KEY_BY_LABEL: Record<string, string> = {
  姓名: "name",
  名字: "name",
  电话: "phone",
  手机: "phone",
  联系方式: "phone",
  邮箱: "email",
  电子邮箱: "email",
  年龄: "age",
  政治面貌: "political_status",
  籍贯: "native_place",
  求职意向: "target",
  微信: "wechat",
  性别: "gender",
  毕业院校: "school",
  现居地: "city",
  所在地: "city",
  住址: "city",
  身高: "height",
  民族: "ethnicity",
};
const BASIC_KEYS = new Set(Object.keys(DEFAULT_BASIC_LABELS));
const EXPERIENCE_KEYS = new Set([
  "internship_experience",
  "work_experience",
  "project_experience",
  "campus_experience",
  "research_experience",
  "other_experience",
]);
const MODULE_ALIASES: Record<string, string> = {
  教育经历: "education",
  教育背景: "education",
  学历: "education",
  实习经历: "internship_experience",
  实习经验: "internship_experience",
  工作经历: "work_experience",
  工作经验: "work_experience",
  项目经历: "project_experience",
  项目经验: "project_experience",
  校园经历: "campus_experience",
  实践经历: "campus_experience",
  社会实践: "campus_experience",
  研究经历: "research_experience",
  科研经历: "research_experience",
  其他经历: "other_experience",
  专业技能: "skills",
  技能: "skills",
  技能清单: "skills",
  荣誉奖项: "honors",
  获奖经历: "honors",
  荣誉: "honors",
  奖项: "honors",
  证书与语言: "certificates",
  证书: "certificates",
  语言能力: "certificates",
  求职意向: "job_intention",
  自我评价: "self_evaluation",
  个人评价: "self_evaluation",
  自我介绍: "self_evaluation",
  个人简介: "self_evaluation",
};
const BULLET_PREFIX_RE = /^(·|•|▪|◦|●|○|\*|-|—|\d+[.)、])\s*/;
const NAME_ONLY_RE = /^[\u4e00-\u9fa5]{2,4}$/;
const SENTENCE_END_RE = /[。！？；;.!?，,]$/;
const ROLE_OR_ORG_RE = /公司|大学|学院|研究院|中心|团队|项目|课题组|实习|工程师|部长|干事|负责人|主席|会长|队长|实习生|设计师|分析师|经理|总监|讲解员|实验室|研究所|组织/;
const ROLE_PATTERN = /实习生|实习|工程师|开发|负责人|部长|干事|主席|会长|队长|组长|成员|助理|研究员|设计师|分析师|运营|经理|总监|编辑|讲解员|骨干/;
const MAX_HEADING_LENGTH = 52;
const MAX_SECTION_TITLE_LENGTH = 12;
const MAX_SUBTITLE_LENGTH = 42;

interface Line {
  text: string;
  indent: number;
}

interface BasicField {
  key: string;
  label: string;
  value: string;
}

interface BasicCandidate {
  index: number;
  fields: BasicField[];
  hasName: boolean;
  hasContact: boolean;
}

function isSourceFormat(raw: string): boolean {
  const normalized = (raw ?? "").replace(/\r\n/g, "\n").replace(/\r/g, "\n");
  return normalized.split("\n").some((line) => SOURCE_MARKER_RE.test(line.trimStart()));
}

function normalize(raw: string): Line[] {
  const text = (raw ?? "")
    .replace(/\u0000/g, "")
    .replace(/[\u0001-\u0008\u000b\u000c\u000e-\u001f\u007f]/g, "")
    .normalize("NFKC")
    .replace(/\r\n/g, "\n")
    .replace(/\r/g, "\n");
  return text
    .split("\n")
    .map((value) => {
      const trimmed = value.replace(/\s+$/, "");
      const indent = trimmed.length - trimmed.trimStart().length;
      return { text: trimmed.trim(), indent };
    })
    .filter((line) => line.text !== "");
}

function splitTime(value: string): { rest: string; time: string } {
  const match = TIME_RE.exec(value);
  if (!match) return { rest: value, time: "" };
  const time = match[0].replace(/\s+/g, " ").trim();
  const rest = `${value.slice(0, match.index)} ${value.slice(match.index + match[0].length)}`
    .replace(/\s+/g, " ")
    .trim();
  return { rest, time };
}

function splitHeadingParts(text: string): string[] {
  return text
    .split(/\s*(?:｜|\||·|•|—|–)\s*/)
    .map((part) => part.trim())
    .filter(Boolean);
}

function splitLabeledSegments(text: string): Array<{ label: string; value: string }> {
  const pattern = new RegExp(`(?:^|\\s+)(${BASIC_LABEL_PATTERN})\\s*[:：]\\s*`, "g");
  const matches = Array.from(text.matchAll(pattern));
  const out: Array<{ label: string; value: string }> = [];
  for (let i = 0; i < matches.length; i += 1) {
    const match = matches[i];
    const start = (match.index ?? 0) + match[0].length;
    const end = i + 1 < matches.length ? (matches[i + 1].index ?? text.length) : text.length;
    const value = text.slice(start, end).trim();
    if (value) {
      for (const token of splitValueTokens(value)) {
        out.push({ label: match[1], value: token });
      }
    }
  }
  return out;
}

function splitValueTokens(value: string): string[] {
  const tokens: string[] = [];
  let buffer = "";
  for (const word of value.split(/\s+/).filter(Boolean)) {
    if (PHONE_RE.test(word) || EMAIL_RE.test(word)) {
      if (buffer) tokens.push(buffer);
      tokens.push(word);
      buffer = "";
    } else {
      buffer = buffer ? `${buffer} ${word}` : word;
    }
  }
  if (buffer) tokens.push(buffer);
  return tokens;
}

function moduleKeyForTitle(title: string): string | null {
  if (Object.prototype.hasOwnProperty.call(MODULE_ALIASES, title)) {
    return MODULE_ALIASES[title];
  }
  for (const [key, canonical] of Object.entries(DEFAULT_MODULE_TITLES)) {
    if (canonical === title) return key;
  }
  return null;
}

function isSectionTitle(line: Line): boolean {
  const text = line.text;
  if (line.indent > 0 || text.length > MAX_SECTION_TITLE_LENGTH) return false;
  if (moduleKeyForTitle(text)) return true;
  if (/^[\u4e00-\u9fa5]{2,3}$/.test(text)) return false;
  if (/[。！？；;.!?，,、：:（）()""]/.test(text)) return false;
  return /[\u4e00-\u9fa5A-Za-z]/.test(text) && !BULLET_PREFIX_RE.test(text) && !TIME_RE.test(text);
}

function isHeadingLine(line: Line): boolean {
  const text = line.text;
  if (line.indent > 0 || text.length > MAX_HEADING_LENGTH) return false;
  if (isSectionTitle(line) || isSourceFormat(text) || BULLET_PREFIX_RE.test(text)) return false;
  if (SENTENCE_END_RE.test(text)) return false;
  const { rest, time } = splitTime(text);
  if (time) return rest.length > 0 && splitHeadingParts(rest).length >= 1;
  const parts = splitHeadingParts(text);
  return parts.length >= 2 && ROLE_OR_ORG_RE.test(text);
}

function isSubtitleLine(line: Line): boolean {
  const text = line.text;
  if (line.indent > 0 || text.length > MAX_SUBTITLE_LENGTH) return false;
  if (isSectionTitle(line) || isHeadingLine(line) || isSourceFormat(text)) return false;
  if (BULLET_PREFIX_RE.test(text) || SENTENCE_END_RE.test(text)) return false;
  return /[\u4e00-\u9fa5A-Za-z0-9]/.test(text);
}

function basicKeyFor(label: string, value: string): string {
  if (PHONE_RE.test(value)) return "phone";
  if (EMAIL_RE.test(value)) return "email";
  if (/^\d{1,3}$/.test(value)) return "age";
  if (/[\u4e00-\u9fa5]{2,}/.test(value) && /党员|团员|群众|民主党/.test(value)) return "political_status";
  const known = BASIC_KEY_BY_LABEL[label];
  if (known) return known;
  if (/^[\u4e00-\u9fa5]{2,4}(省|市|县|区)?$/.test(value)) return "native_place";
  return "extra";
}

function parseBasicCandidate(line: Line, index: number, lines: Line[]): BasicCandidate | null {
  const text = line.text;
  if (isSectionTitle(line)) return null;
  const fields: BasicField[] = [];
  let hasName = false;
  let hasContact = false;

  if (NAME_ONLY_RE.test(text) && !BASIC_LABEL_RE.test(text) && !DEGREE_RE.test(text)) {
    const inContext = lines.some((other, otherIndex) =>
      otherIndex !== index &&
      Math.abs(otherIndex - index) <= 3 &&
      (PHONE_RE.test(other.text) || EMAIL_RE.test(other.text))
    );
    if (inContext) {
      fields.push({ key: "name", label: "姓名", value: text });
      hasName = true;
    }
  }

  const labeled = splitLabeledSegments(text);
  for (const item of labeled) {
    const key = basicKeyFor(item.label, item.value);
    fields.push({ key, label: DEFAULT_BASIC_LABELS[key] ?? item.label, value: item.value });
    const itemKey = basicKeyFor("", item.value);
    if (itemKey === "name") hasName = true;
    if (itemKey === "phone" || itemKey === "email") hasContact = true;
  }

  const labeledText = text.replace(
    new RegExp(`(?:^|\\s+)(${BASIC_LABEL_PATTERN})\\s*[:：]\\s*.*?(?=(?:\\s+(${BASIC_LABEL_PATTERN})\\s*[:：])|$)`, "g"),
    " "
  );
  const phone = PHONE_RE.exec(labeledText);
  if (phone && !fields.some((field) => field.value === phone[0])) {
    fields.push({ key: "phone", label: "电话", value: phone[0] });
    hasContact = true;
  }
  const email = EMAIL_RE.exec(labeledText);
  if (email && !fields.some((field) => field.value === email[0])) {
    fields.push({ key: "email", label: "邮箱", value: email[0] });
    hasContact = true;
  }
  if (hasContact && NAME_ONLY_RE.test(text) === false) {
    const contactCleaned = labeledText
      .replace(PHONE_RE, " ")
      .replace(EMAIL_RE, " ")
      .trim();
    for (const word of contactCleaned.split(/\s+/).filter(Boolean)) {
      if (DEGREE_RE.test(word) && word.length <= 3) continue;
      const key = basicKeyFor("", word);
      if (!fields.some((field) => field.value === word)) {
        fields.push({ key, label: DEFAULT_BASIC_LABELS[key] ?? "其他", value: word });
      }
    }
  }

  if (fields.length === 0) return null;
  if (!hasName && !hasContact && labeled.length === 0) return null;
  return { index, fields, hasName, hasContact };
}

function extractBasic(lines: Line[]): { basic: BasicField[]; remaining: Line[] } {
  const selected = new Map<number, BasicField[]>();
  for (let index = 0; index < lines.length; index += 1) {
    const candidate = parseBasicCandidate(lines[index], index, lines);
    if (candidate && (candidate.hasName || candidate.hasContact || splitLabeledSegments(lines[index].text).length > 0)) {
      selected.set(index, candidate.fields);
    }
  }
  const basic: BasicField[] = [];
  const seen = new Set<string>();
  for (const fields of Array.from(selected.values())) {
    for (const field of fields) {
      const dedupe = `${field.key}:${field.value}`;
      if (seen.has(dedupe)) continue;
      seen.add(dedupe);
      basic.push(field);
    }
  }
  return { basic, remaining: lines.filter((_, index) => !selected.has(index)) };
}

function shouldMergeWrapped(prev: string, next: Line): boolean {
  if (next.indent > 0) return false;
  if (isSectionTitle(next) || isHeadingLine(next) || isSubtitleLine(next)) return false;
  if (BULLET_PREFIX_RE.test(next.text) || isSourceFormat(next.text)) return false;
  if (parseBasicCandidate(next, 0, [next])) return false;
  if (SENTENCE_END_RE.test(prev) || /[A-Za-z0-9]$/.test(prev)) return false;
  return prev.length >= 36;
}

function mergeWrappedLines(lines: Line[]): Line[] {
  const out: Line[] = [];
  for (const line of lines) {
    const prev = out[out.length - 1];
    if (prev && shouldMergeWrapped(prev.text, line)) {
      prev.text = `${prev.text}${line.text}`;
    } else {
      out.push({ ...line });
    }
  }
  return out;
}

function extractDegree(text: string): string {
  for (const [re, degree] of DEGREE_WORDS) {
    if (re.test(text)) return degree;
  }
  return "";
}

function parseEducationHeading(text: string): Array<[string, string]> {
  const { rest, time } = splitTime(text);
  const degree = extractDegree(rest);
  const parts = splitHeadingParts(rest.replace(DEGREE_RE, " "));
  const fields: Array<[string, string]> = [];
  if (parts.length > 0) fields.push(["school", parts[0]]);
  if (parts.length > 1) fields.push(["major", parts.slice(1).join(" · ")]);
  if (degree) fields.push(["degree", degree]);
  if (time) fields.push(["time", time]);
  return fields;
}

function parseExperienceHeading(text: string): Array<[string, string]> {
  const { rest, time } = splitTime(text);
  const parts = splitHeadingParts(rest);
  const fields: Array<[string, string]> = [];
  const roleIndex = parts.findIndex((part) => ROLE_PATTERN.test(part));
  if (parts.length >= 2) {
    if (roleIndex > 0) {
      if (roleIndex > 1) fields.push(["organization", parts[0]]);
      fields.push(["project", parts.slice(roleIndex > 1 ? 1 : 0, roleIndex).join(" · ")]);
      fields.push(["role", parts[roleIndex]]);
    } else {
      fields.push(["organization", parts[0]]);
      fields.push(["project", parts.slice(1).join(" · ")]);
    }
  } else if (parts.length === 1 && parts[0]) {
    fields.push(["project", parts[0]]);
  }
  if (time) fields.push(["time", time]);
  return fields;
}

function directiveLine(fields: Array<[string, string]>): string {
  return fields
    .filter(([, value]) => value.trim() !== "")
    .map(([key, value]) => `@[${key}](${escapeDirective(value.trim())})`)
    .join(" ");
}

function formatDirective(key: string, value: string): string {
  return `@[${key}](${escapeDirective(value.trim())})`;
}

function safeKey(raw: string): string {
  const cleaned = (raw ?? "").trim().replace(/[^A-Za-z0-9_]/g, "_");
  return /^[A-Za-z0-9_]+$/.test(cleaned) ? cleaned : "extra";
}

/**
 * 非源码格式纯文本 -> 简历源码。源码格式或空文本原样返回。
 */
export function convertPlainTextToResumeSource(raw: string): string {
  if (!raw || !raw.trim() || isSourceFormat(raw)) return raw;
  const normalized = normalize(raw);
  if (normalized.length === 0) return raw;

  const { basic, remaining } = extractBasic(normalized);
  const pinned = basic.map((field) => {
    const label = field.label || DEFAULT_BASIC_LABELS[field.key] || field.key;
    return { field, line: formatDirective(BASIC_KEYS.has(field.key) ? field.key : safeKey(field.key), `${label}: ${field.value}`) };
  });
  const lines = mergeWrappedLines(remaining);
  const output: string[] = [];
  let currentSection: string | null = null;
  let hasEntry = false;
  let summaryMode = true;

  const flushEntry = () => {
    if (currentSection !== null && hasEntry) {
      output.push("");
      hasEntry = false;
    }
  };

  for (let index = 0; index < lines.length; index += 1) {
    const line = lines[index];
    const text = line.text;
    const sectionKey = moduleKeyForTitle(text);
    if (sectionKey && line.indent === 0) {
      if (currentSection !== null || output.length > 0) output.push("");
      output.push(DEFAULT_MODULE_TITLES[sectionKey] === text ? `::${sectionKey}` : `::${sectionKey} ${text}`);
      currentSection = sectionKey;
      hasEntry = false;
      summaryMode = false;
      continue;
    }

    if (isSectionTitle(line)) {
      if (currentSection !== null || output.length > 0) output.push("");
      output.push(`::custom ${text}`);
      currentSection = "custom";
      hasEntry = false;
      summaryMode = false;
      continue;
    }

    if (summaryMode && output.length === 0 && !BULLET_PREFIX_RE.test(text) && text.length <= 40) {
      output.push(`# ${escapeLine(text)}`);
      continue;
    }

    if (currentSection !== null && (currentSection === "education" || EXPERIENCE_KEYS.has(currentSection)) && isHeadingLine(line)) {
      flushEntry();
      const fields = currentSection === "education"
        ? parseEducationHeading(text)
        : parseExperienceHeading(text);
      let lookahead = index + 1;
      let subtitles = 0;
      while (lookahead < lines.length && subtitles < 2 && isSubtitleLine(lines[lookahead])) {
        const subtitle = lines[lookahead].text;
        if (!fields.some(([key]) => key === "project")) {
          fields.push(["project", subtitle]);
        } else {
          const existing = fields.find(([key]) => key === "tags");
          if (existing) existing[1] = `${existing[1]} · ${subtitle}`;
          else fields.push(["tags", subtitle]);
        }
        subtitles += 1;
        lookahead += 1;
      }
      index = lookahead - 1;
      output.push(directiveLine(fields));
      hasEntry = true;
      continue;
    }

    const bulletMatch = BULLET_PREFIX_RE.exec(text);
    const level: 1 | 2 = line.indent >= 2 ? 2 : 1;
    if (bulletMatch) {
      output.push(`${level >= 2 ? "  " : ""}- ${escapeLine(text.slice(bulletMatch[0].length).trim())}`);
    } else {
      output.push(escapeLine(text));
    }
  }

  return `${pinned.map((item) => item.line).join("\n")}\n${output.join("\n").replace(/\n{3,}/g, "\n\n").trimEnd()}\n`;
}

export type PlainTextConversionDocument = ResumeDocument;
