"use client";

import {
  forwardRef,
  useEffect,
  useImperativeHandle,
  useRef,
  useState,
} from "react";
import {
  ArrowDown,
  ArrowUp,
  Building2,
  Copy,
  GraduationCap,
  ImagePlus,
  Plus,
  Scissors,
  Trash2,
  UserRound,
} from "lucide-react";
import { CompanyLogoPicker } from "@/components/company-logo-picker";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  DEFAULT_BASIC_LABELS,
  FIELD_LABELS,
  basicKeyForLabel,
  defaultModuleTitle,
  type BasicField,
  type BlockKind,
  type EntryField,
  type QuickModule,
  type ResumeBlock,
  type ResumeDocument,
  type ResumeEntry,
  type ResumeSection,
  getModuleType,
} from "@/lib/resume-source";
import {
  SCHOOL_TAG_PRESETS,
  parseSchoolTags,
  resolveSchoolTags,
  sortSchoolTags,
} from "@/lib/school-tags";

export type FieldSpec = { key: string; label: string };

const EDUCATION_FIELDS: ReadonlyArray<FieldSpec> = [
  { key: "school", label: "学校" },
  { key: "major", label: "专业" },
  { key: "degree", label: "学历" },
  { key: "time", label: "时间" },
];

const EXPERIENCE_FIELDS: ReadonlyArray<FieldSpec> = [
  { key: "organization", label: "组织" },
  { key: "project", label: "项目" },
  { key: "role", label: "角色" },
  { key: "time", label: "时间" },
];

const SEMANTIC_TEMPLATES: Record<string, ReadonlyArray<FieldSpec>> = {
  education: EDUCATION_FIELDS,
  internship_experience: EXPERIENCE_FIELDS,
  work_experience: EXPERIENCE_FIELDS,
  project_experience: EXPERIENCE_FIELDS,
  campus_experience: EXPERIENCE_FIELDS,
  research_experience: EXPERIENCE_FIELDS,
  other_experience: EXPERIENCE_FIELDS,
};

export function entryFieldTemplate(sectionKey: string): ReadonlyArray<FieldSpec> | null {
  return SEMANTIC_TEMPLATES[sectionKey] ?? null;
}

/** 与预览 `values.set()` 口径一致：同 key 多值取最后一个。 */
function lastFieldValue(fields: EntryField[], key: string): string {
  for (let index = fields.length - 1; index >= 0; index -= 1) {
    if (fields[index].key === key) return fields[index].value;
  }
  return "";
}

function preferredEntryKeys(sectionKey: string): string[] {
  return entryFieldTemplate(sectionKey)?.map((spec) => spec.key) ?? [];
}

function nextBasicKey(fields: BasicField[]): string {
  let index = 1;
  while (fields.some((field) => field.key === `extra_${index}`)) index += 1;
  return `extra_${index}`;
}

function nextEntryFieldKey(entryFields: EntryField[], sectionKey: string): string {
  const preferred = preferredEntryKeys(sectionKey);
  for (const key of preferred) {
    if (!entryFields.some((field) => field.key === key)) return key;
  }
  let index = 1;
  while (entryFields.some((field) => field.key === `field_${index}`)) index += 1;
  return `field_${index}`;
}

function newEntry(sectionKey: string): ResumeEntry {
  const preferred = preferredEntryKeys(sectionKey);
  const fields =
    preferred.length > 0
      ? preferred.map((key) => ({ key, value: "" }))
      : [{ key: "title", value: "" }];
  return { fields, blocks: [] };
}

function entrySummary(
  entry: ResumeEntry,
  template: ReadonlyArray<FieldSpec> | null
): string | null {
  if (!template) return null;
  const parts = template
    .map(({ key }) => lastFieldValue(entry.fields, key).trim())
    .filter(Boolean);
  return parts.join(" · ") || null;
}

/** 模板字段按模板顺序取末值，重复模板 key 的其余项与模板外字段一并保留，避免编辑即丢字段。 */
function splitEntryFields(
  entry: ResumeEntry,
  template: ReadonlyArray<FieldSpec>
): { templateFields: EntryField[]; extraFields: EntryField[] } {
  const keys = new Set(template.map((spec) => spec.key));
  const seen = new Set<string>();
  const extraFields: EntryField[] = [];
  for (const field of entry.fields) {
    if (!keys.has(field.key) || seen.has(field.key)) {
      extraFields.push(field);
    } else {
      seen.add(field.key);
    }
  }
  return {
    templateFields: template.map(({ key }) => ({ key, value: lastFieldValue(entry.fields, key) })),
    extraFields,
  };
}

function nextExtraFieldKey(fields: EntryField[]): string {
  let index = 1;
  while (fields.some((field) => field.key === `field_${index}`)) index += 1;
  return `field_${index}`;
}

function withTemplateFieldValue(
  entry: ResumeEntry,
  template: ReadonlyArray<FieldSpec>,
  key: string,
  value: string
): ResumeEntry {
  const { extraFields } = splitEntryFields(entry, template);
  const templateFields: EntryField[] = template
    .map(({ key: fieldKey }) => ({
      key: fieldKey,
      value: fieldKey === key ? value : lastFieldValue(entry.fields, fieldKey),
    }))
    .filter((field) => field.value.trim() !== "");
  return { ...entry, fields: [...templateFields, ...extraFields.map((field) => ({ ...field }))] };
}

function withExtraFields(
  entry: ResumeEntry,
  template: ReadonlyArray<FieldSpec>,
  extraFields: EntryField[]
): ResumeEntry {
  const templateKeys = new Set(template.map((spec) => spec.key));
  const usedKeys = new Set<string>(templateKeys);
  const safeExtraFields: EntryField[] = [];
  for (const field of extraFields) {
    if (!templateKeys.has(field.key) && !usedKeys.has(field.key)) {
      safeExtraFields.push(field);
      usedKeys.add(field.key);
    } else {
      const safeKey = nextExtraFieldKey([...safeExtraFields, ...extraFields]);
      safeExtraFields.push({ ...field, key: safeKey });
      usedKeys.add(safeKey);
    }
  }
  const { templateFields } = splitEntryFields(entry, template);
  return {
    ...entry,
    fields: [...templateFields.filter((field) => field.value.trim() !== ""), ...safeExtraFields],
  };
}

