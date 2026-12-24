"use client";

import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from "react";
import {
  ArrowDown,
  ArrowUp,
  Building2,
  GraduationCap,
  ImagePlus,
  Plus,
  Trash2,
  UserRound,
} from "lucide-react";
import { CompanyLogoPicker } from "@/components/company-logo-picker";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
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
} from "@/lib/resume-source";
import {
  SCHOOL_TAG_PRESETS,
  parseSchoolTags,
  resolveSchoolTags,
  sortSchoolTags,
} from "@/lib/school-tags";

interface SemanticFieldSpec {
  key: string;
  label: string;
}

const EDUCATION_FIELDS: ReadonlyArray<SemanticFieldSpec> = [
  { key: "school", label: "学校" },
  { key: "major", label: "专业" },
  { key: "degree", label: "学历" },
  { key: "time", label: "时间" },
];

const EXPERIENCE_FIELDS: ReadonlyArray<SemanticFieldSpec> = [
  { key: "organization", label: "组织" },
  { key: "project", label: "项目" },
  { key: "role", label: "角色" },
  { key: "time", label: "时间" },
];

const SEMANTIC_TEMPLATES: Record<string, ReadonlyArray<SemanticFieldSpec>> = {
  education: EDUCATION_FIELDS,
  internship_experience: EXPERIENCE_FIELDS,
  work_experience: EXPERIENCE_FIELDS,
  project_experience: EXPERIENCE_FIELDS,
  campus_experience: EXPERIENCE_FIELDS,
  research_experience: EXPERIENCE_FIELDS,
  other_experience: EXPERIENCE_FIELDS,
};

