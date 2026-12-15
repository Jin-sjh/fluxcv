import type { Metadata } from "next";
import "./globals.css";
import { AdminTokenGate } from "@/components/admin-token-gate";

export const metadata: Metadata = {
  title: "fluxCV (千面CV) - 智能简历助手",
  description: "千面千变，让每一份投递都精准命中招聘需求",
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
