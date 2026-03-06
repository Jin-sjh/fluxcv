"use client";

<<<<<<< HEAD
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { 
  Sparkles, FileText, MessageCircle, Target, Settings, 
  TrendingUp, Users, Clock, Zap, CheckCircle2, 
  ArrowRight, Brain, Database, Wand2, Shield
} from "lucide-react";
import Link from "next/link";
import { ModelConfigModal, ModelConfig } from "@/components/model-config-modal";
import { useModelConfig } from "@/hooks/useModelConfig";

export default function Home() {
  const [configModalOpen, setConfigModalOpen] = useState(false);
  const { config, saveConfig, updateConfig } = useModelConfig();

  const handleConfigSave = async (newConfig: ModelConfig) => {
    await saveConfig(newConfig);
  };

  const marketStats = [
    { label: "2024届毕业生", value: "1158万+", icon: Users },
    { label: "AI简历市场规模", value: "35亿+", icon: TrendingUp },
    { label: "HR简历停留时间", value: "<10秒", icon: Clock },
  ];

  const painPoints = [
    {
      title: "简历没亮点",
      description: "有经历但不会表达，不知道如何包装成专业简历",
      stat: "90%应届生困扰",
    },
    {
      title: "海投无回应",
      description: "通用简历投递不同岗位，匹配度低，石沉大海",
      stat: "平均投递50+份",
    },
    {
      title: "不会写经历",
      description: "不知道用STAR法则，缺乏量化数据和成果展示",
      stat: "简历通过率<5%",
    },
  ];

  const advantages = [
    {
      icon: MessageCircle,
      title: "AI深度访谈",
      description: "像朋友聊天一样挖掘经历亮点，而非枯燥填表",
      highlight: "独家",
    },
    {
      icon: Brain,
      title: "STAR智能提取",
      description: "自动将口语描述转化为专业STAR结构化格式",
      highlight: "核心",
    },
    {
      icon: Target,
      title: "双匹配算法",
      description: "经历匹配+技能匹配，精准识别能力差距",
      highlight: "创新",
    },
    {
      icon: Zap,
      title: "启发式Gap填补",
      description: "发现缺失能力后主动引导补充，不让短板暴露",
      highlight: "智能",
    },
    {
      icon: Wand2,
      title: "千面简历生成",
      description: "同一段经历，根据不同JD动态调整侧重点",
      highlight: "独家",
    },
    {
      icon: Shield,
      title: "ATS友好优化",
      description: "专门针对招聘管理系统优化，提高过筛率",
      highlight: "专业",
    },
  ];

  const comparisonData = [
    { feature: "AI深度访谈挖掘经历", us: true, others: false },
    { feature: "STAR结构化自动提取", us: true, others: false },
    { feature: "JD精准匹配分析", us: true, others: "部分" },
    { feature: "能力Gap识别与填补", us: true, others: false },
    { feature: "千面简历动态生成", us: true, others: false },
    { feature: "启发式追问引导", us: true, others: false },
    { feature: "ATS系统友好优化", us: true, others: "部分" },
    { feature: "简历模板导出", us: true, others: true },
  ];



  return (
    <main className="min-h-screen bg-gradient-to-br from-slate-50 to-blue-50">
=======
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Sparkles, FileText, MessageCircle, Target } from "lucide-react";
import Link from "next/link";

export default function Home() {
  return (
    <main className="min-h-screen bg-gradient-to-br from-slate-50 to-blue-50">
      {/* Header */}
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
      <header className="border-b bg-white/80 backdrop-blur-sm sticky top-0 z-50">
        <div className="max-w-6xl mx-auto px-4 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center">
              <Sparkles className="w-5 h-5 text-white" />
            </div>
            <span className="font-bold text-xl text-slate-900">fluxCV</span>
<<<<<<< HEAD
            <Badge variant="secondary" className="ml-2 text-xs">千面CV</Badge>
          </div>
          <nav className="flex items-center gap-4">
            <Button
              variant="ghost"
              size="icon"
              onClick={() => setConfigModalOpen(true)}
              title="模型配置"
            >
              <Settings className="w-5 h-5" />
            </Button>
=======
          </div>
          <nav className="flex items-center gap-4">
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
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
<<<<<<< HEAD
            <br />每一份机会
=======
            每一份机会
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
          </h1>
          <p className="text-xl text-slate-600 mb-10 max-w-2xl mx-auto">
            通过 AI 深度挖掘你的经历，建立全能元数据仓库，
            基于目标 JD 生成高度匹配的个性化简历
          </p>
          <div className="flex gap-4 justify-center">
<<<<<<< HEAD
            <Button size="lg" className="bg-blue-600 hover:bg-blue-700" asChild>
              <Link href="/onboarding">
                <MessageCircle className="w-5 h-5 mr-2" />
                开始 AI 访谈
              </Link>
            </Button>
            <Button size="lg" variant="outline" asChild>
              <Link href="/resume">
                <FileText className="w-5 h-5 mr-2" />
                生成简历
              </Link>
            </Button>
=======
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
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
          </div>
        </div>
      </section>

<<<<<<< HEAD
      {/* Market Stats */}
      <section className="py-12 px-4 bg-white border-y">
        <div className="max-w-5xl mx-auto">
          <div className="grid md:grid-cols-3 gap-8">
            {marketStats.map((stat, index) => (
              <div key={index} className="text-center">
                <div className="inline-flex items-center justify-center w-12 h-12 bg-blue-100 rounded-xl mb-3">
                  <stat.icon className="w-6 h-6 text-blue-600" />
                </div>
                <div className="text-3xl font-bold text-slate-900 mb-1">{stat.value}</div>
                <div className="text-slate-500">{stat.label}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Pain Points */}
      <section className="py-20 px-4">
        <div className="max-w-5xl mx-auto">
          <div className="text-center mb-12">
            <Badge variant="outline" className="mb-4 text-red-600 border-red-200">
              应届生求职痛点
            </Badge>
            <h2 className="text-3xl font-bold text-slate-900 mb-4">
              你是否也在经历这些困扰？
            </h2>
            <p className="text-slate-600 max-w-2xl mx-auto">
              在竞争激烈的求职市场，传统的简历制作方式已经无法满足需求
            </p>
          </div>
          <div className="grid md:grid-cols-3 gap-6">
            {painPoints.map((point, index) => (
              <Card key={index} className="p-6 border-red-100 bg-red-50/50 hover:shadow-md transition-shadow">
                <div className="flex items-center justify-between mb-4">
                  <h3 className="text-lg font-semibold text-slate-900">{point.title}</h3>
                  <Badge variant="destructive" className="text-xs">{point.stat}</Badge>
                </div>
                <p className="text-slate-600 text-sm">{point.description}</p>
              </Card>
            ))}
          </div>
        </div>
      </section>

      {/* Core Features */}
      <section className="py-20 px-4 bg-white">
        <div className="max-w-6xl mx-auto">
          <div className="text-center mb-12">
            <Badge className="mb-4 bg-blue-100 text-blue-700">三大核心能力</Badge>
            <h2 className="text-3xl font-bold text-slate-900 mb-4">
              AI 驱动的全流程简历解决方案
            </h2>
          </div>
          <div className="grid md:grid-cols-3 gap-8">
            <Card className="p-6 hover:shadow-lg transition-shadow border-blue-100">
=======
      {/* Features */}
      <section className="py-20 px-4 bg-white">
        <div className="max-w-6xl mx-auto">
          <h2 className="text-3xl font-bold text-center text-slate-900 mb-12">
            三大核心能力
          </h2>
          <div className="grid md:grid-cols-3 gap-8">
            <Card className="p-6 hover:shadow-lg transition-shadow">
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
              <div className="w-12 h-12 bg-blue-100 rounded-xl flex items-center justify-center mb-4">
                <MessageCircle className="w-6 h-6 text-blue-600" />
              </div>
              <h3 className="text-xl font-semibold mb-2">AI 深度访谈</h3>
<<<<<<< HEAD
              <p className="text-slate-600 mb-4">
                像朋友一样聊天，挖掘你意想不到的亮点经历，自动转化为 STAR 结构
              </p>
              <ul className="text-sm text-slate-500 space-y-2">
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-blue-500" />
                  自然对话式交互
                </li>
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-blue-500" />
                  智能追问引导
                </li>
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-blue-500" />
                  自动结构化提取
                </li>
              </ul>
            </Card>
            <Card className="p-6 hover:shadow-lg transition-shadow border-orange-100">
=======
              <p className="text-slate-600">
                像朋友一样聊天，挖掘你意想不到的亮点经历，自动转化为 STAR 结构
              </p>
            </Card>
            <Card className="p-6 hover:shadow-lg transition-shadow">
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
              <div className="w-12 h-12 bg-orange-100 rounded-xl flex items-center justify-center mb-4">
                <Target className="w-6 h-6 text-orange-600" />
              </div>
              <h3 className="text-xl font-semibold mb-2">JD 精准匹配</h3>
<<<<<<< HEAD
              <p className="text-slate-600 mb-4">
                智能解析职位描述，发现能力 Gap，启发式追问帮你补齐短板
              </p>
              <ul className="text-sm text-slate-500 space-y-2">
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-orange-500" />
                  关键词智能提取
                </li>
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-orange-500" />
                  双匹配算法分析
                </li>
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-orange-500" />
                  Gap识别与填补
                </li>
              </ul>
            </Card>
            <Card className="p-6 hover:shadow-lg transition-shadow border-green-100">
=======
              <p className="text-slate-600">
                智能解析职位描述，发现能力 Gap，启发式追问帮你补齐短板
              </p>
            </Card>
            <Card className="p-6 hover:shadow-lg transition-shadow">
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
              <div className="w-12 h-12 bg-green-100 rounded-xl flex items-center justify-center mb-4">
                <FileText className="w-6 h-6 text-green-600" />
              </div>
              <h3 className="text-xl font-semibold mb-2">千面简历生成</h3>
<<<<<<< HEAD
              <p className="text-slate-600 mb-4">
                同一段经历，根据不同 JD 自动调整侧重点，生成 ATS 友好简历
              </p>
              <ul className="text-sm text-slate-500 space-y-2">
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-green-500" />
                  动态内容调整
                </li>
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-green-500" />
                  量化数据增强
                </li>
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-green-500" />
                  ATS系统优化
                </li>
              </ul>
=======
              <p className="text-slate-600">
                同一段经历，根据不同 JD 自动调整侧重点，生成 ATS 友好简历
              </p>
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
            </Card>
          </div>
        </div>
      </section>

<<<<<<< HEAD
      {/* Advantages Grid */}
      <section className="py-20 px-4 bg-gradient-to-b from-blue-50 to-white">
        <div className="max-w-6xl mx-auto">
          <div className="text-center mb-12">
            <Badge className="mb-4 bg-purple-100 text-purple-700">核心优势</Badge>
            <h2 className="text-3xl font-bold text-slate-900 mb-4">
              六大差异化优势，重新定义简历制作
            </h2>
            <p className="text-slate-600 max-w-2xl mx-auto">
              相比市面上其他简历工具，fluxCV 提供更智能、更精准的解决方案
            </p>
          </div>
          <div className="grid md:grid-cols-3 gap-6">
            {advantages.map((adv, index) => (
              <Card key={index} className="p-5 hover:shadow-md transition-all hover:-translate-y-1">
                <div className="flex items-start gap-4">
                  <div className="w-10 h-10 bg-blue-100 rounded-lg flex items-center justify-center flex-shrink-0">
                    <adv.icon className="w-5 h-5 text-blue-600" />
                  </div>
                  <div className="flex-1">
                    <div className="flex items-center gap-2 mb-1">
                      <h3 className="font-semibold text-slate-900">{adv.title}</h3>
                      <Badge variant="secondary" className="text-xs">{adv.highlight}</Badge>
                    </div>
                    <p className="text-sm text-slate-600">{adv.description}</p>
                  </div>
                </div>
              </Card>
            ))}
          </div>
        </div>
      </section>

      {/* Comparison Table */}
      <section className="py-20 px-4 bg-white">
        <div className="max-w-4xl mx-auto">
          <div className="text-center mb-12">
            <Badge className="mb-4 bg-green-100 text-green-700">功能对比</Badge>
            <h2 className="text-3xl font-bold text-slate-900 mb-4">
              为什么选择 fluxCV？
            </h2>
          </div>
          <Card className="overflow-hidden">
            <div className="grid grid-cols-3 bg-slate-50 border-b">
              <div className="p-4 font-semibold text-slate-700">功能特性</div>
              <div className="p-4 font-semibold text-center text-blue-600 bg-blue-50">fluxCV</div>
              <div className="p-4 font-semibold text-center text-slate-500">其他工具</div>
            </div>
            {comparisonData.map((row, index) => (
              <div key={index} className="grid grid-cols-3 border-b last:border-b-0">
                <div className="p-4 text-slate-700 text-sm">{row.feature}</div>
                <div className="p-4 text-center bg-blue-50/50">
                  {row.us === true ? (
                    <CheckCircle2 className="w-5 h-5 text-green-500 mx-auto" />
                  ) : (
                    <span className="text-slate-500">{row.us}</span>
                  )}
                </div>
                <div className="p-4 text-center">
                  {row.others === true ? (
                    <CheckCircle2 className="w-5 h-5 text-green-500 mx-auto" />
                  ) : row.others === false ? (
                    <span className="text-slate-300">—</span>
                  ) : (
                    <span className="text-yellow-500 text-sm">{row.others}</span>
                  )}
                </div>
              </div>
            ))}
          </Card>
        </div>
      </section>

      {/* How it works */}
      <section className="py-20 px-4">
        <div className="max-w-4xl mx-auto">
          <div className="text-center mb-12">
            <Badge className="mb-4 bg-orange-100 text-orange-700">使用流程</Badge>
            <h2 className="text-3xl font-bold text-slate-900 mb-4">
              三步完成专业简历
            </h2>
          </div>
          
          <div className="grid md:grid-cols-2 gap-8 mb-8">
            <Card className="p-6 bg-blue-50 border-blue-200">
              <div className="flex items-center gap-3 mb-4">
                <div className="w-10 h-10 bg-blue-600 rounded-full flex items-center justify-center">
                  <span className="text-white font-bold">一</span>
                </div>
                <h3 className="text-xl font-semibold text-slate-900">信息录入</h3>
              </div>
              <ul className="space-y-2 text-slate-600">
                <li className="flex items-start gap-2">
                  <span className="text-blue-600 mt-1">•</span>
                  录入基本信息、教育背景
                </li>
                <li className="flex items-start gap-2">
                  <span className="text-blue-600 mt-1">•</span>
                  AI访谈挖掘项目/实习经历
                </li>
                <li className="flex items-start gap-2">
                  <span className="text-blue-600 mt-1">•</span>
                  自动转化为STAR结构
                </li>
              </ul>
            </Card>
            
            <Card className="p-6 bg-green-50 border-green-200">
              <div className="flex items-center gap-3 mb-4">
                <div className="w-10 h-10 bg-green-600 rounded-full flex items-center justify-center">
                  <span className="text-white font-bold">二</span>
                </div>
                <h3 className="text-xl font-semibold text-slate-900">JD匹配生成</h3>
              </div>
              <ul className="space-y-2 text-slate-600">
                <li className="flex items-start gap-2">
                  <span className="text-green-600 mt-1">1.</span>
                  粘贴目标职位JD
                </li>
                <li className="flex items-start gap-2">
                  <span className="text-green-600 mt-1">2.</span>
                  AI分析匹配度，识别Gap
                </li>
                <li className="flex items-start gap-2">
                  <span className="text-green-600 mt-1">3.</span>
                  生成高度匹配的简历
                </li>
              </ul>
            </Card>
          </div>

          <Card className="p-6 bg-purple-50 border-purple-200 max-w-md mx-auto">
            <div className="flex items-center gap-3 mb-4">
              <div className="w-10 h-10 bg-purple-600 rounded-full flex items-center justify-center">
                <span className="text-white font-bold">三</span>
              </div>
              <h3 className="text-xl font-semibold text-slate-900">优化导出</h3>
            </div>
            <ul className="space-y-2 text-slate-600">
              <li className="flex items-start gap-2">
                <span className="text-purple-600 mt-1">•</span>
                AI对话优化细节
              </li>
              <li className="flex items-start gap-2">
                <span className="text-purple-600 mt-1">•</span>
                一键导出PDF/Word
              </li>
            </ul>
          </Card>
        </div>
      </section>

      {/* CTA Section */}
      <section className="py-20 px-4 bg-gradient-to-r from-blue-600 to-blue-700">
        <div className="max-w-4xl mx-auto text-center">
          <h2 className="text-3xl font-bold text-white mb-4">
            准备好打造你的专属简历了吗？
          </h2>
          <p className="text-blue-100 mb-8 max-w-2xl mx-auto">
            加入 fluxCV，让 AI 帮你挖掘经历亮点，生成高度匹配的个性化简历
          </p>
          <div className="flex gap-4 justify-center">
            <Button size="lg" className="bg-white text-blue-600 hover:bg-blue-50" asChild>
              <Link href="/onboarding">
                立即开始
                <ArrowRight className="w-5 h-5 ml-2" />
              </Link>
            </Button>
            <Button size="lg" className="bg-blue-500 text-white border-2 border-white hover:bg-blue-400" asChild>
              <Link href="/warehouse">
                <Database className="w-5 h-5 mr-2" />
                查看仓库
              </Link>
            </Button>
=======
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
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
          </div>
        </div>
      </section>

<<<<<<< HEAD
      <footer className="py-8 px-4 border-t bg-white">
        <div className="max-w-6xl mx-auto text-center text-slate-500">
          <p>fluxCV (千面CV) - 让每一份投递都精准命中</p>
          <p className="text-sm mt-2">AI 驱动的智能简历助手 | 帮助应届生精准求职</p>
        </div>
      </footer>

      <ModelConfigModal
        open={configModalOpen}
        onOpenChange={setConfigModalOpen}
        config={config}
        onConfigChange={updateConfig}
        onSave={handleConfigSave}
      />
=======
      {/* Footer */}
      <footer className="py-8 px-4 border-t bg-white">
        <div className="max-w-6xl mx-auto text-center text-slate-500">
          <p>fluxCV (千面CV) - 让每一份投递都精准命中</p>
        </div>
      </footer>
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
    </main>
  );
}
