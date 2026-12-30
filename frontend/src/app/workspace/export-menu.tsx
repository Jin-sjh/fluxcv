"use client";

import { useRef, useState, type KeyboardEvent } from "react";
import * as PopoverPrimitive from "@radix-ui/react-popover";
import { ChevronDown, Download, FileImage, FileText, Printer } from "lucide-react";
import { Button } from "@/components/ui/button";

export type ExportAction = "markdown" | "text" | "pdf" | "png";

const EXPORT_ITEMS: ReadonlyArray<{
  action: ExportAction;
  label: string;
  icon: typeof FileText;
}> = [
  { action: "markdown", label: "Markdown (.md)", icon: FileText },
  { action: "text", label: "纯文本 (.txt)", icon: FileText },
  { action: "pdf", label: "PDF（打印另存）", icon: Printer },
  { action: "png", label: "PNG 长图 (.png)", icon: FileImage },
];

interface ExportMenuProps {
  onSelect: (action: ExportAction) => void;
  busy?: boolean;
}

export function ExportMenu({ onSelect, busy = false }: ExportMenuProps) {
  const [open, setOpen] = useState(false);
  const contentRef = useRef<HTMLDivElement>(null);

  const focusItem = (index: number) => {
    const items = Array.from(
      contentRef.current?.querySelectorAll<HTMLButtonElement>('[role="menuitem"]:not([disabled])') ?? []
    );
    if (items.length === 0) return;
    const clamped = ((index % items.length) + items.length) % items.length;
    items[clamped]?.focus();
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    const items = Array.from(
      event.currentTarget.querySelectorAll<HTMLButtonElement>('[role="menuitem"]:not([disabled])')
    );
    if (items.length === 0) return;
    const current = items.indexOf(document.activeElement as HTMLButtonElement);
    if (event.key === "ArrowDown") {
      event.preventDefault();
      focusItem(current < 0 ? 0 : current + 1);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      focusItem(current <= 0 ? items.length - 1 : current - 1);
    } else if (event.key === "Home") {
      event.preventDefault();
      focusItem(0);
    } else if (event.key === "End") {
      event.preventDefault();
      focusItem(items.length - 1);
    }
  };

  return (
    <PopoverPrimitive.Root
      open={open}
      onOpenChange={(next) => {
        if (!busy) setOpen(next);
      }}
    >
      <PopoverPrimitive.Trigger asChild>
        <Button
          type="button"
          size="sm"
          disabled={busy}
          aria-haspopup="menu"
          className="h-8 gap-1.5 bg-ink text-white hover:bg-ink/85"
        >
          <Download className="h-4 w-4" aria-hidden />
          {busy ? "导出中…" : "导出"}
          <ChevronDown className="h-3.5 w-3.5" aria-hidden />
        </Button>
      </PopoverPrimitive.Trigger>
      <PopoverPrimitive.Portal>
        <PopoverPrimitive.Content
          ref={contentRef}
          align="end"
          sideOffset={6}
          role="menu"
          aria-label="导出格式"
          onOpenAutoFocus={(event) => {
            event.preventDefault();
            window.requestAnimationFrame(() => focusItem(0));
          }}
          onKeyDown={handleKeyDown}
          className="z-50 w-56 rounded-md border border-hairline bg-elevated p-1 shadow-level-2 focus:outline-none"
        >
          {EXPORT_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.action}
                type="button"
                role="menuitem"
                disabled={busy}
                onClick={() => {
                  setOpen(false);
                  onSelect(item.action);
                }}
                className="flex w-full items-center gap-2 rounded px-2.5 py-2 text-left text-sm text-body transition-colors hover:bg-hairline-soft hover:text-ink focus-visible:bg-hairline-soft focus-visible:outline-none disabled:pointer-events-none disabled:opacity-50"
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden />
                {item.label}
              </button>
            );
          })}
        </PopoverPrimitive.Content>
      </PopoverPrimitive.Portal>
    </PopoverPrimitive.Root>
  );
}
