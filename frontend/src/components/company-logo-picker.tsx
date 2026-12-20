"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { Search, Upload } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { apiClient } from "@/lib/api-client";
import { searchCompanyLogos } from "@/lib/company-logos";

const MAX_UPLOAD_BYTES = 2 * 1024 * 1024;

interface CompanyLogoPickerProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onSelect: (logoUrl: string) => void;
  /** 当前条目的组织/学校名，用于把匹配的内置 Logo 排在前面 */
  suggestedName?: string;
}

export function CompanyLogoPicker({
  open,
  onOpenChange,
  onSelect,
  suggestedName = "",
}: CompanyLogoPickerProps) {
  const [query, setQuery] = useState("");
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (open) {
      setQuery("");
      setError(null);
    }
  }, [open]);

  const items = useMemo(
    () => searchCompanyLogos(query, suggestedName),
    [query, suggestedName]
  );

  const handleUpload = async (file: File | undefined) => {
    if (!file) return;
    if (file.size > MAX_UPLOAD_BYTES) {
      setError("图片不能超过 2MB");
      return;
    }
    setUploading(true);
    setError(null);
    try {
      const result = await apiClient.uploadLogo(file);
      onSelect(result.url);
    } catch (uploadError) {
      setError(uploadError instanceof Error ? uploadError.message : "上传 Logo 失败");
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-xl gap-3 p-5">
        <DialogHeader>
          <DialogTitle className="text-base">选择公司 Logo</DialogTitle>
          <DialogDescription className="text-xs">
            从内置常见公司图标中选择，或上传本地图片（PNG / JPEG / WebP / GIF，不超过 2MB）。
          </DialogDescription>
        </DialogHeader>

        <div className="relative">
          <Search
            aria-hidden
            className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400"
          />
          <Input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="搜索公司名称，如：字节、腾讯、美团"
            aria-label="搜索公司 Logo"
            className="h-8 pl-8 text-xs"
          />
        </div>

        {items.length === 0 ? (
          <p className="rounded-md border border-dashed border-slate-200 px-3 py-6 text-center text-xs text-slate-500">
            没有匹配的内置 Logo，可以上传本地图片。
          </p>
        ) : (
          <div className="grid max-h-64 grid-cols-2 gap-1.5 overflow-y-auto pr-1 sm:grid-cols-3">
            {items.map((item) => (
              <button
                key={item.logo}
                type="button"
                onClick={() => onSelect(item.logo)}
                aria-label={`使用 ${item.name} 的 Logo`}
                className="flex items-center gap-2 rounded-md border border-slate-200 bg-white px-2.5 py-2 text-left text-xs text-slate-700 transition hover:border-[#2563EB]/50 hover:bg-[#eef4ff] hover:text-[#2563EB]"
              >
                {/* eslint-disable-next-line @next/next/no-img-element -- 内置 Logo 是静态 SVG，不需要 next/image 优化 */}
                <img
                  src={item.logo}
                  alt=""
                  className="h-5 w-auto max-w-[72px] shrink-0 object-contain"
                  loading="lazy"
                />
                <span className="truncate">{item.name}</span>
              </button>
            ))}
          </div>
        )}

        {error && (
          <p role="alert" className="text-xs text-red-600">
            {error}
          </p>
        )}

        <div className="flex items-center justify-between gap-2 border-t border-slate-100 pt-3">
          <span className="text-[11px] text-slate-400">
            找不到需要的公司？上传一张图片作为 Logo。
          </span>
          <input
            ref={fileInputRef}
            type="file"
            accept="image/png,image/jpeg,image/webp,image/gif"
            className="hidden"
            onChange={(event) => void handleUpload(event.target.files?.[0])}
          />
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={uploading}
            onClick={() => fileInputRef.current?.click()}
            className="h-8 shrink-0 gap-1.5 text-xs"
          >
            <Upload className="h-3.5 w-3.5" aria-hidden />
            {uploading ? "上传中…" : "上传图片"}
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
