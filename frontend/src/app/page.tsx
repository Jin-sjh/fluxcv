"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { 
  Sparkles, FileText, MessageCircle, Target, Settings, 
  TrendingUp, Users, Clock, Zap, CheckCircle2, 
  ArrowRight, Database, Wand2, Shield
} from "lucide-react";
import Link from "next/link";
import { ModelConfigModal } from "@/components/model-config-modal";
import { useModelConfig, type ModelConfigSaveInput } from "@/hooks/useModelConfig";

export default function Home() {
  const [configModalOpen, setConfigModalOpen] = useState(false);
  const { config, isLoaded, saveConfig, clearApiKey } = useModelConfig();

  const handleConfigSave = async (newConfig: ModelConfigSaveInput) => {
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
      icon: Database,
      title: "经历点库",
      description: "项目与经历点分层管理，标签归一、版本历史与回滚让素材越用越顺",
      highlight: "核心",
    },
    {
      icon: Target,
      title: "三种场景模板",
      description: "实习、校招、社招各有模块顺序与选点建议，同一份素材适配不同投递",
      highlight: "必备",
    },
    {
      icon: Zap,
      title: "手动与 JD 双选点",
      description: "无模型也能手动勾选；配置模型后按 JD 推荐并标出未覆盖的要求",
      highlight: "灵活",
    },
    {
      icon: MessageCircle,
      title: "缺口追问补点",
      description: "针对未覆盖的 JD 要求追问，回答生成建议点，数字须能在回答中找到",
      highlight: "智能",
    },
    {
      icon: Shield,
      title: "简历快照",
      description: "保存即冻结，投递与淘汰留痕；草稿可同步点库最新内容，不重新选点",
      highlight: "可靠",
    },
    {
      icon: FileText,
      title: "双格式导出",
      description: "从快照导出 Markdown 或纯文本，内容与快照一致，便于投递与留档",
      highlight: "实用",
    },
  ];

  const comparisonData = [
    { feature: "项目与经历点管理", us: true, others: false },
    { feature: "标签归一与待归位处理", us: true, others: false },
    { feature: "无 AI 手动选点与快照导出", us: true, others: "部分" },
    { feature: "实习/校招/社招场景模板", us: true, others: "部分" },
    { feature: "JD 匹配选点与未覆盖要求", us: true, others: "部分" },
    { feature: "缺口追问补点与草稿审阅", us: true, others: false },
    { feature: "简历快照冻结与点库同步", us: true, others: false },
    { feature: "Markdown / 纯文本双格式导出", us: true, others: true },
  ];



  return (
    <main className="min-h-screen bg-gradient-to-br from-slate-50 to-blue-50">
      <header className="border-b bg-white/80 backdrop-blur-sm sticky top-0 z-50">
        <div className="max-w-6xl mx-auto px-4 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center">
              <Sparkles className="w-5 h-5 text-white" />
            </div>
            <span className="font-bold text-xl text-slate-900">fluxCV</span>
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
            <Link href="/resumes">
              <Button variant="ghost">我的简历</Button>
            </Link>
            <Link href="/workspace">
              <Button variant="ghost">进入工作区</Button>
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
            <br />每一份机会
          </h1>
          <p className="text-xl text-slate-600 mb-10 max-w-2xl mx-auto">
            把经历整理成可复用的经历点库，按目标 JD 挑选亮点，
            保存为简历快照并导出 Markdown 或纯文本
          </p>
          <div className="flex gap-4 justify-center">
            <Button size="lg" className="bg-blue-600 hover:bg-blue-700" asChild>
              <Link href="/workspace">
                <Database className="w-5 h-5 mr-2" />
                进入工作区
              </Link>
            </Button>
            <Button size="lg" variant="outline" asChild>
              <Link href="#features">
                <FileText className="w-5 h-5 mr-2" />
                查看核心能力
              </Link>
            </Button>
          </div>
        </div>
      </section>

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
      <section id="features" className="py-20 px-4 bg-white">
        <div className="max-w-6xl mx-auto">
          <div className="text-center mb-12">
            <Badge className="mb-4 bg-blue-100 text-blue-700">三大核心能力</Badge>
            <h2 className="text-3xl font-bold text-slate-900 mb-4">
              从经历整理到简历投递的完整工作流
            </h2>
          </div>
          <div className="grid md:grid-cols-3 gap-8">
            <Card className="p-6 hover:shadow-lg transition-shadow border-blue-100">
              <div className="w-12 h-12 bg-blue-100 rounded-xl flex items-center justify-center mb-4">
                <Database className="w-6 h-6 text-blue-600" />
              </div>
              <h3 className="text-xl font-semibold mb-2">经历点库</h3>
              <p className="text-slate-600 mb-4">
                把每段经历拆成项目与经历点，按标签与状态管理，随时复用到不同简历
              </p>
              <ul className="text-sm text-slate-500 space-y-2">
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-blue-500" />
                  项目与经历点录入
                </li>
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-blue-500" />
                  标签归一与待归位
                </li>
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-blue-500" />
                  版本历史与回滚
                </li>
              </ul>
            </Card>
            <Card className="p-6 hover:shadow-lg transition-shadow border-orange-100">
              <div className="w-12 h-12 bg-orange-100 rounded-xl flex items-center justify-center mb-4">
                <Target className="w-6 h-6 text-orange-600" />
              </div>
              <h3 className="text-xl font-semibold mb-2">选点与快照</h3>
              <p className="text-slate-600 mb-4">
                按实习、校招、社招场景组装简历模块，手动或按 JD 选点后冻结为简历快照
              </p>
              <ul className="text-sm text-slate-500 space-y-2">
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-orange-500" />
                  三种场景模板
                </li>
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-orange-500" />
                  手动选点与 JD 匹配
                </li>
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-orange-500" />
                  快照冻结与点库同步
                </li>
              </ul>
            </Card>
            <Card className="p-6 hover:shadow-lg transition-shadow border-green-100">
              <div className="w-12 h-12 bg-green-100 rounded-xl flex items-center justify-center mb-4">
                <Wand2 className="w-6 h-6 text-green-600" />
              </div>
              <h3 className="text-xl font-semibold mb-2">AI 增强与导出</h3>
              <p className="text-slate-600 mb-4">
                配置服务端模型后启用完整简历导入、JD 匹配、缺口追问与草稿审阅，并导出 Markdown 或纯文本
              </p>
              <ul className="text-sm text-slate-500 space-y-2">
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-green-500" />
                  完整简历导入与草稿审阅
                </li>
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-green-500" />
                  缺口追问补点
                </li>
                <li className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-green-500" />
                  Markdown 与纯文本导出
                </li>
              </ul>
            </Card>
          </div>
        </div>
      </section>

      {/* Advantages Grid */}
      <section className="py-20 px-4 bg-gradient-to-b from-blue-50 to-white">
        <div className="max-w-6xl mx-auto">
          <div className="text-center mb-12">
            <Badge className="mb-4 bg-purple-100 text-purple-700">核心优势</Badge>
            <h2 className="text-3xl font-bold text-slate-900 mb-4">
              六大能力，覆盖从素材到投递
            </h2>
            <p className="text-slate-600 max-w-2xl mx-auto">
              没有模型也能完成基础流程，配置模型后再用 AI 增强选点与补点，每一步都可控可回溯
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
                <h3 className="text-xl font-semibold text-slate-900">整理经历</h3>
              </div>
              <ul className="space-y-2 text-slate-600">
                <li className="flex items-start gap-2">
                  <span className="text-blue-600 mt-1">•</span>
                  录入基本信息、教育背景
                </li>
                <li className="flex items-start gap-2">
                  <span className="text-blue-600 mt-1">•</span>
                  手动录入项目与经历点，或用 AI 完整简历导入
                </li>
                <li className="flex items-start gap-2">
                  <span className="text-blue-600 mt-1">•</span>
                  处理标签归一，确认草稿与建议点
                </li>
              </ul>
            </Card>
            
            <Card className="p-6 bg-green-50 border-green-200">
              <div className="flex items-center gap-3 mb-4">
                <div className="w-10 h-10 bg-green-600 rounded-full flex items-center justify-center">
                  <span className="text-white font-bold">二</span>
                </div>
                <h3 className="text-xl font-semibold text-slate-900">选点与匹配</h3>
              </div>
              <ul className="space-y-2 text-slate-600">
                <li className="flex items-start gap-2">
                  <span className="text-green-600 mt-1">•</span>
                  选择实习、校招或社招场景
                </li>
                <li className="flex items-start gap-2">
                  <span className="text-green-600 mt-1">•</span>
                  手动勾选，或按目标 JD 匹配选点
                </li>
                <li className="flex items-start gap-2">
                  <span className="text-green-600 mt-1">•</span>
                  针对未覆盖要求回答追问，补充建议点
                </li>
              </ul>
            </Card>
          </div>

          <Card className="p-6 bg-purple-50 border-purple-200 max-w-md mx-auto">
            <div className="flex items-center gap-3 mb-4">
              <div className="w-10 h-10 bg-purple-600 rounded-full flex items-center justify-center">
                <span className="text-white font-bold">三</span>
              </div>
              <h3 className="text-xl font-semibold text-slate-900">冻结与导出</h3>
            </div>
            <ul className="space-y-2 text-slate-600">
              <li className="flex items-start gap-2">
                <span className="text-purple-600 mt-1">•</span>
                保存为简历快照，记录投递或淘汰
              </li>
              <li className="flex items-start gap-2">
                <span className="text-purple-600 mt-1">•</span>
                草稿快照可同步点库最新内容
              </li>
              <li className="flex items-start gap-2">
                <span className="text-purple-600 mt-1">•</span>
                导出 Markdown 或纯文本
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
            从整理经历点开始，把每一段经历用到合适的岗位上
          </p>
          <div className="flex gap-4 justify-center">
            <Button size="lg" className="bg-white text-blue-600 hover:bg-blue-50" asChild>
              <Link href="/workspace">
                进入工作区
                <ArrowRight className="w-5 h-5 ml-2" />
              </Link>
            </Button>
            <Button size="lg" className="bg-blue-500 text-white border-2 border-white hover:bg-blue-400" asChild>
              <Link href="#features">
                <Database className="w-5 h-5 mr-2" />
                查看核心能力
              </Link>
            </Button>
          </div>
        </div>
      </section>

      <footer className="py-8 px-4 border-t bg-white">
        <div className="max-w-6xl mx-auto text-center text-slate-500">
          <p>fluxCV (千面CV) - 让每一份投递都精准命中</p>
          <p className="text-sm mt-2">经历点库、简历快照与 AI 增强 | 帮助求职者精准投递</p>
        </div>
      </footer>

      <ModelConfigModal
        open={configModalOpen}
        onOpenChange={setConfigModalOpen}
        config={config}
        isLoaded={isLoaded}
        onSave={handleConfigSave}
        onClearKey={clearApiKey}
      />
    </main>
  );
}