/** 自动增高文本域：内容变化时按滚动高度撑开，避免被固定行高截断。 */
function AutoTextarea({
  value,
  onChange,
  onKeyDown,
  onPaste,
  disabled,
  placeholder,
  ariaLabel,
  className,
}: {
  value: string;
  onChange: (value: string) => void;
  onKeyDown?: (event: React.KeyboardEvent<HTMLTextAreaElement>) => void;
  onPaste?: (event: React.ClipboardEvent<HTMLTextAreaElement>) => void;
  disabled?: boolean;
  placeholder?: string;
  ariaLabel?: string;
  className?: string;
}) {
  const ref = useRef<HTMLTextAreaElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el || disabled) return;
    el.style.height = "auto";
    el.style.height = `${el.scrollHeight}px`;
  }, [value, disabled]);
  return (
    <textarea
      ref={ref}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      onKeyDown={onKeyDown}
      onPaste={onPaste}
      disabled={disabled}
      placeholder={placeholder}
      aria-label={ariaLabel}
      spellCheck={false}
      className={`w-full min-h-[44px] text-xs border-0 bg-transparent px-0 resize-none outline-none focus-visible:ring-0 ${className ?? ""}`}
    />
  );
}

interface BlocksEditorProps {
  blocks: ResumeBlock[];
  onChange: (blocks: ResumeBlock[]) => void;
  readOnly: boolean;
}

/** 保留给文本类模块（self_evaluation）使用：仅段落，无类型/级别下拉。 */
function BlocksEditor({ blocks, onChange, readOnly }: BlocksEditorProps) {
  const updateBlock = (index: number, patch: Partial<ResumeBlock>) => {
    onChange(blocks.map((block, i) => (i === index ? { ...block, ...patch } : block)));
  };

  const addBlock = () => {
    onChange([...blocks, { kind: "paragraph" as BlockKind, level: 1, text: "" }]);
  };

  return (
    <div className="space-y-2">
      {blocks.map((block, index) => (
        <div key={index} className="flex items-start gap-1.5">
          <AutoTextarea
            value={block.text}
            onChange={(value) => updateBlock(index, { text: value })}
            disabled={readOnly}
            ariaLabel={block.kind === "bullet" ? "要点文本" : "段落文本"}
            placeholder={block.kind === "bullet" ? "要点文本" : "段落文本"}
            className="min-h-[44px] flex-1"
          />
          <Button
            type="button"
            variant="ghost"
            size="icon"
            disabled={readOnly}
            aria-label="删除段落"
            onClick={() => onChange(blocks.filter((_, i) => i !== index))}
            className="shrink-0 text-slate-400 hover:text-red-600"
          >
            <Trash2 className="h-3.5 w-3.5" />
          </Button>
        </div>
      ))}
      <div className="flex gap-1.5">
        <Button
          type="button"
          variant="outline"
          size="sm"
          disabled={readOnly}
          onClick={addBlock}
          className="h-7 gap-1 px-2 text-xs"
        >
          <Plus className="h-3 w-3" aria-hidden />
          添加段落
        </Button>
      </div>
    </div>
  );
}

function entryFieldValue(fields: EntryField[], key: string): string {
  return fields.find((field) => field.key === key)?.value.trim() ?? "";
}

function SchoolTagsEditor({
  fields,
  onChange,
  readOnly,
}: {
  fields: EntryField[];
  onChange: (fields: EntryField[]) => void;
  readOnly: boolean;
}) {
  const school = entryFieldValue(fields, "school");
  const tagsField = fields.find((field) => field.key === "tags");
  const manualRaw = tagsField?.value.trim() ?? "";
  const isManual = manualRaw !== "";
  const autoTags = resolveSchoolTags(school);
  const effectiveTags = isManual ? parseSchoolTags(manualRaw) : autoTags;

  const writeTags = (nextTags: string[]) => {
    const cleaned = sortSchoolTags(nextTags);
    const existingIndex = fields.findIndex((field) => field.key === "tags");
    const shouldClear =
      cleaned.length === 0 || cleaned.join("、") === autoTags.join("、");
    if (shouldClear) {
      if (existingIndex >= 0) {
        onChange(fields.filter((_, index) => index !== existingIndex));
      }
      return;
    }
    const value = cleaned.join("、");
    if (existingIndex >= 0) {
      onChange(
        fields.map((field, index) =>
          index === existingIndex ? { ...field, value } : field
        )
      );
    } else {
      onChange([...fields, { key: "tags", value }]);
    }
  };

  const toggleTag = (tag: string) => {
    const next = effectiveTags.includes(tag)
      ? effectiveTags.filter((item) => item !== tag)
      : [...effectiveTags, tag];
    writeTags(next);
  };

  const presetTags: string[] = [...SCHOOL_TAG_PRESETS];
  const extraTags = effectiveTags.filter((tag) => !presetTags.includes(tag));
  const allTags = [...presetTags, ...extraTags];

  return (
    <div className="flex flex-wrap items-center gap-1.5">
      <span className="text-xs text-slate-500">学校标签</span>
      {allTags.map((tag) => {
        const active = effectiveTags.includes(tag);
        return (
          <button
            key={tag}
            type="button"
            disabled={readOnly}
            aria-pressed={active}
            onClick={() => toggleTag(tag)}
            className={`rounded-[3px] border px-1.5 py-0.5 text-[11px] font-medium leading-tight transition disabled:cursor-default ${
              active
                ? "border-link/40 bg-link-soft/60 text-link"
                : "border-slate-200 bg-white text-slate-400 hover:border-slate-300 hover:text-slate-600"
            }`}
          >
            {tag}
          </button>
        );
      })}
      {isManual && !readOnly && (
        <button
          type="button"
          onClick={() => writeTags(autoTags)}
          className="text-[11px] text-slate-400 underline-offset-2 hover:text-slate-600 hover:underline"
        >
          恢复自动识别
        </button>
      )}
      <span className="text-[11px] text-slate-400">
        {isManual ? "手动设置" : school ? "根据学校自动识别" : "填写学校后自动识别"}
      </span>
    </div>
  );
}

