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

function InlineText({ text, themeColor }: { text: string; themeColor?: string }) {
  const segments = parseInlineSegments(text);
  return (
    <>
      {segments.map((segment, index) => {
        // 开头短标签（如 "背景与目标："）—— 显示主题色加粗
        const isLeadingLabel =
          index === 0 &&
          segment.bold &&
          segment.text.endsWith("：");
        if (isLeadingLabel && themeColor) {
          return (
            <strong
              key={index}
              className="font-bold"
              style={{ color: themeColor }}
            >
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

function BlockList({
  blocks,
  themeColor,
}: {
  blocks: ResumeBlock[];
  themeColor: string;
}) {
  return (
    <>
      {blocks.map((block, index) => {
        if (!block.text.trim()) return null;
        if (block.kind === "bullet") {
          // 检测是否有开头短标签（二级标题），用主题色圆点
          const segments = parseInlineSegments(block.text);
          const hasLeadingLabel =
            segments.length > 0 &&
            segments[0].bold &&
            segments[0].text.endsWith("：");
          const bulletColor =
            hasLeadingLabel ? themeColor : "var(--resume-theme-color)";
          return (
            <div
              key={index}
              className={`flex items-start gap-2 ${block.level >= 2 ? "ml-5" : ""}`}
            >
              <span
                aria-hidden
                className="mt-[0.5em] inline-block h-[4px] w-[4px] shrink-0 rounded-full"
                style={{ backgroundColor: bulletColor }}
              />
              <span className="min-w-0 break-words">
                <InlineText text={block.text} themeColor={themeColor} />
              </span>
            </div>
          );
        }
        return (
          <p key={index} className="break-words">
            <InlineText text={block.text} themeColor={themeColor} />
          </p>
        );
      })}
    </>
  );
}

interface EntryHeading {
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
  if (values.has("school")) {
    const school = values.get("school") ?? "";
    const major = values.get("major") ?? "";
    const degree = values.get("degree") ?? "";
    const study = major && degree ? `${major}（${degree}）` : major || degree;
    parts = [school, study].filter(Boolean);
    known = new Set(["school", "major", "degree", "time"]);
  } else if (values.has("organization") || values.has("project")) {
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
  return { title, time };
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
        <div className="flex items-baseline justify-between gap-3">
          <div className="min-w-0 flex-1 break-words font-bold text-[#111827]">
            {heading.title}
          </div>
          {heading.time && (
            <span className="shrink-0 text-[0.93em] font-medium text-[#6B7280] tabular-nums">
              {heading.time}
            </span>
          )}
        </div>
      )}
      {blocks.length > 0 && (
        <div className="mt-1.5 space-y-1">
          <BlockList blocks={blocks} themeColor={themeColor} />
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
        className="mb-2 flex items-center gap-2 text-[1.2em] font-bold leading-tight"
        style={{ color: "var(--resume-theme-color)" }}
      >
        <span
          aria-hidden
          className="inline-block h-[1em] w-[3px] rounded-[1px]"
          style={{ backgroundColor: "var(--resume-theme-color)" }}
        />
        {title}
      </h2>
      {section.blocks.length > 0 && (
        <div className="space-y-1">
          <BlockList blocks={section.blocks} themeColor={themeColor} />
        </div>
      )}
      {section.entries.length > 0 && (
        <div className="mt-2.5 space-y-3.5">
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
            <div className="mt-2 space-y-1">
              {summary.map((paragraph, index) => (
                <p key={index} className="break-words">
                  <InlineText text={paragraph} themeColor={styleSettings.themeColor} />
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
