"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Separator } from "@/components/ui/separator";
import { Sparkles, FileText, Target, Download, Wand2, AlertCircle, CheckCircle } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import Link from "next/link";

// 模拟简历数据
const MOCK_RESUME = {
  name: "张三",
  phone: "138****8888",
  email: "zhangsan@email.com",
  education: {
    school: "某某大学",
    major: "计算机科学与技术",
    degree: "本科",
    time: "2021.09 - 2025.06",
  },
  experiences: [
    {
      company: "某某科技公司",
      role: "产品运营实习生",
      time: "2024.06 - 2024.09",
      bullets: [
        "负责社群运营工作，制定 SOP 流程，管理 5 个微信群共 2000+ 用户",
        "策划并执行 3 场线上活动，累计参与人数 5000+，转化率提升 25%",
        "通过数据分析优化推送策略，用户留存率从 40% 提升至 55%",
      ],
      tags: ["社群运营", "活动策划", "数据分析"],
    },
    {
      company: "校园创业团队",
      role: "项目负责人",
      time: "2023.09 - 2024.03",
      bullets: [
        "带领 5 人团队开发校园二手交易平台，负责需求分析和产品设计",
        "通过用户调研确定核心功能，MVP 上线首月获得 1000+ 注册用户",
        "协调技术、设计、运营多方资源，推动项目按时上线",
      ],
      tags: ["产品设计", "项目管理", "用户调研"],
    },
  ],
  skills: ["数据分析", "SQL", "Axure", "Excel", "用户调研", "项目管理"],
};

// 模拟 JD 解析结果
const MOCK_JD_ANALYSIS = {
  keywords: ["数据分析", "SQL", "用户增长", "活动策划", "社群运营"],
  matched: ["数据分析", "活动策划", "社群运营"],
  gaps: ["SQL", "用户增长"],
  score: 72,
};

