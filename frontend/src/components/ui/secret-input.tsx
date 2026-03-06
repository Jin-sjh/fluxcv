"use client";

import { useState, useRef, useCallback } from "react";
import { cn } from "@/lib/utils";
import { Eye, EyeOff, Copy, Check } from "lucide-react";

interface SecretInputProps {
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  className?: string;
  disabled?: boolean;
  showCopyButton?: boolean;
}

export function SecretInput({
  value,
  onChange,
  placeholder = "",
  className,
  disabled = false,
  showCopyButton = false,
}: SecretInputProps) {
  const [showSecret, setShowSecret] = useState(false);
  const [copied, setCopied] = useState(false);
  const [cursorPosition, setCursorPosition] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  const displayValue = showSecret ? value : value ? "*".repeat(value.length) : "";

  const handleInputChange = useCallback(
    (e: React.ChangeEvent<HTMLInputElement>) => {
      const newValue = e.target.value;
      const newCursorPos = e.target.selectionStart || 0;

      if (showSecret) {
        onChange(newValue);
        setCursorPosition(newCursorPos);
      } else {
        const currentLength = value.length;
        const newLength = newValue.length;

        if (newLength > currentLength) {
          const addedChars = newLength - currentLength;
          const insertPos = Math.min(newCursorPos - addedChars, currentLength);
          const before = value.slice(0, insertPos);
          const after = value.slice(insertPos);
          const addedText = newValue.slice(insertPos, insertPos + addedChars);
          onChange(before + addedText + after);
          setCursorPosition(insertPos + addedChars);
        } else if (newLength < currentLength) {
          const deletedChars = currentLength - newLength;
          const deletePos = newCursorPos;
          const before = value.slice(0, deletePos);
          const after = value.slice(deletePos + deletedChars);
          onChange(before + after);
          setCursorPosition(deletePos);
        }
      }
    },
    [value, onChange, showSecret]
  );

  const handleCopy = useCallback(async () => {
    if (value) {
      try {
        await navigator.clipboard.writeText(value);
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
      } catch (err) {
        console.error("Failed to copy:", err);
      }
    }
  }, [value]);

  const handleKeyDown = useCallback(
    (e: React.KeyboardEvent<HTMLInputElement>) => {
      if (e.key === "Backspace" || e.key === "Delete") {
        e.stopPropagation();
      }
    },
    []
  );

  return (
    <div className="relative flex items-center">
      <input
        ref={inputRef}
        type="text"
        value={displayValue}
        onChange={handleInputChange}
        onKeyDown={handleKeyDown}
        placeholder={placeholder}
        disabled={disabled}
        className={cn(
          "flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background",
          "file:border-0 file:bg-transparent file:text-sm file:font-medium placeholder:text-muted-foreground",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2",
          "disabled:cursor-not-allowed disabled:opacity-50",
          showCopyButton ? "pr-20" : "pr-10",
          className
        )}
        style={{ fontFamily: "monospace" }}
        autoComplete="off"
        spellCheck={false}
      />
      <div className="absolute right-1 flex items-center gap-1">
        {showCopyButton && (
          <button
            type="button"
            onClick={handleCopy}
            disabled={!value || disabled}
            className="p-1.5 text-slate-400 hover:text-slate-600 disabled:opacity-50 disabled:cursor-not-allowed"
            title="复制密钥"
          >
            {copied ? (
              <Check className="w-4 h-4 text-green-500" />
            ) : (
              <Copy className="w-4 h-4" />
            )}
          </button>
        )}
        <button
          type="button"
          onClick={() => setShowSecret(!showSecret)}
          disabled={disabled}
          className="p-1.5 text-slate-400 hover:text-slate-600 disabled:opacity-50 disabled:cursor-not-allowed"
          title={showSecret ? "隐藏密钥" : "显示密钥"}
        >
          {showSecret ? (
            <EyeOff className="w-4 h-4" />
          ) : (
            <Eye className="w-4 h-4" />
          )}
        </button>
      </div>
    </div>
  );
}
