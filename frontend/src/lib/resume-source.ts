/**
 * 简历源码格式的解析、序列化与默认标题/标签映射（变更 resume-editor）。
 * 语法与后端 backend/app/modules/resume_export/source.py 保持一致：
 * 解析永不抛错，未识别的行按普通段落保留。
 */

export interface BasicField {
  key: string;
  label: string;
  value: string;
}

export interface EntryField {
  key: string;
  value: string;
}

export type BlockKind = "paragraph" | "bullet";

export interface ResumeBlock {
  kind: BlockKind;
  level: 1 | 2;
  text: string;
}

export interface ResumeEntry {
  fields: EntryField[];
  blocks: ResumeBlock[];
}

export interface ResumeSection {
  key: string;
  title: string;
  entries: ResumeEntry[];
  blocks: ResumeBlock[];
}

export interface ResumeDocument {
  basicFields: BasicField[];
  headline: string;
  summary: string[];
  sections: ResumeSection[];
}

export interface QuickModule {
  key: string;
  title: string;
}

/** 模块在编辑模式中的渲染分类，仅用于前端显示决策，不写入序列化输出。 */
export type ModuleType = 'experience' | 'text' | 'tags' | 'custom';

const EXPERIENCE_KEYS = new Set([
  'education',
  'internship_experience',
  'work_experience',
  'project_experience',
  'campus_experience',
  'research_experience',
  'other_experience',
]);
const TEXT_KEYS = new Set(['self_evaluation']);
const TAGS_KEYS = new Set(['skills']);

/** 根据 section.key 判定模块在编辑模式中的渲染分类。 */
export function getModuleType(section: ResumeSection): ModuleType {
  if (EXPERIENCE_KEYS.has(section.key)) return 'experience';
  if (TEXT_KEYS.has(section.key)) return 'text';
  if (TAGS_KEYS.has(section.key)) return 'tags';
  return 'custom';
}

/** 加载时的前端适配层：仅做分类与结构完整性副本，不改字段、不丢内容。 */
export function normalizeModule(doc: ResumeDocument): ResumeDocument {
  return {
    basicFields: [...doc.basicFields],
    headline: doc.headline,
    summary: [...doc.summary],
    sections: doc.sections.map((section) => ({
      ...section,
      entries: [...section.entries],
      blocks: [...section.blocks],
    })),
  };
}

/** 保存时的前端适配层：按原结构回写，key/title/entries/blocks/basicFields 保持不变。 */
export function denormalizeModule(doc: ResumeDocument): ResumeDocument {
  return {
    basicFields: [...doc.basicFields],
    headline: doc.headline,
    summary: [...doc.summary],
    sections: doc.sections.map((section) => ({
      ...section,
      entries: [...section.entries],
      blocks: [...section.blocks],
    })),
  };
}

const ONGOING_RE = /^(至今|present|now|current|现)$/i;
const YEAR_MONTH_RE = /^(\d{4})[.\-/](\d{1,2})$/;
const YEAR_ONLY_RE = /^(\d{4})$/;

/** 单侧日期规范化：YYYY.M / YYYY-MM → YYYY.MM；至今/present/now/current 统一为“至今”；单年份保留；不可识别原样返回。 */
function normalizeTimePart(part: string): string {
  const trimmed = part.trim();
  if (!trimmed) return "";
  if (ONGOING_RE.test(trimmed)) return "至今";
  const ym = YEAR_MONTH_RE.exec(trimmed);
  if (ym) return `${ym[1]}.${ym[2].padStart(2, "0")}`;
  if (YEAR_ONLY_RE.test(trimmed)) return trimmed;
  return trimmed;
}

/** 日期范围规范化（仅用于预览/导出显示，编辑与存储保留原样）。
 * 支持 "2024.09 - 2025.06"、"2024-09 - 2025-06"、"2024.09 - 至今" 等，
 * 统一显示为 "YYYY.MM - YYYY.MM"；无法识别的输入原样返回。 */
export function normalizeTime(value: string): string {
  const trimmed = value.trim();
  if (!trimmed) return "";
  if (ONGOING_RE.test(trimmed)) return "至今";
  const parts = trimmed.split(/[-–—~]/).map((p) => p.trim()).filter((p) => p !== "");
  if (parts.length === 0) return "";
  if (parts.length === 1) return normalizeTimePart(parts[0]);
  if (parts.length === 2) {
    const left = normalizeTimePart(parts[0]);
    const right = normalizeTimePart(parts[1]);
    if (left && right) return `${left} - ${right}`;
    if (left) return left;
    if (right) return right;
    return "";
  }
  return trimmed;
}

