"use client";

import React from "react";
import {
  Briefcase,
  Building2,
  Github,
  Globe,
  GraduationCap,
  Mail,
  MapPin,
  Phone,
  UserRound,
} from "lucide-react";
import {
  DEFAULT_BASIC_LABELS,
  FIELD_LABELS,
  defaultModuleTitle,
  isResumeDocumentEmpty,
  parseInlineSegments,
  type BasicField,
  type EntryField,
  type ResumeBlock,
  type ResumeDocument,
  type ResumeSection,
  normalizeTime,
} from "@/lib/resume-source";
import { parseSchoolTags, resolveSchoolTags } from "@/lib/school-tags";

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

function InlineText({ text, themeColor }: { text: string; themeColor: string }) {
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
        if (segment.code) {
          return (
            <code
              key={index}
              className="rounded-[2px] bg-[#F3F4F6] px-[3px] py-[0.5px] font-mono text-[0.92em] font-semibold text-[#1F2937]"
            >
              {segment.text}
            </code>
          );
        }
        if (segment.highlight) {
          return (
            <mark
              key={index}
              className="rounded-[2px] px-[2px] font-semibold text-[#111827]"
              style={{ backgroundColor: withAlpha(themeColor, 0.12) }}
            >
              {segment.text}
            </mark>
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

function isLinkValue(value: string): boolean {
  return (
    /^(https?:\/\/|www\.)/i.test(value.trim()) ||
    /(^|\/\/)(github|linkedin|gitee)\.(com|io)\//i.test(value.trim())
  );
}

function BasicFieldIcon({ field }: { field: BasicField }) {
  const key = field.key.toLowerCase();
  const value = field.value.trim();
  const iconClass = "h-[1.05em] w-[1.05em] shrink-0 text-[#6B7280]";
  if (key === "phone" || key === "tel" || key === "mobile") {
    return <Phone aria-hidden className={iconClass} />;
  }
  if (key === "email" || key === "mail") {
    return <Mail aria-hidden className={iconClass} />;
  }
  if (key === "github") {
    return <Github aria-hidden className={iconClass} />;
  }
  if (key === "native_place" || key === "city" || key === "location" || key === "address") {
    return <MapPin aria-hidden className={iconClass} />;
  }
  if (key === "target" || key === "job_intention") {
    return <Briefcase aria-hidden className={iconClass} />;
  }
  if (key === "age" || key === "political_status") {
    return <UserRound aria-hidden className={iconClass} />;
  }
  if (/github\.com\//i.test(value)) {
    return <Github aria-hidden className={iconClass} />;
  }
  if (isLinkValue(value)) {
    return <Globe aria-hidden className={iconClass} />;
  }
  return null;
}

function BlockList({ blocks, themeColor }: { blocks: ResumeBlock[]; themeColor: string }) {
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
  variant: "band" | "project" | "generic";
  icon: "school" | "organization" | null;
  logo: string;
  primary: string;
  secondary: string;
  tags: string[];
  project: string;
  time: string;
  role: string;
  extras: string[];
}

function isSafeLogoUrl(value: string): boolean {
  return /^(https?:\/\/|\/)/i.test(value.trim());
}

function buildEntryHeading(fields: EntryField[]): EntryHeading {
  const values = new Map<string, string>();
  for (const field of fields) {
    if (field.value) values.set(field.key, field.value);
  }
  const time = normalizeTime(values.get("time") ?? "");
  const role = values.get("role") ?? "";
  const logo = values.get("logo") ?? "";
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
    const manualTags = (values.get("tags") ?? "").trim();
    const tags = manualTags ? parseSchoolTags(manualTags) : resolveSchoolTags(school);
    return {
      variant: "band",
      icon: "school",
      logo,
      primary: school,
      secondary: study,
      tags,
      project: "",
      time,
      role: "",
      extras: knownFields(new Set(["school", "major", "degree", "time", "logo", "tags"])),
    };
  }

  if (values.has("organization")) {
    const organization = values.get("organization") ?? "";
    const project = values.get("project") ?? "";
    return {
      variant: "band",
      icon: "organization",
      logo,
      primary: organization,
      secondary: "",
      tags: [],
      project: project && project !== organization ? project : "",
      time,
      role,
      extras: knownFields(new Set(["organization", "project", "role", "time", "logo"])),
    };
  }

  if (values.has("project")) {
    return {
      variant: "project",
      icon: null,
      logo: "",
      primary: values.get("project") ?? "",
      secondary: "",
      tags: [],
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
    icon: null,
    logo: "",
    primary: parts.join(" · "),
    secondary: "",
    tags: [],
    project: "",
    time,
    role: "",
    extras: [],
  };
}

interface CompanyBrand {
  readonly names: readonly string[];
  readonly abbr: string;
  readonly color: string;
  readonly fg?: string;
}

// 常见大厂品牌色单字徽标：不联网抓取第三方 Logo，未命中时回退为楼宇矢量图标
const COMPANY_BRANDS: readonly CompanyBrand[] = [
  { names: ["字节跳动", "字节", "bytedance", "抖音", "douyin", "今日头条", "toutiao", "飞书"], abbr: "字", color: "#161823" },
  { names: ["腾讯", "tencent", "微信", "wechat", "qq"], abbr: "腾", color: "#0052D9" },
  { names: ["阿里巴巴", "阿里", "alibaba", "淘宝", "天猫", "蚂蚁", "支付宝"], abbr: "阿", color: "#FF6A00" },
  { names: ["百度", "baidu"], abbr: "百", color: "#2932E1" },
  { names: ["美团", "meituan", "大众点评", "dianping"], abbr: "美", color: "#FFD100", fg: "#1F2329" },
  { names: ["京东", "jd.com", "jingdong"], abbr: "京", color: "#E1251B" },
  { names: ["拼多多", "pinduoduo"], abbr: "拼", color: "#E02E24" },
  { names: ["华为", "huawei"], abbr: "华", color: "#C7000B" },
  { names: ["小米", "xiaomi"], abbr: "小", color: "#FF6900" },
  { names: ["网易", "netease"], abbr: "网", color: "#C8161D" },
  { names: ["哔哩哔哩", "bilibili", "b站"], abbr: "B", color: "#00A1D6" },
  { names: ["小红书", "xiaohongshu", "rednote"], abbr: "红", color: "#FF2442" },
  { names: ["快手", "kuaishou"], abbr: "快", color: "#FF4906" },
  { names: ["滴滴", "didi"], abbr: "滴", color: "#FF7D41" },
  { names: ["携程", "ctrip", "trip.com"], abbr: "携", color: "#2577E3" },
  { names: ["微软", "microsoft"], abbr: "微", color: "#0078D4" },
  { names: ["谷歌", "google"], abbr: "G", color: "#4285F4" },
  { names: ["亚马逊", "amazon"], abbr: "A", color: "#FF9900", fg: "#1F2329" },
  { names: ["openai"], abbr: "O", color: "#10A37F" },
  { names: ["anthropic", "claude"], abbr: "A", color: "#D97757" },
];

function resolveCompanyBrand(name: string): CompanyBrand | null {
  const normalized = name.trim().toLowerCase();
  if (!normalized) return null;
  return (
    COMPANY_BRANDS.find((brand) =>
      brand.names.some((keyword) => normalized.includes(keyword.toLowerCase()))
    ) ?? null
  );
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
  const brand =
    heading.icon === "organization" ? resolveCompanyBrand(heading.primary) : null;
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
          <div className="flex items-start gap-2 text-[#4B5563]">
            <span className="inline-flex h-[1.375em] shrink-0 items-center">
              {heading.logo && isSafeLogoUrl(heading.logo) ? (
                // eslint-disable-next-line @next/next/no-img-element -- 用户填写的头像/Logo 链接是外部图片，不经过 next/image 优化
                <img
                  src={heading.logo}
                  alt=""
                  className="h-[18px] w-auto max-w-[96px] rounded-[3px] object-contain"
                  loading="lazy"
                  referrerPolicy="no-referrer"
                  onError={(event) => {
                    event.currentTarget.style.display = "none";
                  }}
                />
              ) : brand ? (
                <span
                  aria-hidden
                  className="inline-flex h-[18px] w-[18px] items-center justify-center rounded-[3px] text-[11px] font-bold leading-none"
                  style={{ backgroundColor: brand.color, color: brand.fg ?? "#FFFFFF" }}
                >
                  {brand.abbr}
                </span>
              ) : heading.icon === "school" ? (
                <GraduationCap
                  aria-hidden
                  className="h-[1.05em] w-[1.05em]"
                  style={{ color: "var(--resume-theme-color)" }}
                />
              ) : (
                <Building2
                  aria-hidden
                  className="h-[1.05em] w-[1.05em]"
                  style={{ color: "var(--resume-theme-color)" }}
                />
              )}
            </span>
            <div className="flex min-w-0 flex-1 flex-wrap items-baseline gap-x-1.5 gap-y-0.5">
              {heading.primary && (
                <span className="font-bold text-[#111827]">{heading.primary}</span>
              )}
              {heading.tags.length > 0 && (
                <span className="inline-flex flex-wrap items-center gap-1 self-center">
                  {heading.tags.map((tag) => (
                    <span
                      key={tag}
                      className="inline-flex items-center rounded-[3px] border px-1 text-[0.68em] font-semibold leading-[1.6]"
                      style={{
                        color: "var(--resume-theme-color)",
                        borderColor: withAlpha(themeColor, 0.32),
                        backgroundColor: withAlpha(themeColor, 0.07),
                      }}
                    >
                      {tag}
                    </span>
                  ))}
                </span>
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
        className="mb-2.5 text-[1.45em] font-bold leading-snug"
        style={{ color: "var(--resume-theme-color)" }}
      >
        {title}
      </h2>
      {section.blocks.length > 0 && (
        <div className="space-y-1">
          <BlockList blocks={section.blocks} themeColor={themeColor} />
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
                  {otherFields.map((field, index) => {
                    const linkValue = isLinkValue(field.value);
                    return (
                      <span
                        key={`${field.key}-${index}`}
                        className="inline-flex items-baseline gap-1"
                      >
                        <BasicFieldIcon field={field} />
                        <span className="text-[#6B7280]">
                          {field.label || DEFAULT_BASIC_LABELS[field.key] || field.key}：
                        </span>
                        <span
                          className={linkValue ? "break-all underline decoration-[0.5px] underline-offset-2" : "text-[#1F2937]"}
                          style={
                            linkValue
                              ? { color: "var(--resume-theme-color)" }
                              : undefined
                          }
                        >
                          {field.value}
                        </span>
                      </span>
                    );
                  })}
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
