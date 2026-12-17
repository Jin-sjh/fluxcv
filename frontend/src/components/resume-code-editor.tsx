"use client";

import { useEffect, useRef } from "react";
import { Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { QUICK_MODULES, type QuickModule } from "@/lib/resume-source";

interface ResumeCodeEditorProps {
  value: string;
  onChange: (value: string) => void;
  readOnly: boolean;
}

export function ResumeCodeEditor({ value, onChange, readOnly }: ResumeCodeEditorProps) {
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const pendingCursorRef = useRef<number | null>(null);

  useEffect(() => {
    const cursor = pendingCursorRef.current;
    if (cursor === null) return;
    const textarea = textareaRef.current;
    if (!textarea) return;
    pendingCursorRef.current = null;
    textarea.focus();
    textarea.setSelectionRange(cursor, cursor);
  }, [value]);

  const insertModule = (module: QuickModule) => {
    if (readOnly) return;
    const textarea = textareaRef.current;
    const focused = textarea !== null && document.activeElement === textarea;
    const start = focused && textarea ? textarea.selectionStart : value.length;
    const end = focused && textarea ? textarea.selectionEnd : value.length;
    const before = value.slice(0, start);
    const after = value.slice(end);
    const leading = before.length > 0 && !before.endsWith("\n") ? "\n" : "";
    const trailing = after.length > 0 && !after.startsWith("\n") ? "\n" : "";
    const line = `::${module.key} ${module.title}`;
    const next = `${before}${leading}${line}${trailing}${after}`;
    pendingCursorRef.current = before.length + leading.length + line.length;
    onChange(next);
  };

  return (
    <div className="space-y-2">
      <div className="space-y-1.5">
        <p className="text-xs text-slate-500">快捷插入模块</p>
        <div className="flex flex-wrap gap-1.5">
          {QUICK_MODULES.map((module) => (
            <Button
              key={module.key}
              type="button"
              variant="outline"
              size="sm"
              disabled={readOnly}
              onMouseDown={(event) => event.preventDefault()}
              onClick={() => insertModule(module)}
              className="h-7 gap-1 px-2 text-xs"
            >
              <Plus className="h-3 w-3" aria-hidden />
              {module.title}
            </Button>
          ))}
        </div>
      </div>
      <Textarea
        ref={textareaRef}
        aria-label="简历源码"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        readOnly={readOnly}
        spellCheck={false}
        placeholder="@[name](姓名: 张三)"
        className={`min-h-[520px] resize-y font-mono text-xs leading-6 ${
          readOnly ? "bg-slate-50 text-slate-600" : "bg-white"
        }`}
      />
      <p className="text-xs text-slate-500">
        支持 @[key](值)、# 标题、::模块、- 要点；行首两个空格加 - 为二级要点。
      </p>
    </div>
  );
}