function EntryLogoControl({
  fields,
  onChange,
  readOnly,
  iconKind,
}: {
  fields: EntryField[];
  onChange: (fields: EntryField[]) => void;
  readOnly: boolean;
  iconKind: "school" | "organization" | "project";
}) {
  const [pickerOpen, setPickerOpen] = useState(false);
  const logo = entryFieldValue(fields, "logo");
  const suggestedName =
    iconKind === "school"
      ? entryFieldValue(fields, "school")
      : entryFieldValue(fields, "organization") || entryFieldValue(fields, "project");

  const writeLogo = (value: string) => {
    const index = fields.findIndex((field) => field.key === "logo");
    if (!value) {
      if (index >= 0) onChange(fields.filter((_, i) => i !== index));
      return;
    }
    if (index >= 0) {
      onChange(fields.map((field, i) => (i === index ? { ...field, value } : field)));
    } else {
      onChange([...fields, { key: "logo", value }]);
    }
  };

  const FallbackIcon = iconKind === "school" ? GraduationCap : Building2;

  return (
    <div className="flex flex-wrap items-center gap-2">
      <span className="text-xs text-slate-500">图标</span>
      <span className="flex h-8 min-w-[32px] max-w-[132px] shrink-0 items-center justify-center overflow-hidden rounded-md border border-slate-200 bg-white px-1">
        {logo ? (
          // eslint-disable-next-line @next/next/no-img-element -- 选中的 Logo 可能是外链或上传地址
          <img src={logo} alt="当前 Logo 预览" className="h-5 w-auto max-w-full object-contain" />
        ) : (
          <FallbackIcon aria-hidden className="h-4 w-4 text-slate-400" />
        )}
      </span>
      <Button
        type="button"
        variant="outline"
        size="sm"
        disabled={readOnly}
        onClick={() => setPickerOpen(true)}
        aria-label="选择或上传 Logo"
        className="h-7 gap-1 px-2 text-xs"
      >
        <ImagePlus className="h-3 w-3" aria-hidden />
        {logo ? "更换 Logo" : "选择 Logo"}
      </Button>
      {logo && (
        <Button
          type="button"
          variant="ghost"
          size="sm"
          disabled={readOnly}
          onClick={() => writeLogo("")}
          className="h-7 px-2 text-xs text-slate-500 hover:text-red-600"
        >
          清除 Logo
        </Button>
      )}
      <CompanyLogoPicker
        open={pickerOpen}
        onOpenChange={setPickerOpen}
        onSelect={(url) => {
          writeLogo(url);
          setPickerOpen(false);
        }}
        suggestedName={suggestedName}
      />
    </div>
  );
}

/** 基本信息区：删除按钮仅 hover/focus 显示，值宽度自适应，超长值 hover 显示完整。 */
function BasicInfoSection({
  doc,
  onChange,
  readOnly,
}: {
  doc: ResumeDocument;
  onChange: (next: ResumeDocument) => void;
  readOnly: boolean;
}) {
  const updateBasicLabel = (index: number, label: string) => {
    const basicFields = doc.basicFields.map((field, i) => {
      if (i !== index) return field;
      let key = field.key;
      if (field.key.startsWith("extra_")) {
        const mapped = basicKeyForLabel(label);
        if (mapped) key = mapped;
      }
      return { ...field, key, label };
    });
    onChange({ ...doc, basicFields });
  };

  const updateBasicValue = (index: number, value: string) => {
    const basicFields = doc.basicFields.map((field, i) =>
      i === index ? { ...field, value } : field
    );
    onChange({ ...doc, basicFields });
  };

  const removeBasicField = (index: number) => {
    onChange({
      ...doc,
      basicFields: doc.basicFields.filter((_, i) => i !== index),
    });
  };

  const addBasicField = () => {
    const field: BasicField = {
      key: nextBasicKey(doc.basicFields),
      label: "",
      value: "",
    };
    onChange({ ...doc, basicFields: [...doc.basicFields, field] });
  };

  return (
    <section className="rounded-xl border border-slate-200/70 bg-white p-4 shadow-level-1">
      <div className="flex items-center gap-2">
        <UserRound className="h-4 w-4 text-link" aria-hidden />
        <h3 className="text-[15px] font-semibold text-slate-900">基本信息</h3>
      </div>
      {doc.basicFields.length === 0 ? (
        <p className="mt-3 text-xs text-slate-500">还没有基本信息项。</p>
      ) : (
        <div className="mt-3 grid gap-2 sm:grid-cols-2">
          {doc.basicFields.map((field, index) => (
            <div
              key={index}
              className="flex items-center gap-1 rounded-md bg-hairline-soft px-2.5 py-1.5 group"
            >
              <Input
                value={field.label}
                onChange={(event) => updateBasicLabel(index, event.target.value)}
                disabled={readOnly}
                aria-label="标签"
                placeholder={DEFAULT_BASIC_LABELS[field.key] ?? field.key}
                className="h-6 w-[4.5rem] shrink-0 border-0 bg-transparent px-0 text-xs text-slate-500 shadow-none focus-visible:ring-0"
                title={field.label}
              />
              <Input
                value={field.value}
                onChange={(event) => updateBasicValue(index, event.target.value)}
                disabled={readOnly}
                aria-label="值"
                placeholder="值"
                className="h-6 min-w-0 flex-1 border-0 bg-transparent px-0 text-sm text-slate-800 shadow-none focus-visible:ring-0"
                title={field.value}
              />
              <Button
                type="button"
                variant="ghost"
                size="icon"
                disabled={readOnly}
                aria-label="删除信息项"
                onClick={() => removeBasicField(index)}
                className="shrink-0 opacity-0 group-hover:opacity-100 focus-within:opacity-100 text-slate-400 hover:bg-transparent hover:text-red-600 transition-opacity"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </Button>
            </div>
          ))}
        </div>
      )}
      <Button
        type="button"
        variant="outline"
        size="sm"
        disabled={readOnly}
        aria-label="添加信息项"
        onClick={addBasicField}
        className="mt-3 h-7 gap-1 rounded-md border-0 bg-link-soft/60 px-2.5 text-xs text-link-deep hover:bg-link-soft"
      >
        <Plus className="h-3 w-3" aria-hidden />
        信息项
      </Button>
    </section>
  );
}

/** 文本类模块（self_evaluation）：仅模块级段落，无条目卡片与要点下拉。 */
function ParagraphEditor({
  blocks,
  onChange,
  readOnly,
}: {
  blocks: ResumeBlock[];
  onChange: (blocks: ResumeBlock[]) => void;
  readOnly: boolean;
}) {
  return (
    <div className="space-y-2">
      <BlocksEditor blocks={blocks} onChange={onChange} readOnly={readOnly} />
    </div>
  );
}

