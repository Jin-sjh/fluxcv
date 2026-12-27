"use client";

import { forwardRef, useEffect, useImperativeHandle, useRef } from "react";
import { Textarea } from "@/components/ui/textarea";
import type { QuickModule } from "@/lib/resume-source";

interface ResumeCodeEditorProps {
  value: string;
  onChange: (value: string) => void;
  readOnly: boolean;
}

export interface ResumeCodeEditorHandle {
  insertQuickModule: (module: QuickModule) => void;
}

export const ResumeCodeEditor = forwardRef<ResumeCodeEditorHandle, ResumeCodeEditorProps>(
  function ResumeCodeEditor({ value, onChange, readOnly }, ref) {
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

    useImperativeHandle(ref, () => ({ insertQuickModule: insertModule }));

    return (
      <div className="space-y-2">
        <Textarea
          ref={textareaRef}
          aria-label="简历源码"
          value={value}
          onChange={(event) => onChange(event.target.value)}
          readOnly={readOnly}
          spellCheck={false}
          placeholder="@[name](姓名: 张三)"
          className={`min-h-[520px] resize-y rounded-lg bg-hairline-soft font-mono text-xs leading-6 ${
            readOnly ? "text-slate-600" : "text-slate-800"
          }`}
        />
        <p className="text-xs text-slate-500">
          支持 @[key](值)、# 标题、::模块、- 要点；行首两个空格加 - 为二级要点。
        </p>
      </div>
    );
  }
);
