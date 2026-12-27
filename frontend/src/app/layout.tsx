import type { Metadata } from "next";
import localFont from "next/font/local";
import "./globals.css";
import { AdminTokenGate } from "@/components/admin-token-gate";

const geistSans = localFont({
  src: "./fonts/GeistVF.woff",
  variable: "--font-geist-sans",
  weight: "100 900",
  display: "swap",
});

const geistMono = localFont({
  src: "./fonts/GeistMonoVF.woff",
  variable: "--font-geist-mono",
  weight: "100 900",
  display: "swap",
});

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
      <body
        className={`${geistSans.variable} ${geistMono.variable} bg-canvas font-sans text-ink antialiased`}
      >
        {children}
        <AdminTokenGate />
      </body>
    </html>
  );
}
