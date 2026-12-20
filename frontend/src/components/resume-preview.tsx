"use client";

import React from "react";
import {
  DEFAULT_BASIC_LABELS,
  FIELD_LABELS,
  defaultModuleTitle,
  isResumeDocumentEmpty,
  parseInlineSegments,
  type EntryField,
  type ResumeBlock,
  type ResumeDocument,
  type ResumeSection,
} from "@/lib/resume-source";

export type ResumeFontOption = "system" | "song" | "hei";

export interface ResumeStyleSettings {
  font: ResumeFontOption;
  fontSize: number;
  lineHeight: number;
  themeColor: string;
}

export const DEFAULT_RESUME_STYLE: ResumeStyleSettings = {
  font: "song",
  fontSize: 14,
  lineHeight: 1.5,
  themeColor: "#2B4DB1",
};

export const RESUME_FONT_STACKS: Record<ResumeFontOption, string> = {
  system:
    '-apple-system, "PingFang SC", "Microsoft YaHei", "Helvetica Neue", Arial, sans-serif',
  song: '"Times New Roman", "SimSun", "Songti SC", "Noto Serif CJK SC", serif',
  hei: '"SimHei", "Heiti SC", "Microsoft YaHei", "Noto Sans CJK SC", sans-serif',
};

interface ResumeCssVars {
  "--resume-font-family": string;
  "--resume-font-size": string;
  "--resume-line-height": string;
  "--resume-theme-color": string;
}

function withAlpha(hex: string, alpha: number): string {
  const match = /^#?([0-9a-fA-F]{6})$/.exec(hex.trim());
  if (!match) return `color-mix(in srgb, ${hex} ${Math.round(alpha * 100)}%, white)`;
  const value = parseInt(match[1], 16);
  const red = (value >> 16) & 255;
  const green = (value >> 8) & 255;
  const blue = value & 255;
  return `rgba(${red}, ${green}, ${blue}, ${alpha})`;
}

function InlineText({ text }: { text: string }) {
  const segments = parseInlineSegments(text);
  return (
    <>
      {segments.map((segment, index) => {
        // 段首短标签（如 "背景："）：深色粗体，与参考简历一致
        const isLeadingLabel =
          index === 0 && segment.bold && segment.text.endsWith("：");
        if (isLeadingLabel) {
          return (
            <strong key={index} className="font-bold text-[#111827]">
              {segment.text}
            </strong>
          );
        }
        if (segment.bold) {
          return (
            <strong key={index} className="font-semibold">
              {segment.text}
            </strong>
          );
        }
        return <React.Fragment key={index}>{segment.text}</React.Fragment>;
      })}
    </>
  );
}

function BlockList({ blocks }: { blocks: ResumeBlock[] }) {
  return (
    <>
      {blocks.map((block, index) => {
        if (!block.text.trim()) return null;
        if (block.kind === "bullet") {
          return (
            <div
              key={index}
              className={`flex items-start gap-2 ${block.level >= 2 ? "ml-5" : ""}`}
            >
              {block.level >= 2 ? (
                <span
                  aria-hidden
                  className="mt-[0.52em] inline-block h-[5px] w-[5px] shrink-0 rounded-full border border-[#374151]"
                />
              ) : (
                <span
                  aria-hidden
                  className="mt-[0.5em] inline-block h-[4px] w-[4px] shrink-0 rounded-full bg-[#374151]"
                />
              )}
              <span className="min-w-0 break-words">
                <InlineText text={block.text} />
              </span>
            </div>
          );
        }
        return (
          <p key={index} className="break-words">
            <InlineText text={block.text} />
          </p>
        );
      })}
    </>
  );
}

interface EntryHeading {
  variant: "band" | "project" | "generic";
  primary: string;
  secondary: string;
  project: string;
  time: string;
  role: string;
  extras: string[];
}