function entryFieldTemplate(sectionKey: string): ReadonlyArray<SemanticFieldSpec> | null {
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
  template: ReadonlyArray<SemanticFieldSpec> | null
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
  template: ReadonlyArray<SemanticFieldSpec>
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
  template: ReadonlyArray<SemanticFieldSpec>,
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
  template: ReadonlyArray<SemanticFieldSpec>,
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

interface BlocksEditorProps {
  blocks: ResumeBlock[];
  onChange: (blocks: ResumeBlock[]) => void;
  readOnly: boolean;
}

function BlocksEditor({ blocks, onChange, readOnly }: BlocksEditorProps) {
  const updateBlock = (index: number, patch: Partial<ResumeBlock>) => {
    onChange(blocks.map((block, i) => (i === index ? { ...block, ...patch } : block)));
  };

  const addBlock = (kind: BlockKind) => {
    onChange([...blocks, { kind, level: 1, text: "" }]);
  };

  return (
    <div className="space-y-2">
      {blocks.map((block, index) => (
        <div key={index} className="flex flex-wrap items-start gap-1.5">
          <Select
            value={block.kind}
            onValueChange={(value) =>
              updateBlock(index, {
                kind: value as BlockKind,
                level: 1,
              })
            }
            disabled={readOnly}
          >
            <SelectTrigger className="h-8 w-[76px] text-xs" aria-label="块类型">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="paragraph">段落</SelectItem>
              <SelectItem value="bullet">要点</SelectItem>
            </SelectContent>
          </Select>
          {block.kind === "bullet" && (
            <Select
              value={String(block.level)}
              onValueChange={(value) =>
                updateBlock(index, { level: Number(value) === 2 ? 2 : 1 })
              }
              disabled={readOnly}
            >
              <SelectTrigger className="h-8 w-[76px] text-xs" aria-label="要点级别">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="1">一级</SelectItem>
                <SelectItem value="2">二级</SelectItem>
              </SelectContent>
            </Select>
          )}
          <Input
            value={block.text}
            onChange={(event) => updateBlock(index, { text: event.target.value })}
            disabled={readOnly}
            aria-label={block.kind === "bullet" ? "要点文本" : "段落文本"}
            placeholder={block.kind === "bullet" ? "要点文本" : "段落文本"}
            className="h-8 min-w-[160px] flex-1 text-xs"
          />
          <Button
            type="button"
            variant="ghost"
            size="icon"
            disabled={readOnly}
            aria-label="删除块"
            onClick={() => onChange(blocks.filter((_, i) => i !== index))}
            className="h-8 w-8 shrink-0 text-slate-500 hover:text-red-600"
          >
            <Trash2 className="h-3.5 w-3.5" />
          </Button>
        </div>
      ))}
      <div className="flex flex-wrap gap-1.5">
        <Button
          type="button"
          variant="outline"
          size="sm"
          disabled={readOnly}
          onClick={() => addBlock("bullet")}
          className="h-7 gap-1 px-2 text-xs"
        >
          <Plus className="h-3 w-3" aria-hidden />
          添加要点
        </Button>
        <Button
          type="button"
          variant="outline"
          size="sm"
          disabled={readOnly}
          onClick={() => addBlock("paragraph")}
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
                ? "border-[#2563EB]/40 bg-[#eef4ff] text-[#2563EB]"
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

interface ResumeFormEditorProps {
  doc: ResumeDocument;
  onChange: (next: ResumeDocument) => void;
  readOnly: boolean;
}

export interface ResumeFormEditorHandle {
  appendQuickModule: (module: QuickModule) => void;
}

export const ResumeFormEditor = forwardRef<ResumeFormEditorHandle, ResumeFormEditorProps>(
  function ResumeFormEditor({ doc, onChange, readOnly }, ref) {
  const modulesRef = useRef<HTMLElement>(null);
  const scrollToLastRef = useRef(false);

  useEffect(() => {
    if (!scrollToLastRef.current) return;
    scrollToLastRef.current = false;
    const cards = modulesRef.current?.querySelectorAll<HTMLElement>("[data-resume-section]");
    const last = cards?.[cards.length - 1];
    last?.scrollIntoView({ block: "nearest" });
  }, [doc.sections]);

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

  const addBasicField = () => {
    const field: BasicField = {
      key: nextBasicKey(doc.basicFields),
      label: "",
      value: "",
    };
    onChange({ ...doc, basicFields: [...doc.basicFields, field] });
  };

  const removeBasicField = (index: number) => {
    onChange({
      ...doc,
      basicFields: doc.basicFields.filter((_, i) => i !== index),
    });
  };

  const updateSummary = (index: number, value: string) => {
    onChange({
      ...doc,
      summary: doc.summary.map((paragraph, i) => (i === index ? value : paragraph)),
    });
  };

  const removeSummary = (index: number) => {
    onChange({
      ...doc,
      summary: doc.summary.filter((_, i) => i !== index),
    });
  };

  const updateSection = (
    sectionIndex: number,
    updater: (section: ResumeSection) => ResumeSection
  ) => {
    onChange({
      ...doc,
      sections: doc.sections.map((section, i) => (i === sectionIndex ? updater(section) : section)),
    });
  };

  const updateEntry = (
    sectionIndex: number,
    entryIndex: number,
    updater: (entry: ResumeEntry) => ResumeEntry
  ) => {
    updateSection(sectionIndex, (section) => ({
      ...section,
      entries: section.entries.map((entry, i) => (i === entryIndex ? updater(entry) : entry)),
    }));
  };

  const moveSection = (index: number, delta: number) => {
    const target = index + delta;
    if (target < 0 || target >= doc.sections.length) return;
    const sections = [...doc.sections];
    [sections[index], sections[target]] = [sections[target], sections[index]];
    onChange({ ...doc, sections });
  };

  const removeSection = (index: number) => {
    onChange({
      ...doc,
      sections: doc.sections.filter((_, i) => i !== index),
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
      <section className="rounded-xl border border-slate-200/70 bg-white p-4 shadow-[0_1px_2px_rgba(15,23,42,0.04)]">
        <div className="flex items-center gap-2">
          <UserRound className="h-4 w-4 text-[#2563EB]" aria-hidden />
          <h3 className="text-[15px] font-semibold text-slate-900">基本信息</h3>
        </div>
        {doc.basicFields.length === 0 ? (
          <p className="mt-3 text-xs text-slate-500">还没有基本信息项。</p>
        ) : (
          <div className="mt-3 grid gap-2 sm:grid-cols-2">
            {doc.basicFields.map((field, index) => (
              <div
                key={index}
                className="flex items-center gap-1 rounded-md bg-[#f5f6f8] px-2.5 py-1.5"
              >
                <Input
                  value={field.label}
                  onChange={(event) => updateBasicLabel(index, event.target.value)}
                  disabled={readOnly}
                  aria-label="标签"
                  placeholder={DEFAULT_BASIC_LABELS[field.key] ?? field.key}
                  className="h-6 w-[4.5rem] shrink-0 border-0 bg-transparent px-0 text-xs text-slate-500 shadow-none focus-visible:ring-0"
                />
                <Input
                  value={field.value}
                  onChange={(event) => updateBasicValue(index, event.target.value)}
                  disabled={readOnly}
                  aria-label="值"
                  placeholder="值"
                  className="h-6 min-w-0 flex-1 border-0 bg-transparent px-0 text-sm text-slate-800 shadow-none focus-visible:ring-0"
                />
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  disabled={readOnly}
                  aria-label="删除信息项"
                  onClick={() => removeBasicField(index)}
                  className="h-6 w-6 shrink-0 text-slate-400 hover:bg-transparent hover:text-red-600"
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
          className="mt-3 h-7 gap-1 rounded-md border-0 bg-[#eef4ff] px-2.5 text-xs text-[#2563EB] hover:bg-[#e0ecff]"
        >
          <Plus className="h-3 w-3" aria-hidden />
          信息项
        </Button>
      </section>

      <section className="space-y-2 rounded-xl border border-slate-200/70 bg-white p-4 shadow-[0_1px_2px_rgba(15,23,42,0.04)]">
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
          {doc.summary.map((paragraph, index) => (
            <div key={index} className="flex items-start gap-1.5">
              <Textarea
                value={paragraph}
                onChange={(event) => updateSummary(index, event.target.value)}
                disabled={readOnly}
                aria-label="简介段落"
                rows={2}
                className="min-h-[52px] flex-1 text-xs"
              />
              <Button
                type="button"
                variant="ghost"
                size="icon"
                disabled={readOnly}
                aria-label="删除简介段落"
                onClick={() => removeSummary(index)}
                className="h-8 w-8 shrink-0 text-slate-500 hover:text-red-600"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </Button>
            </div>
          ))}
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={readOnly}
            onClick={() => onChange({ ...doc, summary: [...doc.summary, ""] })}
            className="h-7 gap-1 px-2 text-xs"
          >
            <Plus className="h-3 w-3" aria-hidden />
            添加简介段落
          </Button>
        </div>
      </section>

      <section ref={modulesRef} className="space-y-3">
        {doc.sections.length === 0 ? (
          <p className="rounded-xl border border-dashed border-slate-200 bg-white px-4 py-6 text-center text-xs text-slate-500">
            还没有模块，可在上方快捷插入。
          </p>
        ) : (
          doc.sections.map((section, sectionIndex) => (
            <div
              key={sectionIndex}
              data-resume-section="true"
              className="space-y-3 rounded-xl border border-slate-200/70 bg-white p-4 shadow-[0_1px_2px_rgba(15,23,42,0.04)]"
            >
              <div className="flex flex-wrap items-end gap-2">
                <div className="min-w-[160px] flex-1 space-y-1">
                  <label
                    htmlFor={`resume-section-title-${sectionIndex}`}
                    className="block text-xs text-slate-500"
                  >
                    模块标题
                  </label>
                  <Input
                    id={`resume-section-title-${sectionIndex}`}
                    value={section.title}
                    onChange={(event) =>
                      updateSection(sectionIndex, (current) => ({
                        ...current,
                        title: event.target.value,
                      }))
                    }
                    disabled={readOnly}
                    placeholder={defaultModuleTitle(section.key)}
                    className="h-8 text-xs"
                  />
                </div>
                <span className="rounded bg-slate-100 px-1.5 py-1 font-mono text-[11px] text-slate-500">
                  ::{section.key}
                </span>
                <div className="flex gap-1">
                  <Button
                    type="button"
                    variant="outline"
                    size="icon"
                    disabled={readOnly || sectionIndex === 0}
                    aria-label="上移模块"
                    onClick={() => moveSection(sectionIndex, -1)}
                    className="h-8 w-8"
                  >
                    <ArrowUp className="h-3.5 w-3.5" />
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    size="icon"
                    disabled={readOnly || sectionIndex === doc.sections.length - 1}
                    aria-label="下移模块"
                    onClick={() => moveSection(sectionIndex, 1)}
                    className="h-8 w-8"
                  >
                    <ArrowDown className="h-3.5 w-3.5" />
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    size="icon"
                    disabled={readOnly}
                    aria-label="删除模块"
                    onClick={() => removeSection(sectionIndex)}
                    className="h-8 w-8 text-red-600 hover:text-red-700"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                </div>
              </div>

              <div className="space-y-1.5">
                <p className="text-xs text-slate-500">模块内段落与要点</p>
                <BlocksEditor
                  blocks={section.blocks}
                  onChange={(blocks) =>
                    updateSection(sectionIndex, (current) => ({ ...current, blocks }))
                  }
                  readOnly={readOnly}
                />
              </div>

              <div className="space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <p className="text-xs text-slate-500">条目</p>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={readOnly}
                    onClick={() =>
                      updateSection(sectionIndex, (current) => ({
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
                {section.entries.map((entry, entryIndex) => {
                  const template = entryFieldTemplate(section.key);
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
                  return (
                  <div
                    key={entryIndex}
                    className="space-y-2 rounded-md border border-slate-200 bg-slate-50 p-2.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-medium text-slate-600">
                        {summary ??
                          (section.key === "education"
                            ? `教育经历条目 ${entryIndex + 1}`
                            : template
                              ? `经历条目 ${entryIndex + 1}`
                              : `条目 ${entryIndex + 1}`)}
                      </span>
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        disabled={readOnly}
                        aria-label="删除条目"
                        onClick={() =>
                          updateSection(sectionIndex, (current) => ({
                            ...current,
                            entries: current.entries.filter((_, i) => i !== entryIndex),
                          }))
                        }
                        className="h-7 px-2 text-xs text-red-600 hover:text-red-700"
                      >
                        <Trash2 className="h-3.5 w-3.5" aria-hidden />
                        删除条目
                      </Button>
                    </div>

                    {(hasSchool || logoKind) && (
                      <div className="space-y-1.5 rounded-md border border-slate-200 bg-white px-2 py-1.5">
                        {hasSchool && (
                          <SchoolTagsEditor
                            fields={entry.fields}
                            onChange={(fields) =>
                              updateEntry(sectionIndex, entryIndex, (current) => ({
                                ...current,
                                fields,
                              }))
                            }
                            readOnly={readOnly}
                          />
                        )}
                        {logoKind && (
                          <EntryLogoControl
                            fields={entry.fields}
                            iconKind={logoKind}
                            onChange={(fields) =>
                              updateEntry(sectionIndex, entryIndex, (current) => ({
                                ...current,
                                fields,
                              }))
                            }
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
                                    updateEntry(sectionIndex, entryIndex, (current) =>
                                      withTemplateFieldValue(current, template, key, event.target.value)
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
                            其他字段 ({splitEntryFields(entry, template).extraFields.filter((field) => field.value.trim() !== "").length})
                          </summary>
                          <div className="mt-2 space-y-1.5">
                            {splitEntryFields(entry, template).extraFields.map((field, extraIndex) => (
                                <div key={extraIndex} className="flex flex-wrap items-start gap-1.5">
                                  <Input
                                    value={field.key}
                                    onChange={(event) =>
                                      updateEntry(sectionIndex, entryIndex, (current) =>
                                        withExtraFields(
                                          current,
                                          template,
                                          splitEntryFields(current, template).extraFields.map((item, i) =>
                                            i === extraIndex ? { ...item, key: event.target.value } : item
                                          )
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
                                      updateEntry(sectionIndex, entryIndex, (current) =>
                                        withExtraFields(
                                          current,
                                          template,
                                          splitEntryFields(current, template).extraFields.map((item, i) =>
                                            i === extraIndex ? { ...item, value: event.target.value } : item
                                          )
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
                                      updateEntry(sectionIndex, entryIndex, (current) =>
                                        withExtraFields(
                                          current,
                                          template,
                                          splitEntryFields(current, template).extraFields.filter(
                                            (_, i) => i !== extraIndex
                                          )
                                        )
                                      )
                                    }
                                    className="h-8 w-8 shrink-0 text-slate-500 hover:text-red-600"
                                  >
                                    <Trash2 className="h-3.5 w-3.5" />
                                  </Button>
                                </div>
                              ))}
                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              disabled={readOnly}
                              onClick={() =>
                                updateEntry(sectionIndex, entryIndex, (current) => {
                                  const extraFields = splitEntryFields(current, template).extraFields;
                                  return withExtraFields(current, template, [
                                    ...extraFields,
                                    { key: nextExtraFieldKey(extraFields), value: "" },
                                  ]);
                                })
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
                                updateEntry(sectionIndex, entryIndex, (current) => ({
                                  ...current,
                                  fields: current.fields.map((item, i) =>
                                    i === fieldIndex ? { ...item, key: event.target.value } : item
                                  ),
                                }))
                              }
                              disabled={readOnly}
                              aria-label="字段 key"
                              placeholder="key"
                              className="h-8 w-28 font-mono text-xs"
                            />
                            <Input
                              value={field.value}
                              onChange={(event) =>
                                updateEntry(sectionIndex, entryIndex, (current) => ({
                                  ...current,
                                  fields: current.fields.map((item, i) =>
                                    i === fieldIndex ? { ...item, value: event.target.value } : item
                                  ),
                                }))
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
                                updateEntry(sectionIndex, entryIndex, (current) => ({
                                  ...current,
                                  fields: current.fields.filter((_, i) => i !== fieldIndex),
                                }))
                              }
                              className="h-8 w-8 shrink-0 text-slate-500 hover:text-red-600"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </Button>
                          </div>
                        ))}
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          disabled={readOnly}
                          onClick={() =>
                            updateEntry(sectionIndex, entryIndex, (current) => ({
                              ...current,
                              fields: [
                                ...current.fields,
                                { key: nextEntryFieldKey(current.fields, section.key), value: "" },
                              ],
                            }))
                          }
                          className="h-7 gap-1 px-2 text-xs"
                        >
                          <Plus className="h-3 w-3" aria-hidden />
                          添加字段
                        </Button>
                      </div>
                    )}

                    <div className="space-y-1.5">
                      <p className="text-xs text-slate-500">条目要点与段落</p>
                      <BlocksEditor
                        blocks={entry.blocks}
                        onChange={(blocks) =>
                          updateEntry(sectionIndex, entryIndex, (current) => ({
                            ...current,
                            blocks,
                          }))
                        }
                        readOnly={readOnly}
                      />
                    </div>
                  </div>
                  );
                })}
              </div>
            </div>
          ))
        )}
      </section>
    </div>
  );
  }
);
