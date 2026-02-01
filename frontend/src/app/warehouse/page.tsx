"use client";

import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { Sparkles, Database, Edit2, Trash2, Plus, FileText } from "lucide-react";
import Link from "next/link";

// 模拟经历数据
const MOCK_EXPERIENCES = [
  {
    id: "1",
    type: "internship",
    company: "某某科技公司",
    role: "产品运营实习生",
    time: "2024.06 - 2024.09",
    raw_input: "我负责管微信群，发发公告，组织活动",
    refined_content: {
      situation: "负责公司核心用户社群的日常运营",
      task: "需要提升社群活跃度和用户留存",
      action: "制定社群 SOP，策划线上线下活动，建立用户分层体系",
      result: "社群日活提升 40%，用户留存率从 30% 提升至 55%",
    },
    tags: ["社群运营", "用户增长", "数据分析"],
  },
  {
    id: "2",
    type: "project",
    company: "校园创业项目",
    role: "项目负责人",
    time: "2023.09 - 2024.03",
    raw_input: "和同学一起做了个二手交易小程序",
    refined_content: {
      situation: "发现校园内二手交易需求旺盛但缺乏可靠平台",
      task: "带领团队开发校园二手交易平台",
      action: "负责需求调研、产品设计、协调开发",
      result: "MVP 上线首月获得 1000+ 用户，月交易额突破 5 万元",
    },
    tags: ["产品设计", "项目管理", "用户调研"],
  },
  {
    id: "3",
    type: "campus",
    company: "学生会",
    role: "宣传部部长",
    time: "2022.09 - 2023.06",
    raw_input: "在学生会做宣传工作，写推文做海报",
    refined_content: {
      situation: "学生会活动宣传效果不佳，参与度低",
      task: "提升活动宣传效果和参与度",
      action: "优化推文选题和排版，设计系列海报，建立新媒体矩阵",
      result: "推文平均阅读量提升 200%，活动参与人数翻倍",
    },
    tags: ["内容运营", "文案撰写", "PS设计"],
  },
];

const TYPE_LABELS: Record<string, string> = {
  internship: "实习经历",
  project: "项目经历",
  campus: "校园活动",
};

const TYPE_COLORS: Record<string, string> = {
  internship: "bg-blue-100 text-blue-700",
  project: "bg-green-100 text-green-700",
  campus: "bg-purple-100 text-purple-700",
};

