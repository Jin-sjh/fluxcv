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

/** 长图默认 2 倍像素比；高度乘 2 超过安全阈值时降为 1 倍，避免 canvas 尺寸超限截断。 */
export const MAX_CANVAS_HEIGHT = 16000;

export function computePixelRatio(height: number, maxCanvasHeight = MAX_CANVAS_HEIGHT): number {
  if (!Number.isFinite(height) || height <= 0) return 2;
  return height * 2 > maxCanvasHeight ? 1 : 2;
}

export function normalizePngError(error: unknown): string {
  if (error instanceof Error && error.message.startsWith("PNG 导出失败")) {
    return error.message;
  }
  return "PNG 导出失败，请稍后重试";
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