/** 标签类模块（skills）：技能标签芯片 + 输入框，无条目和要点下拉。 */
function TagsEditor({
  entry,
  onChange,
  readOnly,
}: {
  entry: ResumeEntry;
  onChange: (entry: ResumeEntry) => void;
  readOnly: boolean;
}) {
  const [newTag, setNewTag] = useState("");

  const writeFields = (fields: EntryField[]) => {
    onChange({ ...entry, fields });
  };

  const addTag = () => {
    const trimmed = newTag.trim();
    if (!trimmed) return;
    if (entry.fields.some((field) => field.value === trimmed)) {
      setNewTag("");
      return;
    }
    writeFields([...entry.fields, { key: "skill", value: trimmed }]);
    setNewTag("");
  };

  const removeTag = (index: number) => {
    writeFields(entry.fields.filter((_, i) => i !== index));
  };

  const honorKeywords = ["奖学金", "竞赛", "奖"];
  const hasHonorKeyword = entry.fields.some((field) =>
    honorKeywords.some((kw) => field.value.includes(kw))
  );

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-1.5">
        {entry.fields.map((field, index) => (
          <div key={index} className="flex items-center gap-1 group">
            <span
              className="rounded-[3px] border border-link/40 bg-link-soft/60 px-1.5 py-0.5 text-[11px] font-medium text-link truncate max-w-[200px]"
              title={field.value}
            >
              {field.value}
            </span>
            <Button
              type="button"
              variant="ghost"
              size="icon"
              disabled={readOnly}
              aria-label="删除技能"
              onClick={() => removeTag(index)}
              className="shrink-0 opacity-0 group-hover:opacity-100 focus-within:opacity-100 text-slate-400 hover:text-red-600 transition-opacity"
            >
              <Trash2 className="h-3.5 w-3.5" />
            </Button>
          </div>
        ))}
        {!readOnly && (
          <div className="flex items-center gap-1.5 flex-1 min-w-0">
            <Input
              value={newTag}
              onChange={(event) => setNewTag(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") addTag();
              }}
              disabled={readOnly}
              placeholder="输入技能标签，回车添加"
              className="h-7 min-w-0 flex-1 text-xs"
            />
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={readOnly}
              onClick={addTag}
              className="h-7 gap-1 px-2 text-xs"
            >
              <Plus className="h-3 w-3" aria-hidden />
              添加
            </Button>
          </div>
        )}
      </div>
      {hasHonorKeyword && !readOnly && (
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={() => {
            window.confirm(
              "检测到该技能项包含“奖学金/竞赛/奖”等关键词，建议将其内容迁移到“荣誉奖项”模块。原技能项会保留，不会自动删除。"
            );
          }}
          className="h-7 gap-1 px-2 text-xs text-link border-link/40 hover:bg-link-soft/60"
        >
          迁移到荣誉奖项
        </Button>
      )}
      <p className="text-[11px] text-slate-400">
        专业技能仅放置技能标签/技能描述。如出现“奖学金/竞赛/奖”，可点击上方按钮迁移到荣誉奖项模块（原内容保留，不自动删除）。
      </p>
    </div>
  );
}

/** 条目内要点编辑器：默认项目符号，无常驻“要点/一级”下拉，文本区占满并自动增高。 */
/** Strip leading bullet prefixes (•, -, *, digits.) for paste-splitting. */
const BULLET_PREFIX_RE = /^([•\-*\u2022\u25aa\u25e6\u25cf\u25cb\u2014\d+[.)、])\s*/;
function stripBulletPrefix(line: string): string {
  return line.replace(BULLET_PREFIX_RE, "").trim();
}

