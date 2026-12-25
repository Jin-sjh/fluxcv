import type { Metadata } from "next";
import "./globals.css";
import { AdminTokenGate } from "@/components/admin-token-gate";

export const metadata: Metadata = {
  title: "fluxCV (千面CV) - 智能简历助手",
  description:
    "fluxCV（千面CV）是面向求职者的 AI 简历工作台：把经历整理成可复用的经历点库，按岗位与场景选点、冻结快照、A4 实时预览并导出 Markdown / 纯文本；核心流程不依赖 AI，配置模型后解锁 AI 增强。",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="zh-CN">
      <body className="antialiased bg-slate-50">
        {children}
        <AdminTokenGate />
      </body>
    </html>
  );
}
