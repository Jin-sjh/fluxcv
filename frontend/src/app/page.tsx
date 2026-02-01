"use client";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Sparkles, FileText, MessageCircle, Target } from "lucide-react";
import Link from "next/link";

export default function Home() {
  return (
    <main className="min-h-screen bg-gradient-to-br from-slate-50 to-blue-50">
      {/* Header */}
      <header className="border-b bg-white/80 backdrop-blur-sm sticky top-0 z-50">
        <div className="max-w-6xl mx-auto px-4 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center">
              <Sparkles className="w-5 h-5 text-white" />
            </div>
            <span className="font-bold text-xl text-slate-900">fluxCV</span>
          </div>
          <nav className="flex items-center gap-4">
            <Link href="/onboarding">
              <Button variant="ghost">开始体验</Button>
            </Link>
          </nav>
        </div>
      </header>

      {/* Hero Section */}
      <section className="py-20 px-4">
        <div className="max-w-4xl mx-auto text-center">
          <Badge className="mb-6 bg-blue-100 text-blue-700 hover:bg-blue-100">
            AI 驱动的智能简历助手
          </Badge>
          <h1 className="text-5xl font-bold text-slate-900 mb-6 leading-tight">
            千面千变
            <span className="text-blue-600">精准命中</span>
            每一份机会
          </h1>
          <p className="text-xl text-slate-600 mb-10 max-w-2xl mx-auto">
            通过 AI 深度挖掘你的经历，建立全能元数据仓库，
            基于目标 JD 生成高度匹配的个性化简历
          </p>
          <div className="flex gap-4 justify-center">
            <Link href="/onboarding">
              <Button size="lg" className="bg-blue-600 hover:bg-blue-700">
                <MessageCircle className="w-5 h-5 mr-2" />
                开始 AI 访谈
              </Button>
            </Link>
            <Link href="/resume">
              <Button size="lg" variant="outline">
                <FileText className="w-5 h-5 mr-2" />
                生成简历
              </Button>
            </Link>
          </div>
        </div>
      </section>

      {/* Features */}
      <section className="py-20 px-4 bg-white">
        <div className="max-w-6xl mx-auto">
          <h2 className="text-3xl font-bold text-center text-slate-900 mb-12">
            三大核心能力
          </h2>
          <div className="grid md:grid-cols-3 gap-8">
            <Card className="p-6 hover:shadow-lg transition-shadow">
              <div className="w-12 h-12 bg-blue-100 rounded-xl flex items-center justify-center mb-4">
                <MessageCircle className="w-6 h-6 text-blue-600" />
              </div>
              <h3 className="text-xl font-semibold mb-2">AI 深度访谈</h3>
              <p className="text-slate-600">
                像朋友一样聊天，挖掘你意想不到的亮点经历，自动转化为 STAR 结构
              </p>
            </Card>
            <Card className="p-6 hover:shadow-lg transition-shadow">
              <div className="w-12 h-12 bg-orange-100 rounded-xl flex items-center justify-center mb-4">
                <Target className="w-6 h-6 text-orange-600" />
              </div>
              <h3 className="text-xl font-semibold mb-2">JD 精准匹配</h3>
              <p className="text-slate-600">
                智能解析职位描述，发现能力 Gap，启发式追问帮你补齐短板
              </p>
            </Card>
            <Card className="p-6 hover:shadow-lg transition-shadow">
              <div className="w-12 h-12 bg-green-100 rounded-xl flex items-center justify-center mb-4">
                <FileText className="w-6 h-6 text-green-600" />
              </div>
              <h3 className="text-xl font-semibold mb-2">千面简历生成</h3>
              <p className="text-slate-600">
                同一段经历，根据不同 JD 自动调整侧重点，生成 ATS 友好简历
              </p>
            </Card>
          </div>
        </div>
      </section>

      {/* How it works */}
      <section className="py-20 px-4">
        <div className="max-w-4xl mx-auto">
          <h2 className="text-3xl font-bold text-center text-slate-900 mb-12">
            使用流程
          </h2>
          <div className="space-y-8">
            {[
              { step: "01", title: "填写基本信息", desc: "录入你的教育背景、项目经历、荣誉奖项等基础信息" },
              { step: "02", title: "选择意向岗位", desc: "产品、运营、开发，AI 会调整对应的面试官人设" },
              { step: "03", title: "聊天式挖掘", desc: "像和朋友聊天一样，深度挖掘你的经历亮点" },
              { step: "04", title: "建立元数据仓库", desc: "AI 自动将经历转化为 STAR 结构并标签化存储" },
              { step: "05", title: "投喂目标 JD", desc: "粘贴你想投递的职位描述" },
              { step: "06", title: "生成匹配简历", desc: "AI 根据 JD 关键词动态调整，生成高匹配度简历" },
            ].map((item, index) => (
              <div key={index} className="flex items-start gap-6">
                <div className="w-16 h-16 bg-blue-600 rounded-2xl flex items-center justify-center flex-shrink-0">
                  <span className="text-white font-bold text-xl">{item.step}</span>
                </div>
                <div>
                  <h3 className="text-xl font-semibold text-slate-900 mb-1">{item.title}</h3>
                  <p className="text-slate-600">{item.desc}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="py-8 px-4 border-t bg-white">
        <div className="max-w-6xl mx-auto text-center text-slate-500">
          <p>fluxCV (千面CV) - 让每一份投递都精准命中</p>
        </div>
      </footer>
    </main>
  );
}