function BulletListEditor({
  blocks,
  onChange,
  readOnly,
}: {
  blocks: ResumeBlock[];
  onChange: (blocks: ResumeBlock[]) => void;
  readOnly: boolean;
}) {
  const [hoverIndex, setHoverIndex] = useState<number | null>(null);

  const updateBlock = (index: number, patch: Partial<ResumeBlock>) => {
    onChange(blocks.map((block, i) => (i === index ? { ...block, ...patch } : block)));
  };

  const addBlockAfter = (index: number) => {
    onChange([
      ...blocks.slice(0, index + 1),
      { kind: "bullet" as BlockKind, level: 1, text: "" },
      ...blocks.slice(index + 1),
    ]);
  };

  const removeBlock = (index: number) => {
    onChange(blocks.filter((_, i) => i !== index));
  };

  const mergeToPrevious = (index: number) => {
    if (index <= 0) return;
    const prev = blocks[index - 1].text;
    const curr = blocks[index].text;
    onChange(
      blocks.map((block, i) => {
        if (i === index - 1) return { ...block, text: `${prev} ${curr}`.trim() };
        if (i === index) return null;
        return block;
      }) as ResumeBlock[]
    );
  };

  const splitBlockIntoBullets = (index: number) => {
    const block = blocks[index];
    if (!block) return;
    const lines = block.text
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter((line) => line !== "");
    if (lines.length <= 1) return;
    onChange([
      ...blocks.slice(0, index),
      ...lines.map((text) => ({ kind: "bullet" as BlockKind, level: block.level, text })),
      ...blocks.slice(index + 1),
    ]);
  };

  const setLevel = (index: number, level: 1 | 2) => {
    updateBlock(index, { level });
  };

  const onPaste = (event: React.ClipboardEvent<HTMLTextAreaElement>, index: number) => {
    if (readOnly) return;
    event.preventDefault();
    const text = event.clipboardData.getData("text");
    if (!text) return;
    const lines = text.split(/\r?\n/).filter((line) => line.trim() !== "");
    if (lines.length === 0) return;
    const bullets = lines.map((line) => ({
      kind: "bullet" as BlockKind,
      level: 1 as 1 | 2,
      text: stripBulletPrefix(line),
    }));
    if (blocks[index].text.trim() === "") {
      // 当前行为空：替换当前行，其余插入之后
      const next = [
        ...blocks.slice(0, index),
        bullets[0],
        ...bullets.slice(1),
        ...blocks.slice(index + 1),
      ];
      onChange(next);
    } else {
      // 当前行非空：插入当前行之后
      onChange([
        ...blocks.slice(0, index + 1),
        ...bullets,
        ...blocks.slice(index + 1),
      ]);
    }
  };

  const onKeyDown = (event: React.KeyboardEvent<HTMLTextAreaElement>, index: number) => {
    if (readOnly) return;
    if (event.key === "Enter") {
      event.preventDefault();
      addBlockAfter(index);
    } else if (event.key === "Backspace") {
      const el = event.currentTarget;
      const text = blocks[index].text;
      const isEmpty = text.trim() === "";
      const atStart = el.selectionStart === 0 && el.selectionEnd === 0;
      if (isEmpty && atStart && index > 0) {
        event.preventDefault();
        mergeToPrevious(index);
      }
    }
  };

  return (
    <div className="space-y-1">
      {blocks.map((block, index) => {
        const isHovered = hoverIndex === index;
        return (
          <div
            key={index}
            onMouseEnter={() => setHoverIndex(index)}
            onMouseLeave={() => setHoverIndex(null)}
            className="relative flex items-start gap-1.5 group"
          >
            {!readOnly && (
              <div
                className={`shrink-0 self-start mt-1.5 ${
                  isHovered || block.level >= 2 ? "opacity-100" : "opacity-0"
                } transition-opacity flex flex-col gap-0.5`}
              >
                <button
                  type="button"
                  onClick={() => setLevel(index, block.level === 2 ? 1 : 2)}
                  aria-label={block.level === 2 ? "升为一级要点" : "降为二级要点"}
                  className="h-5 w-5 rounded text-[10px] text-slate-400 hover:text-link hover:bg-link-soft/60 disabled:opacity-50"
                >
                  {block.level === 2 ? "↑" : "↓"}
                </button>
              </div>
            )}
            <div className="flex items-start gap-1.5 flex-1 min-w-0">
              <AutoTextarea
                value={block.text}
                onChange={(value) => updateBlock(index, { text: value })}
                onKeyDown={(event) => onKeyDown(event, index)}
                onPaste={(event) => onPaste(event, index)}
                disabled={readOnly}
                ariaLabel="要点文本"
                placeholder="要点文本"
                className="flex-1"
              />
              <div className="shrink-0 flex flex-col gap-0.5">
                {!readOnly && (
                  <>
                    <button
                      type="button"
                      onClick={() => addBlockAfter(index)}
                      aria-label="新增下一条要点"
                      className={`h-5 w-5 rounded text-[10px] text-slate-400 hover:text-link hover:bg-link-soft/60 ${
                        isHovered ? "opacity-100" : "opacity-0"
                      } transition-opacity`}
                    >
                      <Plus className="h-2.5 w-2.5" aria-hidden />
                    </button>
                    <button
                      type="button"
                      onClick={() => removeBlock(index)}
                      aria-label="删除要点"
                      className={`h-5 w-5 rounded text-[10px] text-slate-400 hover:text-red-600 hover:bg-red-50 ${
                        isHovered ? "opacity-100" : "opacity-0"
                      } transition-opacity`}
                    >
                      <Trash2 className="h-2.5 w-2.5" aria-hidden />
                    </button>
                    {index > 0 && (
                      <button
                        type="button"
                        onClick={() => mergeToPrevious(index)}
                        aria-label="合并到上一条"
                        className={`h-5 w-5 rounded text-[10px] text-slate-400 hover:text-link hover:bg-link-soft/60 ${
                          isHovered ? "opacity-100" : "opacity-0"
                        } transition-opacity`}
                      >
                        <Copy className="h-2.5 w-2.5" aria-hidden />
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => splitBlockIntoBullets(index)}
                      aria-label="拆分为多条要点"
                      className={`h-5 w-5 rounded text-[10px] text-slate-400 hover:text-link hover:bg-link-soft/60 ${
                        isHovered ? "opacity-100" : "opacity-0"
                      } transition-opacity`}
                    >
                      <Scissors className="h-2.5 w-2.5" aria-hidden />
                    </button>
                  </>
                )}
                {block.level >= 2 && (
                  <span className="mt-[0.4em] inline-block h-[4px] w-[4px] shrink-0 rounded-full border border-[#374151] opacity-50" aria-hidden />
                )}
              </div>
            </div>
          </div>
        );
      })}
      <div className="flex gap-1.5 pt-1">
        <Button
          type="button"
          variant="outline"
          size="sm"
          disabled={readOnly}
          onClick={() => addBlockAfter(blocks.length - 1)}
          className="h-7 gap-1 px-2 text-xs"
        >
          <Plus className="h-3 w-3" aria-hidden />
          添加要点
        </Button>
      </div>
    </div>
  );
}

/** 经历类模块的条目卡片：语义字段 + Logo + 学校标签 + 要点编辑，无模块级添加入口。 */
function EntryCard({
  sectionKey,
  entry,
  entryIndex,
  onChange,
  onRemoveEntry,
  readOnly,
}: {
  sectionKey: string;
  entry: ResumeEntry;
  entryIndex: number;
  onChange: (entry: ResumeEntry) => void;
  onRemoveEntry: () => void;
  readOnly: boolean;
}) {
  const template = entryFieldTemplate(sectionKey);
  const templateKeys = new Set(template?.map((spec) => spec.key) ?? []);
  const hasSchool =
    templateKeys.has("school") || entry.fields.some((field) => field.key === "school");
  const hasOrganization =
    templateKeys.has("organization") ||
    entry.fields.some((field) => field.key === "organization");
  const hasProject =
    templateKeys.has("project") || entry.fields.some((field) => field.key === "project");
  const logoKind: "school" | "organization" | "project" | null = hasSchool
    ? "school"
    : hasOrganization
      ? "organization"
      : hasProject
        ? "project"
        : null;
  const summary = entrySummary(entry, template);

  const updateFields = (fields: EntryField[]) => {
    onChange({ ...entry, fields });
  };

  const updateBlocks = (blocks: ResumeBlock[]) => {
    onChange({ ...entry, blocks });
  };

  const removeEntry = () => {
    const hasContent =
      entry.fields.some((field) => field.value.trim() !== "") ||
      entry.blocks.some((block) => block.text.trim() !== "");
    if (
      hasContent &&
      !window.confirm(
        `确定删除条目“${summary || `条目 ${entryIndex + 1}`}”吗？删除后可在顶部提示中撤销。`
      )
    ) {
      return;
    }
    onRemoveEntry();
  };

  return (
    <div className="space-y-2 rounded-md border border-slate-200 bg-slate-50 p-2.5 group">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-medium text-slate-600">
          {summary ?? `条目 ${entryIndex + 1}`}
        </span>
        <Button
          type="button"
          variant="ghost"
          size="sm"
          disabled={readOnly}
          aria-label="删除条目"
          onClick={removeEntry}
          className="shrink-0 opacity-0 group-hover:opacity-100 focus-within:opacity-100 h-7 px-2 text-xs text-red-600 hover:text-red-700 transition-opacity"
        >
          <Trash2 className="h-3.5 w-3.5" aria-hidden />
        </Button>
      </div>

      {(hasSchool || logoKind) && (
        <div className="space-y-1.5 rounded-md border border-slate-200 bg-white px-2 py-1.5">
          {hasSchool && (
            <SchoolTagsEditor
              fields={entry.fields}
              onChange={updateFields}
              readOnly={readOnly}
            />
          )}
          {logoKind && (
            <EntryLogoControl
              fields={entry.fields}
              iconKind={logoKind}
              onChange={updateFields}
              readOnly={readOnly}
            />
          )}
        </div>
      )}

      {template ? (
        <div className="space-y-1.5">
          <div className="grid gap-1.5 sm:grid-cols-2">
            {template.map(({ key, label }) => {
              const value = entry.fields.find((field) => field.key === key)?.value ?? "";
              return (
                <label key={key} className="flex items-center gap-1.5">
                  <span className="w-9 shrink-0 text-xs text-slate-500">{label}</span>
                  <Input
                    value={value}
                    onChange={(event) =>
                      updateFields(
                        withTemplateFieldValue(
                          { ...entry, fields: entry.fields },
                          template,
                          key,
                          event.target.value
                        ).fields
                      )
                    }
                    disabled={readOnly}
                    aria-label={label}
                    placeholder={label}
                    className="h-8 min-w-0 flex-1 text-xs"
                  />
                </label>
              );
            })}
          </div>
          <details className="rounded-md border border-slate-200 bg-white px-2 py-1.5">
            <summary className="cursor-pointer text-xs text-slate-500">
              其他字段 (
              {splitEntryFields(entry, template).extraFields.filter(
                (field) => field.value.trim() !== ""
              ).length}
              )
            </summary>
            <div className="mt-2 space-y-1.5">
              {splitEntryFields(entry, template).extraFields.map((field, extraIndex) => (
                <div key={extraIndex} className="flex flex-wrap items-start gap-1.5">
                  <Input
                    value={field.key}
                    onChange={(event) =>
                      updateFields(
                        withExtraFields(
                          { ...entry, fields: entry.fields },
                          template,
                          splitEntryFields(
                            { ...entry, fields: entry.fields },
                            template
                          ).extraFields.map((item, i) =>
                            i === extraIndex ? { ...item, key: event.target.value } : item
                          )
                        ).fields
                      )
                    }
                    disabled={readOnly}
                    aria-label="字段 key"
                    placeholder="key"
                    className="h-8 w-28 font-mono text-xs"
                  />
                  <Input
                    value={field.value}
                    onChange={(event) =>
                      updateFields(
                        withExtraFields(
                          { ...entry, fields: entry.fields },
                          template,
                          splitEntryFields(
                            { ...entry, fields: entry.fields },
                            template
                          ).extraFields.map((item, i) =>
                            i === extraIndex ? { ...item, value: event.target.value } : item
                          )
                        ).fields
                      )
                    }
                    disabled={readOnly}
                    aria-label="字段值"
                    placeholder={FIELD_LABELS[field.key] ?? "值"}
                    className="h-8 min-w-[140px] flex-1 text-xs"
                  />
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    disabled={readOnly}
                    aria-label="删除字段"
                    onClick={() =>
                      updateFields(
                        withExtraFields(
                          { ...entry, fields: entry.fields },
                          template,
                          splitEntryFields(
                            { ...entry, fields: entry.fields },
                            template
                          ).extraFields.filter((_, i) => i !== extraIndex)
                        ).fields
                      )
                    }
                    className="shrink-0 opacity-0 group-hover:opacity-100 focus-within:opacity-100 h-7 w-7 text-xs text-slate-500 hover:text-red-600 transition-opacity"
                  >
                    <Trash2 className="h-3 w-3" />
                  </Button>
                </div>
              ))}
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={readOnly}
                onClick={() =>
                  updateFields(
                    withExtraFields(
                      { ...entry, fields: entry.fields },
                      template,
                      [
                        ...splitEntryFields(
                          { ...entry, fields: entry.fields },
                          template
                        ).extraFields,
                        { key: nextExtraFieldKey(entry.fields), value: "" },
                      ]
                    ).fields
                  )
                }
                className="h-7 gap-1 px-2 text-xs"
              >
                <Plus className="h-3 w-3" aria-hidden />
                添加字段
              </Button>
            </div>
          </details>
        </div>
      ) : (
        <div className="space-y-1.5">
          {entry.fields.map((field, fieldIndex) => (
            <div key={fieldIndex} className="flex flex-wrap items-start gap-1.5">
              <Input
                value={field.key}
                onChange={(event) =>
                  updateFields(
                    entry.fields.map((item, i) =>
                      i === fieldIndex ? { ...item, key: event.target.value } : item
                    )
                  )
                }
                disabled={readOnly}
                aria-label="字段 key"
                placeholder="key"
                className="h-8 w-28 font-mono text-xs"
              />
              <Input
                value={field.value}
                onChange={(event) =>
                  updateFields(
                    entry.fields.map((item, i) =>
                      i === fieldIndex ? { ...item, value: event.target.value } : item
                    )
                  )
                }
                disabled={readOnly}
                aria-label="字段值"
                placeholder={FIELD_LABELS[field.key] ?? "值"}
                className="h-8 min-w-[140px] flex-1 text-xs"
              />
              <Button
                type="button"
                variant="ghost"
                size="icon"
                disabled={readOnly}
                aria-label="删除字段"
                onClick={() =>
                  updateFields(entry.fields.filter((_, i) => i !== fieldIndex))
                }
                className="shrink-0 opacity-0 group-hover:opacity-100 focus-within:opacity-100 h-7 w-7 text-xs text-slate-500 hover:text-red-600 transition-opacity"
              >
                <Trash2 className="h-3 w-3" />
              </Button>
            </div>
          ))}
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={readOnly}
            onClick={() =>
              updateFields([
                ...entry.fields,
                { key: nextEntryFieldKey(entry.fields, sectionKey), value: "" },
              ])
            }
            className="h-7 gap-1 px-2 text-xs"
          >
            <Plus className="h-3 w-3" aria-hidden />
            添加字段
          </Button>
        </div>
      )}

      <div className="space-y-1.5 pt-1">
        <p className="text-xs text-slate-500">条目要点</p>
        <BulletListEditor
          blocks={entry.blocks}
          onChange={updateBlocks}
          readOnly={readOnly}
        />
      </div>
    </div>
  );
}

/** 模块卡片：模板徽章（不出现 ::key）、可折叠、悬停操作、摘要。 */
function SectionCard({
  section,
  sectionIndex,
  sectionKey,
  onSectionChange,
  onRemoveEntry,
  onRemoveSection,
  onMoveSection,
  readOnly,
  collapsed,
  onToggleCollapse,
}: {
  section: ResumeSection;
  sectionIndex: number;
  sectionKey: string;
  onSectionChange: (updater: (section: ResumeSection) => ResumeSection) => void;
  onRemoveEntry: (entryIndex: number) => void;
  onRemoveSection: (index: number) => void;
  onMoveSection: (index: number, delta: number) => void;
  readOnly: boolean;
  collapsed: boolean;
  onToggleCollapse: () => void;
}) {
  const moduleType = getModuleType(section);
  const isExperience = moduleType === "experience";
  const entryCount = section.entries.length;
  const firstEntryTime = isExperience && entryCount > 0 ? entryFieldValue(section.entries[0].fields, "time") : "";
  const firstSummary = isExperience && entryCount > 0 ? entrySummary(section.entries[0], entryFieldTemplate(sectionKey)) : null;

  const removeWithConfirm = () => {
    const hasContent =
      section.entries.length > 0 ||
      section.blocks.some((block) => block.text.trim() !== "");
    if (hasContent && !window.confirm(`确定删除模块“${section.title || defaultModuleTitle(section.key)}”吗？删除后可在顶部提示中撤销。`)) {
      return;
    }
    onRemoveSection(sectionIndex);
  };

  const defaultTitle = defaultModuleTitle(sectionKey);

  return (
    <div
      data-resume-section="true"
      className={`group/section space-y-3 rounded-xl border border-slate-200/70 bg-white p-4 shadow-level-1 ${
        collapsed ? "border-transparent" : ""
      }`}
    >
      <div className="flex flex-wrap items-end gap-2">
        <div className="min-w-[160px] flex-1 space-y-1">
          <label htmlFor={`resume-section-title-${sectionIndex}`} className="block text-xs text-slate-500">
            模块标题
          </label>
          <Input
            id={`resume-section-title-${sectionIndex}`}
            value={section.title}
            onChange={(event) =>
              onSectionChange((current) => ({ ...current, title: event.target.value }))
            }
            disabled={readOnly}
            placeholder={defaultTitle}
            className="h-8 text-xs"
          />
        </div>
        <span
          className="rounded bg-link/10 px-1.5 py-1 font-mono text-[11px] text-link-deep"
          title={defaultTitle}
        >
          {defaultTitle}
        </span>
        {!readOnly && (
          <button
            type="button"
            onClick={onToggleCollapse}
            aria-label={collapsed ? "展开模块" : "折叠模块"}
            className="h-7 w-7 rounded text-slate-400 hover:text-link flex items-center justify-center"
            title={collapsed ? "展开" : "折叠"}
          >
            {collapsed ? (
              <ArrowDown className="h-3.5 w-3.5" />
            ) : (
              <ArrowUp className="h-3.5 w-3.5" />
            )}
          </button>
        )}
        <div className="flex gap-1">
          {!readOnly && sectionIndex > 0 && (
            <Button
              type="button"
              variant="outline"
              size="icon"
              aria-label="上移模块"
              onClick={() => onMoveSection(sectionIndex, -1)}
              className="h-8 w-8 shrink-0 opacity-0 group-hover/section:opacity-100 focus-within:opacity-100 transition-opacity"
            >
              <ArrowUp className="h-3.5 w-3.5" />
            </Button>
          )}
          {!readOnly && (
            <Button
              type="button"
              variant="outline"
              size="icon"
              aria-label="下移模块"
              onClick={() => onMoveSection(sectionIndex, 1)}
              className="h-8 w-8 shrink-0 opacity-0 group-hover/section:opacity-100 focus-within:opacity-100 transition-opacity"
            >
              <ArrowDown className="h-3.5 w-3.5" />
            </Button>
          )}
          <Button
            type="button"
            variant="ghost"
            size="icon"
            disabled={readOnly}
            aria-label="删除模块"
            onClick={removeWithConfirm}
            className="shrink-0 opacity-0 group-hover/section:opacity-100 focus-within:opacity-100 h-8 w-8 text-red-600 hover:text-red-700 transition-opacity"
          >
            <Trash2 className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>

      {collapsed ? (
        <div className="rounded-md border border-slate-200/50 bg-canvas px-3 py-2 text-xs text-slate-500 space-y-0.5">
          <div className="font-semibold text-slate-700">
            {section.title || defaultTitle}
          </div>
          <div className="flex items-center gap-1.5">
            <span>共 {entryCount} 条</span>
            {firstEntryTime && <span>— {firstEntryTime}</span>}
          </div>
          {firstSummary && <span>{firstSummary}</span>}
        </div>
      ) : (
        <div className="space-y-3">
          {moduleType === "text" ? (
            <div className="space-y-1.5">
              <p className="text-xs text-slate-500">简介段落</p>
              <ParagraphEditor
                blocks={section.blocks}
                onChange={(blocks) =>
                  onSectionChange((current) => ({ ...current, blocks }))
                }
                readOnly={readOnly}
              />
            </div>
          ) : null}

          {moduleType === "tags" ? (
            <TagsEditor
              entry={section.entries[0] ?? { fields: [], blocks: [] }}
              onChange={(entry) =>
                onSectionChange((current) => ({
                  ...current,
                  entries: entry.fields.length > 0 ? [entry] : [],
                }))
              }
              readOnly={readOnly}
            />
          ) : null}

          {isExperience ? (
            <div className="space-y-2">
              <div className="flex items-center justify-between gap-2">
                <p className="text-xs text-slate-500">条目</p>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={readOnly}
                  onClick={() =>
                    onSectionChange((current) => ({
                      ...current,
                      entries: [...current.entries, newEntry(current.key)],
                    }))
                  }
                  className="h-7 gap-1 px-2 text-xs"
                >
                  <Plus className="h-3 w-3" aria-hidden />
                  添加条目
                </Button>
              </div>
              {section.entries.map((entry, entryIndex) => (
                <EntryCard
                  key={entryIndex}
                  sectionKey={sectionKey}
                  entry={entry}
                  entryIndex={entryIndex}
                  onChange={(nextEntry) =>
                    onSectionChange((current) => ({
                      ...current,
                      entries: current.entries.map((e, i) => (i === entryIndex ? nextEntry : e)),
                    }))
                  }
                  onRemoveEntry={() => onRemoveEntry(entryIndex)}
                  readOnly={readOnly}
                />
              ))}
            </div>
          ) : null}
        </div>
      )}
    </div>
  );
}

interface ResumeFormEditorProps {
  doc: ResumeDocument;
  onChange: (next: ResumeDocument) => void;
  /** 删除条目或模块时回调，父组件据此提供撤销提示 */
  onDeleteDocument?: (next: ResumeDocument) => void;
  readOnly: boolean;
  /** 外部管理的折叠区段索引集合，供大纲导航联动 */
  collapsedSections: Set<number>;
  onToggleCollapse: (index: number) => void;
}

export interface ResumeFormEditorHandle {
  appendQuickModule: (module: QuickModule) => void;
}

export const ResumeFormEditor = forwardRef<ResumeFormEditorHandle, ResumeFormEditorProps>(
  function ResumeFormEditor(
    { doc, onChange, onDeleteDocument, readOnly, collapsedSections, onToggleCollapse },
    ref
  ) {
    const modulesRef = useRef<HTMLElement>(null);
    const scrollToLastRef = useRef(false);

    useEffect(() => {
      if (!scrollToLastRef.current) return;
      scrollToLastRef.current = false;
      const cards = modulesRef.current?.querySelectorAll<HTMLElement>("[data-resume-section]");
      const last = cards?.[cards.length - 1];
      last?.scrollIntoView({ block: "nearest" });
    }, [doc.sections]);

    const updateSection = (
      sectionIndex: number,
      updater: (section: ResumeSection) => ResumeSection
    ) => {
      onChange({
        ...doc,
        sections: doc.sections.map((section, i) => (i === sectionIndex ? updater(section) : section)),
      });
    };

    const moveSection = (index: number, delta: number) => {
      const target = index + delta;
      if (target < 0 || target >= doc.sections.length) return;
      const sections = [...doc.sections];
      [sections[index], sections[target]] = [sections[target], sections[index]];
      onChange({ ...doc, sections });
      // 折叠状态由父组件在接收新 sections 后自行重映射
    };

    const emitDelete = (next: ResumeDocument) => {
      if (onDeleteDocument) onDeleteDocument(next);
      else onChange(next);
    };

    const removeSection = (index: number) => {
      emitDelete({
        ...doc,
        sections: doc.sections.filter((_, i) => i !== index),
      });
      // 折叠状态由父组件在接收新 sections 后自行重映射
    };

    const removeEntry = (sectionIndex: number, entryIndex: number) => {
      emitDelete({
        ...doc,
        sections: doc.sections.map((section, i) =>
          i === sectionIndex
            ? { ...section, entries: section.entries.filter((_, j) => j !== entryIndex) }
            : section
        ),
      });
    };

    const appendModule = (module: QuickModule) => {
      if (readOnly) return;
      const section: ResumeSection = {
        key: module.key,
        title: module.title,
        entries: [],
        blocks: [],
      };
      scrollToLastRef.current = true;
      onChange({ ...doc, sections: [...doc.sections, section] });
    };

    useImperativeHandle(ref, () => ({ appendQuickModule: appendModule }));

    return (
      <div className="space-y-3">
        <BasicInfoSection doc={doc} onChange={onChange} readOnly={readOnly} />

        <section className="space-y-2">
          <h3 className="text-[15px] font-semibold text-slate-900">标题与简介</h3>
          <div className="space-y-1">
            <label htmlFor="resume-headline" className="block text-xs text-slate-500">
              标题（#）
            </label>
            <Input
              id="resume-headline"
              value={doc.headline}
              onChange={(event) => onChange({ ...doc, headline: event.target.value })}
              disabled={readOnly}
              placeholder="例如：算法工程师 | 推荐系统方向"
              className="h-8 text-xs"
            />
          </div>
          <div className="space-y-2">
            <p className="text-xs text-slate-500">简介段落</p>
            <ParagraphEditor
              blocks={doc.summary.map((paragraph) => ({ kind: "paragraph" as BlockKind, level: 1, text: paragraph }))}
              onChange={(blocks) =>
                onChange({ ...doc, summary: blocks.map((block) => block.text) })
              }
              readOnly={readOnly}
            />
          </div>
        </section>

        <section ref={modulesRef} className="space-y-3">
          {doc.sections.length === 0 ? (
            <p className="rounded-xl border border-dashed border-slate-200 bg-white px-4 py-6 text-center text-xs text-slate-500">
              还没有模块，可在上方快捷插入。
            </p>
          ) : (
            doc.sections.map((section, sectionIndex) => {
              const isCollapsed = collapsedSections.has(sectionIndex);
              return (
                <SectionCard
                  key={sectionIndex}
                  section={section}
                  sectionIndex={sectionIndex}
                  sectionKey={section.key}
                  onSectionChange={(updater) => updateSection(sectionIndex, updater)}
                  onRemoveEntry={(entryIndex) => removeEntry(sectionIndex, entryIndex)}
                  onRemoveSection={removeSection}
                  onMoveSection={moveSection}
                  readOnly={readOnly}
                  collapsed={isCollapsed}
                  onToggleCollapse={() => onToggleCollapse(sectionIndex)}
                />
              );
            })
          )}
        </section>
      </div>
    );
    }
  );