export interface InlineSegment {
  text: string;
  bold: boolean;
  code?: boolean;
  highlight?: boolean;
}

export const DEFAULT_BASIC_LABELS: Record<string, string> = {
  name: "姓名",
  phone: "电话",
  email: "邮箱",
  age: "年龄",
  political_status: "政治面貌",
  native_place: "籍贯",
  target: "求职意向",
};

export const DEFAULT_MODULE_TITLES: Record<string, string> = {
  education: "教育经历",
  internship_experience: "实习经历",
  work_experience: "工作经历",
  project_experience: "项目经历",
  campus_experience: "校园经历",
  research_experience: "研究经历",
  other_experience: "其他经历",
  skills: "专业技能",
  honors: "荣誉奖项",
  certificates: "证书与语言",
  job_intention: "求职意向",
  self_evaluation: "自我评价",
};

export const FIELD_LABELS: Record<string, string> = {
  school: "学校",
  major: "专业",
  degree: "学历",
  time: "时间",
  organization: "组织",
  project: "项目",
  role: "角色",
  city: "城市",
  logo: "Logo",
  tags: "标签",
};

export const QUICK_MODULES: ReadonlyArray<QuickModule> = [
  { key: "education", title: "教育经历" },
  { key: "internship_experience", title: "实习经历" },
  { key: "work_experience", title: "工作经历" },
  { key: "project_experience", title: "项目经历" },
  { key: "skills", title: "专业技能" },
  { key: "honors", title: "荣誉奖项" },
  { key: "certificates", title: "证书与语言" },
  { key: "self_evaluation", title: "自我评价" },
  { key: "other_experience", title: "其他经历" },
  { key: "custom", title: "自定义模块" },
];

const BASIC_LABEL_TO_KEY: Record<string, string> = Object.fromEntries(
  Object.entries(DEFAULT_BASIC_LABELS).map(([key, label]) => [label, key])
);

