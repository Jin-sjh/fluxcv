"use client";

import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import type { ResumeFontOption, ResumeStyleSettings } from "./resume-preview";

const FONT_OPTIONS: ReadonlyArray<{ value: ResumeFontOption; label: string }> = [
  { value: "system", label: "系统默认" },
  { value: "song", label: "宋体" },
  { value: "hei", label: "黑体" },
];

const FONT_SIZE_OPTIONS = [12, 13, 14, 15, 16, 18];
const LINE_HEIGHT_OPTIONS = [1.4, 1.5, 1.6, 1.8];

const COLOR_PRESETS: ReadonlyArray<{ value: string; label: string }> = [
  { value: "#2563EB", label: "默认蓝" },
  { value: "#0F766E", label: "墨绿" },
  { value: "#7C3AED", label: "紫罗兰" },
  { value: "#BE123C", label: "玫红" },
  { value: "#334155", label: "深灰" },
  { value: "#B45309", label: "棕橙" },
];

interface ResumeStyleControlsProps {
  value: ResumeStyleSettings;
  onChange: (next: ResumeStyleSettings) => void;
}

export function ResumeStyleControls({ value, onChange }: ResumeStyleControlsProps) {
  const colorValue = /^#[0-9a-fA-F]{6}$/.test(value.themeColor)
    ? value.themeColor
    : "#2563EB";

  return (
    <div className="flex flex-wrap items-center gap-x-5 gap-y-2 rounded-xl border border-slate-200/70 bg-white px-4 py-3 shadow-[0_1px_2px_rgba(15,23,42,0.04)]">
      <div className="flex items-center gap-2">
        <label htmlFor="resume-font-select" className="text-xs text-slate-500">
          字体
        </label>
        <Select
          value={value.font}
          onValueChange={(next) => onChange({ ...value, font: next as ResumeFontOption })}
        >
          <SelectTrigger
            id="resume-font-select"
            className="h-8 w-[108px] border-0 bg-[#f5f6f8] text-xs shadow-none"
          >
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {FONT_OPTIONS.map((option) => (
              <SelectItem key={option.value} value={option.value}>
                {option.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <div className="flex items-center gap-2">
        <label htmlFor="resume-font-size-select" className="text-xs text-slate-500">
          字号
        </label>
        <Select
          value={String(value.fontSize)}
          onValueChange={(next) => onChange({ ...value, fontSize: Number(next) })}
        >
          <SelectTrigger
            id="resume-font-size-select"
            className="h-8 w-[76px] border-0 bg-[#f5f6f8] text-xs shadow-none"
          >
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {FONT_SIZE_OPTIONS.map((size) => (
              <SelectItem key={size} value={String(size)}>
                {size}px
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <div className="flex items-center gap-2">
        <label htmlFor="resume-line-height-select" className="text-xs text-slate-500">
          行距
        </label>
        <Select
          value={String(value.lineHeight)}
          onValueChange={(next) => onChange({ ...value, lineHeight: Number(next) })}
        >
          <SelectTrigger
            id="resume-line-height-select"
            className="h-8 w-[76px] border-0 bg-[#f5f6f8] text-xs shadow-none"
          >
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {LINE_HEIGHT_OPTIONS.map((lineHeight) => (
              <SelectItem key={lineHeight} value={String(lineHeight)}>
                {lineHeight}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <div className="flex items-center gap-2">
        <span className="text-xs text-slate-500">主题色</span>
        <div className="flex items-center gap-1.5">
          {COLOR_PRESETS.map((preset) => {
            const selected = value.themeColor.toUpperCase() === preset.value.toUpperCase();
            return (
              <button
                key={preset.value}
                type="button"
                title={preset.label}
                aria-label={`主题色 ${preset.label}`}
                aria-pressed={selected}
                onClick={() => onChange({ ...value, themeColor: preset.value })}
                className={`h-5 w-5 rounded-full border-2 transition ${
                  selected ? "border-slate-700 ring-2 ring-slate-300" : "border-white"
                }`}
                style={{ backgroundColor: preset.value }}
              />
            );
          })}
          <input
            type="color"
            aria-label="自定义主题色"
            title="自定义主题色"
            value={colorValue}
            onChange={(event) => onChange({ ...value, themeColor: event.target.value })}
            className="h-6 w-7 cursor-pointer rounded border border-slate-300 bg-white p-0.5"
          />
        </div>
      </div>
    </div>
  );
}
