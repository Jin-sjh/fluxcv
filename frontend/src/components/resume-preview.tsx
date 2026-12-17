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
  font: "system",
  fontSize: 14,
  lineHeight: 1.5,
  themeColor: "#2563EB",
};

export const RESUME_FONT_STACKS: Record<ResumeFontOption, string> = {
  system:
    '-apple-system, "PingFang SC", "Microsoft YaHei", "Helvetica Neue", Arial, sans-serif',
  song: '"SimSun", "Songti SC", "Noto Serif CJK SC", serif',
  hei: '"SimHei", "Heiti SC", "Microsoft YaHei", "Noto Sans CJK SC", sans-serif',
};

interface ResumeCssVars {
  "--resume-font-family": string;
  "--resume-font-size": string;
  "--resume-line-height": string;
  "--resume-theme-color": string;
}

function withAlpha(hex: string, alpha: number): string {
  const match = /^#([0-9a-fA-F]{6})$/.exec(hex.trim());
  if (!match) return `color-mix(in srgb, ${hex} 12%, white 88%)`;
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
      {segments.map((segment, index) =>
        segment.bold ? (
          <strong key={index} className="font-semibold">
            {segment.text}
          </strong>
        ) : (
          <React.Fragment key={index}>{segment.text}</React.Fragment>
        )
      )}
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
              className={`flex items-start gap-1.5 ${block.level >= 2 ? "ml-[18px]" : ""}`}
            >
              <span
                aria-hidden
                className="mt-[0.45em] h-1 w-1 shrink-0 rounded-full bg-current opacity-70"
              />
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
  badge: string;
  title: string;
  time: string;
}

function buildEntryHeading(fields: EntryField[]): EntryHeading {
  const values = new Map<string, string>();
  for (const field of fields) {
    if (field.value) values.set(field.key, field.value);
  }
  let parts: string[] = [];
  let known: Set<string>;
  let badgeSource = "";
  if (values.has("school")) {
    const school = values.get("school") ?? "";
    const major = values.get("major") ?? "";
    const degree = values.get("degree") ?? "";
    const study = major && degree ? `${major}（${degree}）` : major || degree;
    parts = [school, study].filter(Boolean);
    known = new Set(["school", "major", "degree", "time"]);
    badgeSource = school;
  } else if (values.has("organization") || values.has("project")) {
    badgeSource = values.get("organization") ?? values.get("project") ?? "";
    for (const key of ["organization", "project", "role"]) {
      const value = values.get(key) ?? "";
      if (value && !parts.includes(value)) parts.push(value);
    }
    known = new Set(["organization", "project", "role", "time"]);
  } else {
    known = new Set();
  }
  for (const field of fields) {
    if (!field.value || field.key === "time") continue;
    if (!known.has(field.key)) {
      parts.push(`${FIELD_LABELS[field.key] ?? field.key}：${field.value}`);
    }
  }
  const title = parts.join(" · ");
  const time = values.get("time") ?? "";
  const badgeSourceText = badgeSource || parts[0] || "";
  const badge = title && badgeSourceText ? Array.from(badgeSourceText)[0] ?? "" : "";
  return { badge, title, time };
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
  return (
    <div className={className}>
      {(heading.title || heading.time) && (
        <div className="flex items-start gap-2">
          {heading.badge && (
            <span
              className="mt-[1px] inline-flex h-[18px] w-[18px] shrink-0 items-center justify-center rounded-[4px] text-[11px] font-bold leading-none"
              style={{
                backgroundColor: withAlpha(themeColor, 0.12),
                color: "var(--resume-theme-color)",
              }}
            >
              {heading.badge}
            </span>
          )}
          <div className="min-w-0 break-words">
            {heading.title && <span className="font-bold">{heading.title}</span>}
            {heading.time && (
              <span className="font-normal">
                {heading.title ? " — " : ""}
                {heading.time}
              </span>
            )}
          </div>
        </div>
      )}
      {blocks.length > 0 && (
        <div className="mt-1 space-y-1">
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
    <section className={index === 0 ? "mt-3.5" : "mt-4"}>
      <h2
        className="mb-1.5 text-[1.07em] font-bold leading-snug"
        style={{ color: "var(--resume-theme-color)" }}
      >
        {title}
      </h2>
      {section.blocks.length > 0 && (
        <div className="mt-1 space-y-1">
          <BlockList blocks={section.blocks} />
        </div>
      )}
      {section.entries.length > 0 && (
        <div className="mt-1.5 space-y-2.5">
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
                <p className="text-[1.85em] font-bold leading-tight tracking-tight text-[#111827]">
                  {nameField.value}
                </p>
              )}
              {otherFields.length > 0 && (
                <div className="mt-1.5 flex flex-wrap gap-x-4 gap-y-1 text-[0.93em] text-[#4B5563]">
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
            <p className="mt-2 text-[1.05em] font-semibold leading-snug text-[#1F2937]">
              {doc.headline}
            </p>
          )}
          {summary.length > 0 && (
            <div className="mt-1.5 space-y-1">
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