function buildEntryHeading(fields: EntryField[]): EntryHeading {
  const values = new Map<string, string>();
  for (const field of fields) {
    if (field.value) values.set(field.key, field.value);
  }
  const time = values.get("time") ?? "";
  const role = values.get("role") ?? "";
  const knownFields = (known: Set<string>) => {
    const extras: string[] = [];
    for (const field of fields) {
      if (!field.value || known.has(field.key)) continue;
      extras.push(`${FIELD_LABELS[field.key] ?? field.key}：${field.value}`);
    }
    return extras;
  };

  if (values.has("school")) {
    const school = values.get("school") ?? "";
    const major = values.get("major") ?? "";
    const degree = values.get("degree") ?? "";
    const study = major && degree ? `${major}（${degree}）` : major || degree;
    return {
      variant: "band",
      primary: school,
      secondary: study,
      project: "",
      time,
      role: "",
      extras: knownFields(new Set(["school", "major", "degree", "time"])),
    };
  }

  if (values.has("organization")) {
    const organization = values.get("organization") ?? "";
    const project = values.get("project") ?? "";
    return {
      variant: "band",
      primary: organization,
      secondary: "",
      project: project && project !== organization ? project : "",
      time,
      role,
      extras: knownFields(new Set(["organization", "project", "role", "time"])),
    };
  }

  if (values.has("project")) {
    return {
      variant: "project",
      primary: values.get("project") ?? "",
      secondary: "",
      project: "",
      time,
      role,
      extras: knownFields(new Set(["project", "role", "time"])),
    };
  }

  const parts: string[] = [];
  for (const field of fields) {
    if (!field.value || field.key === "time") continue;
    parts.push(`${FIELD_LABELS[field.key] ?? field.key}：${field.value}`);
  }
  return {
    variant: "generic",
    primary: parts.join(" · "),
    secondary: "",
    project: "",
    time,
    role: "",
    extras: [],
  };
}

function EntryView({
  fields,
  blocks,
  themeColor,
  className,
}: {
  fields: EntryField[];
  blocks: ResumeBlock[];
  themeColor: string;
  className?: string;
}) {
  const heading = buildEntryHeading(fields);
  const hasHeading = Boolean(
    heading.primary ||
      heading.secondary ||
      heading.project ||
      heading.time ||
      heading.role ||
      heading.extras.length > 0
  );

  return (
    <div className={className}>
      {heading.variant === "band" && hasHeading && (
        <div
          className="mb-1.5 rounded-[4px] px-2.5 py-1.5 leading-snug"
          style={{ backgroundColor: withAlpha(themeColor, 0.07) }}
        >
          <div className="flex flex-wrap items-baseline gap-x-1.5 gap-y-0.5 text-[#4B5563]">
            {heading.primary && (
              <span className="font-bold text-[#111827]">{heading.primary}</span>
            )}
            {heading.secondary && (
              <span className="font-semibold text-[#1F2937]">{heading.secondary}</span>
            )}
            {heading.time && <span>— {heading.time}</span>}
            {heading.role && <span>| {heading.role}</span>}
            {heading.extras.map((extra, index) => (
              <span key={index}>| {extra}</span>
            ))}
          </div>
        </div>
      )}
      {heading.variant === "band" && heading.project && (
        <p
          className="mb-1 text-[1.06em] font-bold leading-snug"
          style={{ color: "var(--resume-theme-color)" }}
        >
          {heading.project}
        </p>
      )}
      {heading.variant === "project" && (
        <div className="mb-1 flex flex-wrap items-baseline gap-x-1.5 gap-y-0.5 leading-snug text-[#4B5563]">
          {heading.primary && (
            <span
              className="text-[1.06em] font-bold"
              style={{ color: "var(--resume-theme-color)" }}
            >
              {heading.primary}
            </span>
          )}
          {heading.time && <span>— {heading.time}</span>}
          {heading.role && <span>| {heading.role}</span>}
          {heading.extras.map((extra, index) => (
            <span key={index}>| {extra}</span>
          ))}
        </div>
      )}
      {heading.variant === "generic" && hasHeading && (
        <div className="mb-1 flex flex-wrap items-baseline gap-x-1.5 gap-y-0.5 leading-snug text-[#4B5563]">
          {heading.primary && (
            <span className="font-bold text-[#111827]">{heading.primary}</span>
          )}
          {heading.time && <span>— {heading.time}</span>}
          {heading.role && <span>| {heading.role}</span>}
          {heading.extras.map((extra, index) => (
            <span key={index}>| {extra}</span>
          ))}
        </div>
      )}
      {blocks.length > 0 && (
        <div className="space-y-1">
          <BlockList blocks={blocks} />
        </div>
      )}
    </div>
  );
}