export default function ResumePage() {
  const [jdText, setJdText] = useState("");
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [showAnalysis, setShowAnalysis] = useState(false);
  const [showGapDialog, setShowGapDialog] = useState(false);
  const [currentGap, setCurrentGap] = useState<string | null>(null);
  const [generatedResume, setGeneratedResume] = useState<typeof MOCK_RESUME | null>(null);

  // 分析 JD
  const handleAnalyze = () => {
    if (!jdText.trim()) return;
    
    setIsAnalyzing(true);
    
    // 模拟分析过程
    setTimeout(() => {
      setIsAnalyzing(false);
      setShowAnalysis(true);
      
      // 如果有 Gap，显示启发式弹窗
      if (MOCK_JD_ANALYSIS.gaps.length > 0) {
        setCurrentGap(MOCK_JD_ANALYSIS.gaps[0]);
        setTimeout(() => setShowGapDialog(true), 500);
      }
    }, 2000);
  };

  // 生成简历
  const handleGenerate = () => {
    setGeneratedResume(MOCK_RESUME);
  };

  // 处理 Gap 补充
  const handleFillGap = () => {
    setShowGapDialog(false);
    // 模拟补充后重新生成
    handleGenerate();
  };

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
            <Link href="/warehouse">
              <Button variant="ghost">我的仓库</Button>
            </Link>
          </nav>
        </div>
      </header>

      <main className="max-w-6xl mx-auto p-6">
        {!generatedResume ? (
          <div className="grid lg:grid-cols-2 gap-8">
            {/* 左侧：JD 输入 */}
            <div>
              <h1 className="text-2xl font-bold mb-2">简历生成器</h1>
              <p className="text-slate-500 mb-6">粘贴目标职位的 JD，AI 会为你生成最匹配的简历</p>
              
              <Card className="p-6">
                <label className="block text-sm font-medium mb-2">
                  <Target className="w-4 h-4 inline mr-1" />
                  职位描述 (JD)
                </label>
                <Textarea
                  value={jdText}
                  onChange={(e) => setJdText(e.target.value)}
                  placeholder="把目标职位的 JD 贴在这里..."
                  className="min-h-[300px] mb-4"
                />
                <Button 
                  onClick={handleAnalyze}
                  disabled={!jdText.trim() || isAnalyzing}
                  className="w-full bg-blue-600 hover:bg-blue-700"
                >
                  {isAnalyzing ? (
                    <>
                      <motion.div
                        animate={{ rotate: 360 }}
                        transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
                        className="w-4 h-4 border-2 border-white border-t-transparent rounded-full mr-2"
                      />
                      正在分析 JD...
                    </>
                  ) : (
                    <>
                      <Wand2 className="w-4 h-4 mr-2" />
                      开始匹配
                    </>
                  )}
                </Button>
              </Card>

              {/* 分析结果 */}
              <AnimatePresence>
                {showAnalysis && (
                  <motion.div
                    initial={{ opacity: 0, y: 20 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -20 }}
                    className="mt-6"
                  >
                    <Card className="p-6">
                      <div className="flex items-center justify-between mb-4">
                        <h3 className="font-semibold">匹配度分析</h3>
                        <div className="flex items-center gap-2">
                          <span className="text-2xl font-bold text-blue-600">{MOCK_JD_ANALYSIS.score}</span>
                          <span className="text-slate-500">/ 100</span>
                        </div>
                      </div>
                      
                      <div className="space-y-4">
                        <div>
                          <p className="text-sm text-slate-500 mb-2">已匹配技能</p>
                          <div className="flex flex-wrap gap-2">
                            {MOCK_JD_ANALYSIS.matched.map((skill) => (
                              <Badge key={skill} className="bg-green-100 text-green-700">
                                <CheckCircle className="w-3 h-3 mr-1" />
                                {skill}
                              </Badge>
                            ))}
                          </div>
                        </div>
                        
                        {MOCK_JD_ANALYSIS.gaps.length > 0 && (
                          <div>
                            <p className="text-sm text-slate-500 mb-2">待补充能力</p>
                            <div className="flex flex-wrap gap-2">
                              {MOCK_JD_ANALYSIS.gaps.map((gap) => (
                                <Badge key={gap} variant="secondary" className="bg-orange-100 text-orange-700">
                                  <AlertCircle className="w-3 h-3 mr-1" />
                                  {gap}
                                </Badge>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>

                      <Button 
                        onClick={handleGenerate}
                        className="w-full mt-6 bg-blue-600 hover:bg-blue-700"
                      >
                        <FileText className="w-4 h-4 mr-2" />
                        生成简历
                      </Button>
                    </Card>
                  </motion.div>
                )}
              </AnimatePresence>
            </div>

            {/* 右侧：提示说明 */}
            <div className="hidden lg:block">
              <Card className="p-6 bg-gradient-to-br from-blue-50 to-slate-50 border-blue-100">
                <h3 className="font-semibold mb-4 flex items-center gap-2">
                  <Sparkles className="w-5 h-5 text-blue-600" />
                  如何获得最佳效果
                </h3>
                <ul className="space-y-3 text-sm text-slate-600">
                  <li className="flex items-start gap-2">
                    <span className="w-5 h-5 bg-blue-100 rounded-full flex items-center justify-center flex-shrink-0 text-blue-600 text-xs font-bold">1</span>
                    尽量粘贴完整的 JD，包括岗位职责和要求
                  </li>
                  <li className="flex items-start gap-2">
                    <span className="w-5 h-5 bg-blue-100 rounded-full flex items-center justify-center flex-shrink-0 text-blue-600 text-xs font-bold">2</span>
                    AI 会自动提取关键词并匹配你的经历库
                  </li>
                  <li className="flex items-start gap-2">
                    <span className="w-5 h-5 bg-blue-100 rounded-full flex items-center justify-center flex-shrink-0 text-blue-600 text-xs font-bold">3</span>
                    如果发现能力 Gap，AI 会启发你补充相关经历
                  </li>
                  <li className="flex items-start gap-2">
                    <span className="w-5 h-5 bg-blue-100 rounded-full flex items-center justify-center flex-shrink-0 text-blue-600 text-xs font-bold">4</span>
                    同一段经历会根据 JD 侧重点自动调整描述
                  </li>
                </ul>
              </Card>
            </div>
          </div>
        ) : (
          /* 简历预览 */
          <div className="grid lg:grid-cols-3 gap-8">
            <div className="lg:col-span-2">
              <Card className="p-8 bg-white shadow-lg">
                {/* 简历头部 */}
                <div className="text-center mb-6">
                  <h1 className="text-3xl font-bold text-slate-900 mb-2">{generatedResume.name}</h1>
                  <p className="text-slate-600">{generatedResume.phone} | {generatedResume.email}</p>
                </div>

                <Separator className="my-4" />

                {/* 教育背景 */}
                <div className="mb-6">
                  <h2 className="text-lg font-bold text-slate-900 mb-3 border-b pb-1">教育背景</h2>
                  <div className="flex justify-between items-start">
                    <div>
                      <p className="font-semibold">{generatedResume.education.school}</p>
                      <p className="text-slate-600">{generatedResume.education.major} · {generatedResume.education.degree}</p>
                    </div>
                    <span className="text-slate-500 text-sm">{generatedResume.education.time}</span>
                  </div>
                </div>

                {/* 实习经历 */}
                <div className="mb-6">
                  <h2 className="text-lg font-bold text-slate-900 mb-3 border-b pb-1">实习经历</h2>
                  {generatedResume.experiences.map((exp, index) => (
                    <div key={index} className="mb-4">
                      <div className="flex justify-between items-start mb-2">
                        <div>
                          <p className="font-semibold">{exp.company}</p>
                          <p className="text-slate-600">{exp.role}</p>
                        </div>
                        <span className="text-slate-500 text-sm">{exp.time}</span>
                      </div>
                      <ul className="space-y-1 text-sm text-slate-700">
                        {exp.bullets.map((bullet, i) => (
                          <li key={i} className="flex items-start gap-2">
                            <span className="text-blue-600 mt-1">•</span>
                            {bullet}
                          </li>
                        ))}
                      </ul>
                      <div className="flex flex-wrap gap-1 mt-2">
                        {exp.tags.map((tag) => (
                          <Badge key={tag} variant="secondary" className="text-xs">
                            {tag}
                          </Badge>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>

                {/* 技能 */}
                <div>
                  <h2 className="text-lg font-bold text-slate-900 mb-3 border-b pb-1">技能</h2>
                  <div className="flex flex-wrap gap-2">
                    {generatedResume.skills.map((skill) => (
                      <Badge key={skill} className="bg-blue-100 text-blue-700">
                        {skill}
                      </Badge>
                    ))}
                  </div>
                </div>
              </Card>
            </div>

            {/* 操作栏 */}
            <div>
              <Card className="p-6 sticky top-24">
                <h3 className="font-semibold mb-4">简历操作</h3>
                <div className="space-y-3">
                  <Button className="w-full bg-blue-600 hover:bg-blue-700">
                    <Download className="w-4 h-4 mr-2" />
                    导出 PDF
                  </Button>
                  <Button variant="outline" className="w-full" onClick={() => setGeneratedResume(null)}>
                    重新生成
                  </Button>
                </div>

                <Separator className="my-4" />

                <div>
                  <p className="text-sm text-slate-500 mb-2">匹配度评分</p>
                  <div className="flex items-center gap-2">
                    <div className="flex-1 h-2 bg-slate-100 rounded-full overflow-hidden">
                      <div 
                        className="h-full bg-green-500 rounded-full"
                        style={{ width: "85%" }}
                      />
                    </div>
                    <span className="font-bold text-green-600">85</span>
                  </div>
                </div>

                <div className="mt-4">
                  <p className="text-sm text-slate-500 mb-2">加分项</p>
                  <ul className="text-sm space-y-1">
                    <li className="flex items-center gap-1 text-green-600">
                      <CheckCircle className="w-3 h-3" />
                      命中核心技能：数据分析
                    </li>
                    <li className="flex items-center gap-1 text-green-600">
                      <CheckCircle className="w-3 h-3" />
                      命中核心技能：活动策划
                    </li>
                    <li className="flex items-center gap-1 text-green-600">
                      <CheckCircle className="w-3 h-3" />
                      经历包含量化数据
                    </li>
                  </ul>
                </div>
              </Card>
            </div>
          </div>
        )}
      </main>

      {/* Gap 填补弹窗 */}
      <Dialog open={showGapDialog} onOpenChange={setShowGapDialog}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2 text-lg">
              <AlertCircle className="w-5 h-5 text-orange-500" />
              等一等！✋
            </DialogTitle>
          </DialogHeader>
          <div className="space-y-4">
            <p className="text-slate-600">
              这个岗位特别看重 <span className="font-semibold text-orange-600">{currentGap}</span>，
              但我翻遍了你的仓库没找到相关经历。
            </p>
            <div className="bg-orange-50 p-4 rounded-lg">
              <p className="text-sm font-medium text-orange-900 mb-2">快想想：</p>
              <ul className="text-sm text-orange-800 space-y-1">
                <li>• 你做项目时用过 Excel 处理过数据吗？</li>
                <li>• 有没有统计过活动参与人数、转化率？</li>
                <li>• 用数据说服过别人吗？</li>
              </ul>
            </div>
            <Textarea
              placeholder="我做过...（简述你的相关经历）"
              className="min-h-[100px]"
            />
            <div className="flex gap-2">
              <Button onClick={handleFillGap} className="flex-1 bg-blue-600 hover:bg-blue-700">
                补充经历
              </Button>
              <Button variant="outline" onClick={() => setShowGapDialog(false)}>
                暂时跳过
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
