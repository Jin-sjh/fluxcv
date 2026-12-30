/**
 * 简历导出共享工具：文件名净化、文本/Blob 下载与 PNG 长图捕获。
 * 仅在前端调用时访问 DOM，纯函数可被 node 单测直接导入。
 */

export type TextExportFormat = "markup" | "text";

export const TEXT_EXPORT_INFO: Record<TextExportFormat, { extension: "md" | "txt"; mime: string }> = {
  markup: { extension: "md", mime: "text/markdown;charset=utf-8" },
  text: { extension: "txt", mime: "text/plain;charset=utf-8" },
};

/** 文件名去掉 Windows/Unix 非法字符并修剪首尾空白；清理后为空时回退 resume-<id>。 */
export function safeFilename(title: string, resumeId: string): string {
  const cleaned = title.replace(/[\\/:*?"<>|]/g, "_").trim();
  return cleaned || `resume-${resumeId}`;
}

export function exportFilename(title: string, resumeId: string, extension: string): string {
  return `${safeFilename(title, resumeId)}.${extension}`;
}

/** 长图默认 2 倍像素比；高度乘 2 超过安全阈值或 2 倍画布总面积超限时降为 1 倍，避免 canvas 截断或失败。 */
export const MAX_CANVAS_HEIGHT = 16000;
export const MAX_CANVAS_AREA = 16_000_000;
export const A4_CAPTURE_WIDTH = 794;

export function computePixelRatio(
  height: number,
  maxCanvasHeight = MAX_CANVAS_HEIGHT,
  width = A4_CAPTURE_WIDTH
): number {
  if (!Number.isFinite(height) || height <= 0) return 2;
  const safeWidth = Number.isFinite(width) && width > 0 ? width : A4_CAPTURE_WIDTH;
  const tooTall = height * 2 > maxCanvasHeight;
  const tooLarge = safeWidth * height * 4 > MAX_CANVAS_AREA;
  return tooTall || tooLarge ? 1 : 2;
}

export function normalizePngError(error: unknown): string {
  if (error instanceof Error && error.message.startsWith("PNG 导出失败")) {
    return error.message;
  }
  return "PNG 导出失败，请稍后重试";
}

async function waitForFonts(timeoutMs: number): Promise<void> {
  const fonts = typeof document !== "undefined" ? document.fonts : undefined;
  if (!fonts?.ready) return;
  await Promise.race([
    fonts.ready.then(() => undefined),
    new Promise<void>((resolve) => window.setTimeout(resolve, timeoutMs)),
  ]);
}

async function waitForImages(node: HTMLElement, timeoutMs: number): Promise<void> {
  const images = Array.from(node.querySelectorAll("img"));
  if (images.length === 0) return;
  await Promise.all(
    images.map(
      (img) =>
        new Promise<void>((resolve) => {
          if (img.complete) {
            resolve();
            return;
          }
          const finish = () => {
            img.removeEventListener("load", finish);
            img.removeEventListener("error", finish);
            window.clearTimeout(timer);
            resolve();
          };
          img.addEventListener("load", finish);
          img.addEventListener("error", finish);
          const timer = window.setTimeout(finish, timeoutMs);
        })
    )
  );
}

function nextFrame(): Promise<void> {
  return new Promise((resolve) => {
    if (typeof window === "undefined" || typeof window.requestAnimationFrame !== "function") {
      resolve();
      return;
    }
    window.requestAnimationFrame(() => resolve());
  });
}

export interface CaptureResumePngOptions {
  maxCanvasHeight?: number;
  mediaTimeoutMs?: number;
}

/**
 * 用 html-to-image 把离屏预览节点捕获为白底 PNG Blob（完整高度、A4 宽度）。
 * 库只在调用时动态加载；任何失败都归一为以「PNG 导出失败」开头的可读错误。
 */
export async function captureResumePng(
  node: HTMLElement,
  options: CaptureResumePngOptions = {}
): Promise<Blob> {
  const mediaTimeoutMs = options.mediaTimeoutMs ?? 3000;
  try {
    await waitForFonts(mediaTimeoutMs);
    await waitForImages(node, mediaTimeoutMs);
    await nextFrame();
    await nextFrame();
    const width = node.scrollWidth || node.offsetWidth;
    const height = node.scrollHeight || node.offsetHeight;
    if (!width || !height) {
      throw new Error("PNG 导出失败：渲染区域为空");
    }
    const pixelRatio = computePixelRatio(height, options.maxCanvasHeight, width);
    const { toBlob } = await import("html-to-image");
    const blob = await toBlob(node, {
      width,
      height,
      pixelRatio,
      backgroundColor: "#ffffff",
      imagePlaceholder:
        "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7",
      style: {
        position: "static",
        left: "0",
        top: "0",
        margin: "0",
      },
    });
    if (!blob) {
      throw new Error("PNG 导出失败：未能生成图片");
    }
    return blob;
  } catch (error) {
    throw new Error(normalizePngError(error));
  }
}

export function downloadBlob(filename: string, blob: Blob): void {
  const url = window.URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  window.URL.revokeObjectURL(url);
  document.body.removeChild(anchor);
}

export function downloadText(filename: string, content: string, mime: string): void {
  downloadBlob(filename, new Blob([content], { type: mime }));
}
