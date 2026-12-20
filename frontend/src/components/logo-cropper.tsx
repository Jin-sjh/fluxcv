"use client";

import { useRef, useState } from "react";
import type { PointerEvent as ReactPointerEvent } from "react";
import { Button } from "@/components/ui/button";

interface CropRect {
  x: number;
  y: number;
  w: number;
  h: number;
}

type DragMode = "move" | "nw" | "ne" | "sw" | "se";

interface DragState {
  mode: DragMode;
  startClientX: number;
  startClientY: number;
  rect: CropRect;
  scale: number;
}

interface LogoCropperProps {
  image: HTMLImageElement;
  imageUrl: string;
  uploading: boolean;
  onBack: () => void;
  onUseOriginal: () => void;
  onConfirm: (file: File) => void;
  onError: (message: string) => void;
}

const MAX_EXPORT_SIDE = 512;
const MAX_UPLOAD_BYTES = 2 * 1024 * 1024;
const CORNERS: readonly DragMode[] = ["nw", "ne", "sw", "se"];
const CORNER_CLASS: Record<string, string> = {
  nw: "left-0 top-0 cursor-nwse-resize",
  ne: "right-0 top-0 cursor-nesw-resize",
  sw: "left-0 bottom-0 cursor-nesw-resize",
  se: "right-0 bottom-0 cursor-nwse-resize",
};

function clamp(value: number, min: number, max: number): number {
  return Math.min(Math.max(value, min), max);
}

/** 自动裁边：透明图按 alpha 边界，不透明图按近白背景边界；全空时退回整图。 */
function detectContentRect(image: HTMLImageElement): CropRect {
  const full: CropRect = { x: 0, y: 0, w: image.naturalWidth, h: image.naturalHeight };
  const maxSide = 512;
  const scale = Math.min(1, maxSide / Math.max(full.w, full.h));
  const sw = Math.max(1, Math.round(full.w * scale));
  const sh = Math.max(1, Math.round(full.h * scale));
  const canvas = document.createElement("canvas");
  canvas.width = sw;
  canvas.height = sh;
  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  if (!ctx) return full;
  ctx.drawImage(image, 0, 0, sw, sh);
  const { data } = ctx.getImageData(0, 0, sw, sh);
  let hasTransparency = false;
  for (let i = 3; i < data.length; i += 4) {
    if (data[i] < 250) {
      hasTransparency = true;
      break;
    }
  }
  let minX = sw;
  let minY = sh;
  let maxX = -1;
  let maxY = -1;
  for (let y = 0; y < sh; y++) {
    for (let x = 0; x < sw; x++) {
      const i = (y * sw + x) * 4;
      const isContent = hasTransparency
        ? data[i + 3] > 16
        : !(data[i] > 245 && data[i + 1] > 245 && data[i + 2] > 245);
      if (isContent) {
        if (x < minX) minX = x;
        if (x > maxX) maxX = x;
        if (y < minY) minY = y;
        if (y > maxY) maxY = y;
      }
    }
  }
  if (maxX < 0) return full;
  const x0 = Math.max(0, Math.floor(minX / scale));
  const y0 = Math.max(0, Math.floor(minY / scale));
  const x1 = Math.min(full.w, Math.ceil((maxX + 1) / scale));
  const y1 = Math.min(full.h, Math.ceil((maxY + 1) / scale));
  return { x: x0, y: y0, w: Math.max(1, x1 - x0), h: Math.max(1, y1 - y0) };
}