const KEY_RE = /^[A-Za-z0-9_]+$/;
const SECTION_RE = /^::([A-Za-z0-9_]+)(?:\s+(.*))?$/;
const BULLET_RE = /^( *)- (.*)$/;
const DIRECTIVE_START_RE = /^@\[([A-Za-z0-9_]+)\]\(/;
const LINE_BREAKS_RE = /[\r\n\v\f\x1c-\x1e\x85\u2028\u2029]/g;

export function defaultModuleTitle(key: string): string {
  if (Object.prototype.hasOwnProperty.call(DEFAULT_MODULE_TITLES, key)) {
    return DEFAULT_MODULE_TITLES[key];
  }
  return key;
}

export function basicKeyForLabel(label: string): string | null {
  const trimmed = label.trim();
  if (!trimmed) return null;
  if (Object.prototype.hasOwnProperty.call(BASIC_LABEL_TO_KEY, trimmed)) {
    return BASIC_LABEL_TO_KEY[trimmed];
  }
  return null;
}

function inlineText(value: string): string {
  return (value ?? "").replace(LINE_BREAKS_RE, " ").trim();
}

function safeKey(raw: string, fallback: string): string {
  const cleaned = (raw ?? "").trim().replace(/[^A-Za-z0-9_]/g, "_");
  return KEY_RE.test(cleaned) ? cleaned : fallback;
}

export function escapeDirective(text: string): string {
  return text.replace(/\\/g, "\\\\").replace(/\(/g, "\\(").replace(/\)/g, "\\)");
}

export function escapeLine(text: string): string {
  if (text.startsWith("@[") || text.startsWith("::") || text.startsWith("# ") || text.startsWith("- ") || text.startsWith("\\")) {
    return `\\${text}`;
  }
  return text;
}

function parseDirectives(line: string): Array<[string, string]> | null {
  let pos = 0;
  const out: Array<[string, string]> = [];
  while (pos < line.length) {
    while (pos < line.length && line[pos] === " ") pos += 1;
    if (pos >= line.length) break;
    const match = DIRECTIVE_START_RE.exec(line.slice(pos));
    if (!match) return null;
    const key = match[1];
    pos += match[0].length;
    let buf = "";
    let depth = 1;
    while (pos < line.length && depth > 0) {
      const ch = line[pos];
      if (ch === "\\" && pos + 1 < line.length && "()\\".includes(line[pos + 1])) {
        buf += line[pos + 1];
        pos += 2;
        continue;
      }
      if (ch === "(") {
        depth += 1;
        buf += ch;
      } else if (ch === ")") {
        depth -= 1;
        if (depth > 0) buf += ch;
      } else {
        buf += ch;
      }
      pos += 1;
    }
    if (depth !== 0) return null;
    out.push([key, buf]);
    if (pos < line.length && line[pos] !== " ") return null;
  }
  return out.length > 0 ? out : null;
}

function splitBasic(key: string, content: string): { label: string; value: string } {
  const defaultLabel = Object.prototype.hasOwnProperty.call(DEFAULT_BASIC_LABELS, key)
    ? DEFAULT_BASIC_LABELS[key]
    : key;
  for (let index = 0; index < content.length; index += 1) {
    const ch = content[index];
    if (ch === ":" || ch === "：") {
      const label = content.slice(0, index).trim();
      if (label) return { label, value: content.slice(index + 1).trim() };
      break;
    }
  }
  return { label: defaultLabel, value: content.trim() };
}

export function parseResumeSource(source: string): ResumeDocument {
  const doc: ResumeDocument = { basicFields: [], headline: "", summary: [], sections: [] };
  let section: ResumeSection | null = null;
  let entry: ResumeEntry | null = null;

  const addPlain = (text: string) => {
    const value = text.trim();
    if (section === null) {
      doc.summary.push(value);
    } else {
      const block: ResumeBlock = { kind: "paragraph", level: 1, text: value };
      (entry !== null ? entry.blocks : section.blocks).push(block);
    }
  };

  const lines = (source ?? "").replace(/\r\n/g, "\n").replace(/\r/g, "\n").split("\n");
  for (const raw of lines) {
    const line = raw.replace(/\s+$/, "");
    if (!line.trim()) continue;
    if (
      line.startsWith("\\") &&
      (line.slice(1).startsWith("@[") ||
        line.slice(1).startsWith("::") ||
        line.slice(1).startsWith("# ") ||
        line.slice(1).startsWith("- ") ||
        line.slice(1).startsWith("\\"))
    ) {
      addPlain(line.slice(1));
      continue;
    }
    if (line.startsWith("::")) {
      const match = SECTION_RE.exec(line);
      if (match) {
        const key = match[1];
        const title = (match[2] ?? "").trim() || defaultModuleTitle(key);
        section = { key, title, entries: [], blocks: [] };
        entry = null;
        doc.sections.push(section);
      } else {
        addPlain(line);
      }
      continue;
    }
    if (section === null) {
      if (line.startsWith("# ")) {
        const text = line.slice(2).trim();
        if (!doc.headline) {
          doc.headline = text;
        } else {
          doc.summary.push(text);
        }
        continue;
      }
      if (line.startsWith("@[")) {
        const parsed = parseDirectives(line);
        if (parsed !== null) {
          for (const [key, value] of parsed) {
            const basic = splitBasic(key, value);
            doc.basicFields.push({ key, label: basic.label, value: basic.value });
          }
          continue;
        }
      }
      doc.summary.push(line.trim());
      continue;
    }
    if (line.startsWith("@[")) {
      const parsed = parseDirectives(line);
      if (parsed !== null) {
        entry = {
          fields: parsed.map(([key, value]) => ({ key, value: value.trim() })),
          blocks: [],
        };
        section.entries.push(entry);
        continue;
      }
    }
    const bullet = BULLET_RE.exec(line);
    if (bullet) {
      const block: ResumeBlock = {
        kind: "bullet",
        level: bullet[1].length >= 2 ? 2 : 1,
        text: bullet[2],
      };
      (entry !== null ? entry.blocks : section.blocks).push(block);
      continue;
    }
    addPlain(line);
  }
  return doc;
}

function serializeBlock(block: ResumeBlock): string | null {
  const text = inlineText(block.text);
  if (!text) return null;
  if (block.kind === "bullet") {
    return `${block.level >= 2 ? "  " : ""}- ${text}`;
  }
  return escapeLine(text);
}

function serializeEntry(entry: ResumeEntry): string[] {
  const lines: string[] = [];
  const cleanedFields = entry.fields.map((field) => ({
    key: safeKey(field.key, "field"),
    value: inlineText(field.value),
  }));
  const hasValue = cleanedFields.some((field) => field.value !== "");
  const fieldsToWrite = hasValue
    ? cleanedFields.filter((field) => field.value !== "")
    : cleanedFields;
  if (fieldsToWrite.length === 0 && entry.blocks.length > 0) {
    fieldsToWrite.push({ key: "entry", value: "" });
  }
  if (fieldsToWrite.length > 0) {
    lines.push(
      fieldsToWrite
        .map((field) => `@[${field.key}](${escapeDirective(field.value)})`)
        .join(" ")
    );
  }
  for (const block of entry.blocks) {
    const line = serializeBlock(block);
    if (line !== null) lines.push(line);
  }
  return lines;
}

export function serializeResumeDocument(doc: ResumeDocument): string {
  const blocks: string[][] = [];

  const basicLines: string[] = [];
  for (const field of doc.basicFields) {
    const rawLabel = inlineText(field.label);
    const rawValue = inlineText(field.value);
    if (!rawLabel && !rawValue) continue;
    const key = safeKey(field.key, "field");
    const label =
      rawLabel ||
      (Object.prototype.hasOwnProperty.call(DEFAULT_BASIC_LABELS, key)
        ? DEFAULT_BASIC_LABELS[key]
        : key);
    const content = escapeDirective(`${label}: ${rawValue}`);
    basicLines.push(`@[${key}](${content})`);
  }
  if (basicLines.length > 0) blocks.push(basicLines);

  const headline = inlineText(doc.headline);
  if (headline) blocks.push([`# ${headline}`]);

  const summaryLines = doc.summary.map((paragraph) => inlineText(paragraph)).filter(Boolean).map(escapeLine);
  if (summaryLines.length > 0) blocks.push(summaryLines);

  for (const section of doc.sections) {
    const key = safeKey(section.key, "section");
    const defaultTitle = defaultModuleTitle(key);
    const title = inlineText(section.title);
    const lines: string[] = [title && title !== defaultTitle ? `::${key} ${title}` : `::${key}`];

    for (const block of section.blocks) {
      const line = serializeBlock(block);
      if (line !== null) lines.push(line);
    }
    let firstEntry = true;
    for (const entry of section.entries) {
      const entryLines = serializeEntry(entry);
      if (entryLines.length === 0) continue;
      if (!firstEntry) lines.push("");
      lines.push(...entryLines);
      firstEntry = false;
    }
    blocks.push(lines);
  }

  if (blocks.length === 0) return "";
  return `${blocks.map((block) => block.join("\n")).join("\n\n")}\n`;
}

export function isResumeDocumentEmpty(doc: ResumeDocument): boolean {
  if (doc.basicFields.some((field) => field.value.trim() !== "")) return false;
  if (doc.headline.trim() !== "") return false;
  if (doc.summary.some((paragraph) => paragraph.trim() !== "")) return false;
  if (doc.sections.length > 0) return false;
  return true;
}

function splitInlineSegments(text: string): InlineSegment[] {
  const segments: InlineSegment[] = [];
  const tokenRe = /\*\*(.+?)\*\*|`([^`]+)`|==([^=]+)==/g;
  let last = 0;
  let match: RegExpExecArray | null;
  while ((match = tokenRe.exec(text)) !== null) {
    if (match.index > last) {
      segments.push({ text: text.slice(last, match.index), bold: false });
    }
    if (match[1] !== undefined) {
      segments.push({ text: match[1], bold: true });
    } else if (match[2] !== undefined) {
      segments.push({ text: match[2], bold: false, code: true });
    } else {
      segments.push({ text: match[3], bold: false, highlight: true });
    }
    last = match.index + match[0].length;
  }
  if (last < text.length) {
    segments.push({ text: text.slice(last), bold: false });
  }
  return segments;
}

function splitLeadingLabel(text: string): { label: string; rest: string } | null {
  const colonIndex = text.indexOf("：");
  if (colonIndex <= 0 || colonIndex > 8) return null;
  const labelPart = text.slice(0, colonIndex);
  if (labelPart.includes("*") || labelPart.includes("`") || labelPart.includes("=")) return null;
  return { label: text.slice(0, colonIndex + 1), rest: text.slice(colonIndex + 1) };
}

/** 把段落或要点文本拆成普通/粗体/等宽/高亮片段：开头的短 `标签：` 与配对的 `**粗体**`、反引号等宽、`==高亮==` 生效，未配对的记号按普通文本。 */
export function parseInlineSegments(text: string): InlineSegment[] {
  const segments: InlineSegment[] = [];
  const leading = splitLeadingLabel(text);
  let content = text;
  if (leading) {
    segments.push({ text: leading.label, bold: true });
    content = leading.rest;
  }
  segments.push(...splitInlineSegments(content));
  return segments;
}