export default function WarehousePage() {
  return (
    <div className="min-h-screen bg-slate-50">
      {/* Header */}
      <header className="border-b bg-white sticky top-0 z-50">
        <div className="max-w-6xl mx-auto px-4 h-16 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2">
            <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center">
              <Sparkles className="w-5 h-5 text-white" />
            </div>
            <span className="font-bold text-lg">fluxCV</span>
          </Link>
          <nav className="flex items-center gap-4">
            <Link href="/chat">
              <Button variant="ghost">AI 访谈</Button>
            </Link>
            <Link href="/resume">
              <Button variant="ghost">生成简历</Button>
            </Link>
          </nav>
        </div>
      </header>

      <main className="max-w-6xl mx-auto p-6">
        {/* 页面标题 */}
        <div className="flex items-center justify-between mb-8">
          <div>
            <h1 className="text-2xl font-bold flex items-center gap-2">
              <Database className="w-6 h-6 text-blue-600" />
              我的元数据仓库
            </h1>
            <p className="text-slate-500 mt-1">
              已存储 {MOCK_EXPERIENCES.length} 段经历，AI 会根据 JD 智能选取最匹配的内容
            </p>
          </div>
          <Link href="/chat">
            <Button className="bg-blue-600 hover:bg-blue-700">
              <Plus className="w-4 h-4 mr-2" />
              挖掘新经历
            </Button>
          </Link>
        </div>

        {/* 经历列表 */}
        <div className="space-y-4">
          {MOCK_EXPERIENCES.map((exp) => (
            <Card key={exp.id} className="p-6 hover:shadow-lg transition-shadow">
              <div className="flex items-start justify-between">
                <div className="flex-1">
                  {/* 头部信息 */}
                  <div className="flex items-center gap-3 mb-3">
                    <Badge className={TYPE_COLORS[exp.type]}>
                      {TYPE_LABELS[exp.type]}
                    </Badge>
                    <span className="text-slate-500 text-sm">{exp.time}</span>
                  </div>

                  <h3 className="text-lg font-semibold mb-1">{exp.company}</h3>
                  <p className="text-slate-600 mb-4">{exp.role}</p>

                  <Separator className="my-4" />

                  {/* STAR 结构 */}
                  <div className="space-y-2 text-sm">
                    <div className="flex gap-2">
                      <span className="font-semibold text-slate-700 w-12 flex-shrink-0">背景</span>
                      <span className="text-slate-600">{exp.refined_content.situation}</span>
                    </div>
                    <div className="flex gap-2">
                      <span className="font-semibold text-slate-700 w-12 flex-shrink-0">任务</span>
                      <span className="text-slate-600">{exp.refined_content.task}</span>
                    </div>
                    <div className="flex gap-2">
                      <span className="font-semibold text-slate-700 w-12 flex-shrink-0">行动</span>
                      <span className="text-slate-600">{exp.refined_content.action}</span>
                    </div>
                    <div className="flex gap-2">
                      <span className="font-semibold text-slate-700 w-12 flex-shrink-0">结果</span>
                      <span className="text-slate-600">{exp.refined_content.result}</span>
                    </div>
                  </div>

                  {/* 标签 */}
                  <div className="flex flex-wrap gap-2 mt-4">
                    {exp.tags.map((tag) => (
                      <Badge key={tag} variant="secondary" className="bg-blue-50 text-blue-700">
                        #{tag}
                      </Badge>
                    ))}
                  </div>

                  {/* 原始输入（可折叠） */}
                  <div className="mt-4 p-3 bg-slate-50 rounded-lg">
                    <p className="text-xs text-slate-500 mb-1">你的原始描述：</p>
                    <p className="text-sm text-slate-600 italic">"{exp.raw_input}"</p>
                  </div>
                </div>

                {/* 操作按钮 */}
                <div className="flex flex-col gap-2 ml-4">
                  <Button variant="outline" size="sm">
                    <Edit2 className="w-4 h-4" />
                  </Button>
                  <Button variant="outline" size="sm" className="text-red-600 hover:text-red-700">
                    <Trash2 className="w-4 h-4" />
                  </Button>
                </div>
              </div>
            </Card>
          ))}
        </div>

        {/* 空状态提示 */}
        {MOCK_EXPERIENCES.length === 0 && (
          <Card className="p-12 text-center">
            <Database className="w-12 h-12 text-slate-300 mx-auto mb-4" />
            <h3 className="text-lg font-semibold text-slate-700 mb-2">仓库还是空的</h3>
            <p className="text-slate-500 mb-4">先去和 AI 聊聊，挖掘你的亮点经历吧</p>
            <Link href="/chat">
              <Button className="bg-blue-600 hover:bg-blue-700">
                <Plus className="w-4 h-4 mr-2" />
                开始挖掘
              </Button>
            </Link>
          </Card>
        )}

        {/* 技能标签汇总 */}
        <Card className="p-6 mt-8">
          <h3 className="font-semibold mb-4">已识别技能标签</h3>
          <div className="flex flex-wrap gap-2">
            {Array.from(new Set(MOCK_EXPERIENCES.flatMap((e) => e.tags))).map((tag) => (
              <Badge key={tag} className="bg-blue-100 text-blue-700 px-3 py-1">
                {tag}
              </Badge>
            ))}
          </div>
        </Card>
      </main>
    </div>
  );
}