export function LogoCropper({
  image,
  imageUrl,
  uploading,
  onBack,
  onUseOriginal,
  onConfirm,
  onError,
}: LogoCropperProps) {
  const imgW = image.naturalWidth;
  const imgH = image.naturalHeight;
  const [crop, setCrop] = useState<CropRect>(() => detectContentRect(image));
  const [exporting, setExporting] = useState(false);
  const imgRef = useRef<HTMLImageElement>(null);
  const dragRef = useRef<DragState | null>(null);
  const busy = uploading || exporting;

  const beginDrag = (mode: DragMode, event: ReactPointerEvent<HTMLElement>) => {
    if (busy) return;
    const imgEl = imgRef.current;
    if (!imgEl) return;
    const rect = imgEl.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    event.preventDefault();
    event.stopPropagation();
    event.currentTarget.setPointerCapture(event.pointerId);
    dragRef.current = {
      mode,
      startClientX: event.clientX,
      startClientY: event.clientY,
      rect: crop,
      scale: rect.width / imgW,
    };
  };

  const handlePointerMove = (event: ReactPointerEvent<HTMLDivElement>) => {
    const drag = dragRef.current;
    if (!drag) return;
    const dx = (event.clientX - drag.startClientX) / drag.scale;
    const dy = (event.clientY - drag.startClientY) / drag.scale;
    const minSize = Math.min(12 / drag.scale, imgW, imgH);
    const base = drag.rect;
    if (drag.mode === "move") {
      setCrop({
        ...base,
        x: Math.round(clamp(base.x + dx, 0, imgW - base.w)),
        y: Math.round(clamp(base.y + dy, 0, imgH - base.h)),
      });
      return;
    }
    let left = base.x;
    let top = base.y;
    let right = base.x + base.w;
    let bottom = base.y + base.h;
    if (drag.mode.includes("w")) left = clamp(base.x + dx, 0, right - minSize);
    if (drag.mode.includes("e")) right = clamp(right + dx, left + minSize, imgW);
    if (drag.mode.includes("n")) top = clamp(base.y + dy, 0, bottom - minSize);
    if (drag.mode.includes("s")) bottom = clamp(bottom + dy, top + minSize, imgH);
    setCrop({
      x: Math.round(left),
      y: Math.round(top),
      w: Math.max(1, Math.round(right - left)),
      h: Math.max(1, Math.round(bottom - top)),
    });
  };

  const endDrag = () => {
    dragRef.current = null;
  };

  const exportScale = Math.min(1, MAX_EXPORT_SIDE / Math.max(crop.w, crop.h));
  const outW = Math.max(1, Math.round(crop.w * exportScale));
  const outH = Math.max(1, Math.round(crop.h * exportScale));

  const backgroundStyle = {
    backgroundImage: `url(${imageUrl})`,
    backgroundRepeat: "no-repeat",
    backgroundSize: `${(imgW / crop.w) * 100}% ${(imgH / crop.h) * 100}%`,
    backgroundPosition: `${
      crop.w >= imgW ? 0 : (crop.x / (imgW - crop.w)) * 100
    }% ${crop.h >= imgH ? 0 : (crop.y / (imgH - crop.h)) * 100}%`,
  } as const;

  const smallScale = Math.min(96 / crop.w, 18 / crop.h);
  const smallW = Math.max(1, crop.w * smallScale);
  const smallH = Math.max(1, crop.h * smallScale);
  const largeScale = Math.min(200 / crop.w, 64 / crop.h);
  const largeW = Math.max(1, crop.w * largeScale);
  const largeH = Math.max(1, crop.h * largeScale);

  const handleConfirm = () => {
    if (busy) return;
    setExporting(true);
    const canvas = document.createElement("canvas");
    canvas.width = outW;
    canvas.height = outH;
    const ctx = canvas.getContext("2d");
    if (!ctx) {
      setExporting(false);
      onError("无法处理图片，请更换文件");
      return;
    }
    ctx.drawImage(image, crop.x, crop.y, crop.w, crop.h, 0, 0, outW, outH);
    canvas.toBlob((blob) => {
      setExporting(false);
      if (!blob) {
        onError("无法生成裁剪后的图片，请更换文件");
        return;
      }
      if (blob.size > MAX_UPLOAD_BYTES) {
        onError("裁剪后的图片超过 2MB，请缩小裁剪范围");
        return;
      }
      onConfirm(new File([blob], "logo.png", { type: "image/png" }));
    }, "image/png");
  };

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-center rounded-md border border-slate-200 bg-slate-50 p-3">
        <div className="relative inline-block max-w-full overflow-hidden rounded-md">
          {/* eslint-disable-next-line @next/next/no-img-element -- 本地选择的图片用 object URL 预览 */}
          <img
            ref={imgRef}
            src={imageUrl}
            alt="待裁剪的 Logo"
            draggable={false}
            className="block max-h-[220px] max-w-full select-none"
          />
          <div
            className="absolute cursor-move touch-none border border-white shadow-[0_0_0_9999px_rgba(15,23,42,0.45)]"
            style={{
              left: `${(crop.x / imgW) * 100}%`,
              top: `${(crop.y / imgH) * 100}%`,
              width: `${(crop.w / imgW) * 100}%`,
              height: `${(crop.h / imgH) * 100}%`,
            }}
            onPointerDown={(event) => beginDrag("move", event)}
            onPointerMove={handlePointerMove}
            onPointerUp={endDrag}
            onPointerCancel={endDrag}
          >
            {CORNERS.map((corner) => (
              <span
                key={corner}
                role="presentation"
                className={`absolute h-3 w-3 touch-none rounded-[2px] border border-slate-300 bg-white shadow ${CORNER_CLASS[corner]}`}
                onPointerDown={(event) => beginDrag(corner, event)}
              />
            ))}
          </div>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
        <span>裁剪范围 {crop.w} × {crop.h}，输出 {outW} × {outH}</span>
        <span className="text-slate-300">|</span>
        <button
          type="button"
          className="text-[#2563EB] hover:underline disabled:cursor-not-allowed disabled:opacity-50"
          disabled={busy}
          onClick={() => setCrop(detectContentRect(image))}
        >
          自动裁边
        </button>
        <button
          type="button"
          className="text-[#2563EB] hover:underline disabled:cursor-not-allowed disabled:opacity-50"
          disabled={busy}
          onClick={() => setCrop({ x: 0, y: 0, w: imgW, h: imgH })}
        >
          整图
        </button>
      </div>

      <div className="rounded-md border border-slate-200 p-3">
        <p className="mb-2 text-xs font-medium text-slate-600">效果预览</p>
        <div className="flex flex-wrap items-center gap-4">
          <span
            aria-hidden
            className="shrink-0 rounded-[4px] border border-slate-100 bg-white"
            style={{ ...backgroundStyle, width: largeW, height: largeH }}
          />
          <div className="min-w-0 flex-1">
            <div
              className="flex items-start gap-2 rounded-[4px] px-2.5 py-1.5 text-[14px] leading-snug"
              style={{ backgroundColor: "rgba(43, 77, 177, 0.07)" }}
            >
              <span className="inline-flex h-[1.375em] shrink-0 items-center">
                <span
                  aria-hidden
                  className="block rounded-[3px]"
                  style={{ ...backgroundStyle, width: smallW, height: smallH }}
                />
              </span>
              <div className="flex min-w-0 flex-1 flex-wrap items-baseline gap-x-1.5 text-[#4B5563]">
                <span className="font-bold text-[#111827]">公司名称</span>
                <span>— 2024.07-至今 | 岗位名称</span>
              </div>
            </div>
            <p className="mt-1.5 text-[11px] text-slate-400">预览按简历条目中的实际显示尺寸（18px 高，最宽 96px）等比缩放。</p>
          </div>
        </div>
      </div>

      <div className="flex items-center justify-between gap-2 border-t border-slate-100 pt-3">
        <Button
          type="button"
          variant="ghost"
          size="sm"
          disabled={busy}
          onClick={onBack}
          className="h-8 px-2 text-xs text-slate-500"
        >
          返回
        </Button>
        <div className="flex items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={busy}
            onClick={onUseOriginal}
            className="h-8 text-xs"
          >
            直接使用原图
          </Button>
          <Button
            type="button"
            size="sm"
            disabled={busy}
            onClick={handleConfirm}
            className="h-8 text-xs"
          >
            {busy ? "处理中…" : "使用裁剪结果"}
          </Button>
        </div>
      </div>
    </div>
  );
}