function SectionView({
  section,
  index,
  themeColor,
}: {
  section: ResumeSection;
  index: number;
  themeColor: string;
}) {
  const title = section.title || defaultModuleTitle(section.key);
  return (
    <section className={index === 0 ? "mt-5" : "mt-6"}>
      <h2
        className="mb-2.5 text-[1.45em] font-bold leading-snug"
        style={{ color: "var(--resume-theme-color)" }}
      >
        {title}
      </h2>
      {section.blocks.length > 0 && (
        <div className="space-y-1">
          <BlockList blocks={section.blocks} />
        </div>
      )}
      {section.entries.length > 0 && (
        <div className="mt-2 space-y-3.5">
          {section.entries.map((entry, entryIndex) => (
            <EntryView
              key={entryIndex}
              fields={entry.fields}
              blocks={entry.blocks}
              themeColor={themeColor}
            />
          ))}
        </div>
      )}
    </section>
  );
}

interface ResumePreviewProps {
  document: ResumeDocument;
  styleSettings: ResumeStyleSettings;
}

export function ResumePreview({ document: doc, styleSettings }: ResumePreviewProps) {
  const pageStyle: React.CSSProperties & ResumeCssVars = {
    width: "210mm",
    minHeight: "297mm",
    padding: "16mm",
    backgroundColor: "#ffffff",
    color: "#1F2937",
    fontFamily: "var(--resume-font-family)",
    fontSize: "var(--resume-font-size)",
    lineHeight: "var(--resume-line-height)",
    "--resume-font-family": RESUME_FONT_STACKS[styleSettings.font],
    "--resume-font-size": `${styleSettings.fontSize}px`,
    "--resume-line-height": String(styleSettings.lineHeight),
    "--resume-theme-color": styleSettings.themeColor,
  };

  const empty = isResumeDocumentEmpty(doc);
  const nameIndex = doc.basicFields.findIndex(
    (field) => field.key === "name" && field.value.trim() !== ""
  );
  const nameField = nameIndex >= 0 ? doc.basicFields[nameIndex] : null;
  const otherFields = doc.basicFields.filter(
    (field, index) => index !== nameIndex && field.value.trim() !== ""
  );
  const summary = doc.summary.filter((paragraph) => paragraph.trim() !== "");

  return (
    <div
      data-resume-preview="true"
      style={pageStyle}
      className="mx-auto box-border shrink-0 rounded-[2px] shadow-sm ring-1 ring-slate-200/70"
    >
      {empty ? (
        <div className="flex min-h-[240mm] items-center justify-center text-center text-[0.95em] text-[#9CA3AF]">
          暂无内容，请在左侧输入源码或编辑表单，右侧会实时显示预览。
        </div>
      ) : (
        <>
          {(nameField || otherFields.length > 0) && (
            <header>
              {nameField && (
                <p className="text-[2em] font-bold leading-tight tracking-tight text-[#111827]">
                  {nameField.value}
                </p>
              )}
              {otherFields.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[0.9em] text-[#4B5563]">
                  {otherFields.map((field, index) => (
                    <span key={`${field.key}-${index}`}>
                      <span className="text-[#6B7280]">
                        {field.label || DEFAULT_BASIC_LABELS[field.key] || field.key}：
                      </span>
                      <span className="text-[#1F2937]">{field.value}</span>
                    </span>
                  ))}
                </div>
              )}
            </header>
          )}
          {doc.headline.trim() !== "" && (
            <p className="mt-2.5 text-[1.05em] font-semibold leading-snug text-[#111827]">
              {doc.headline}
            </p>
          )}
          {summary.length > 0 && (
            <div className="mt-2 space-y-1">
              {summary.map((paragraph, index) => (
                <p key={index} className="break-words">
                  <InlineText text={paragraph} />
                </p>
              ))}
            </div>
          )}
          {doc.sections.map((section, index) => (
            <SectionView
              key={`${section.key}-${index}`}
              section={section}
              index={index}
              themeColor={styleSettings.themeColor}
            />
          ))}
        </>
      )}
    </div>
  );
}
