"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { Textarea } from "@/components/ui/textarea";
import { Input } from "@/components/ui/input";
import { 
  Sparkles, 
  Briefcase, 
  Building2, 
  MapPin, 
  ChevronRight, 
  ChevronLeft,
  FileText,
  Target
} from "lucide-react";
import { motion } from "framer-motion";
import Link from "next/link";

// 岗位类型
const JOB_TYPES = [
  { id: "pm", name: "产品经理", keywords: ["产品设计", "需求分析", "用户研究", "数据分析"] },
  { id: "operation", name: "运营", keywords: ["活动策划", "用户增长", "内容运营", "社群运营"] },
  { id: "dev", name: "前端开发", keywords: ["React", "Vue", "TypeScript", "性能优化"] },
  { id: "backend", name: "后端开发", keywords: ["Java", "Python", "微服务", "数据库"] },
  { id: "ui", name: "UI设计", keywords: ["Figma", "视觉设计", "交互设计", "设计系统"] },
  { id: "marketing", name: "市场营销", keywords: ["品牌推广", "渠道运营", "市场调研", "ROI"] },
];

export default function JDInputPage() {
  const router = useRouter();
  const [userProfile, setUserProfile] = useState<any>(null);
  const [jobType, setJobType] = useState<string>("");
  const [jobTitle, setJobTitle] = useState<string>("");
  const [company, setCompany] = useState<string>("");
  const [location, setLocation] = useState<string>("");
  const [jdText, setJdText] = useState<string>("");
  const [isAnalyzing, setIsAnalyzing] = useState(false);

  // 加载用户资料
  useEffect(() => {
    const savedProfile = localStorage.getItem("userProfile");
    if (savedProfile) {
      setUserProfile(JSON.parse(savedProfile));
    }
  }, []);

  // 解析JD关键词
  const extractKeywords = (text: string): string[] => {
    const commonKeywords = [
      "数据分析", "项目管理", "团队协作", "沟通能力", "执行力",
      "用户研究", "产品设计", "需求分析", "原型设计", "Axure",
      "活动策划", "内容运营", "用户增长", "社群运营", "新媒体",
      "React", "Vue", "JavaScript", "TypeScript", "Node.js",
      "Python", "Java", "MySQL", "Redis", "微服务",
      "Figma", "Sketch", "PS", "AI", "视觉设计",
      "英语", "PPT", "Excel", "SQL", "文档撰写"
    ];
    
    return commonKeywords.filter(keyword => 
      text.toLowerCase().includes(keyword.toLowerCase())
    );
  };

  // 生成初始简历
  const handleGenerateResume = async () => {
    if (!jobType || !jdText.trim()) return;
    
    setIsAnalyzing(true);
    
    // 模拟AI分析JD
    await new Promise(resolve => setTimeout(resolve, 2000));
    
    const keywords = extractKeywords(jdText);
    
    // 保存JD信息
    const jdInfo = {
      jobType,
      jobTitle,
      company,
      location,
      jdText,
      keywords,
      timestamp: Date.now(),
    };
    localStorage.setItem("jdInfo", JSON.stringify(jdInfo));
    
    setIsAnalyzing(false);
    
    // 跳转到简历预览页面
    router.push("/resume-preview");
  };

  // 检查是否可以生成
  const canGenerate = () => {
    return jobType !== "" && jdText.trim().length > 50;
  };

  return (
    <div className="min-h-screen bg-slate-50">
      {/* Header */}
      <header className="border-b bg-white/80 backdrop-blur-sm sticky top-0 z-50">
        <div className="max-w-4xl mx-auto px-4 h-16 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2">
            <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center">
              <Sparkles className="w-5 h-5 text-white" />
            </div>
            <span className="font-bold text-xl text-slate-900">fluxCV</span>
          </Link>
          <div className="flex items-center gap-2">
            <Badge variant="secondary">步骤 2/4</Badge>
            <span className="text-sm text-slate-500">JD录入</span>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="py-8 px-4">
        <div className="max-w-3xl mx-auto">
          {/* 欢迎语 */}
          {userProfile && (
            <motion.div 
              initial={{ opacity: 0, y: -20 }}
              animate={{ opacity: 1, y: 0 }}
              className="text-center mb-8"
            >
              <h1 className="text-2xl font-bold text-slate-900 mb-2">
                嗨 {userProfile.basicInfo.name}，让我们瞄准目标职位
              </h1>
              <p className="text-slate-600">
                粘贴你想投递的职位描述，AI会根据JD生成针对性简历
              </p>
            </motion.div>
          )}

          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.1 }}
          >
            <Card className="p-6 md:p-8">
              {/* 岗位类型选择 */}
              <div className="mb-6">
                <label className="block text-sm font-medium text-slate-700 mb-3">
                  <Target className="w-4 h-4 inline mr-1" />
                  选择岗位类型
                </label>
                <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
                  {JOB_TYPES.map((job) => (
                    <button
                      key={job.id}
                      onClick={() => setJobType(job.id)}
                      className={`p-3 border rounded-xl text-left transition-all ${
                        jobType === job.id
                          ? "border-blue-500 bg-blue-50 text-blue-700"
                          : "border-slate-200 hover:border-blue-300 hover:bg-slate-50"
                      }`}
                    >
                      <div className="font-medium">{job.name}</div>
                      <div className="text-xs text-slate-500 mt-1">
                        {job.keywords.slice(0, 3).join("、")}
                      </div>
                    </button>
                  ))}
                </div>
              </div>

              <Separator className="my-6" />

              {/* 职位信息 */}
              <div className="grid md:grid-cols-2 gap-4 mb-6">
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-2">
                    <Briefcase className="w-4 h-4 inline mr-1" />
                    职位名称
                  </label>
                  <Input
                    placeholder="例如：产品经理实习生"
                    value={jobTitle}
                    onChange={(e) => setJobTitle(e.target.value)}
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-2">
                    <Building2 className="w-4 h-4 inline mr-1" />
                    公司名称（选填）
                  </label>
                  <Input
                    placeholder="例如：字节跳动"
                    value={company}
                    onChange={(e) => setCompany(e.target.value)}
                  />
                </div>
              </div>

              <div className="mb-6">
                <label className="block text-sm font-medium text-slate-700 mb-2">
                  <MapPin className="w-4 h-4 inline mr-1" />
                  工作地点（选填）
                </label>
                <Input
                  placeholder="例如：北京、上海、远程"
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                  className="md:w-1/2"
                />
              </div>

              <Separator className="my-6" />

              {/* JD文本输入 */}
              <div className="mb-6">
                <label className="block text-sm font-medium text-slate-700 mb-2">
                  <FileText className="w-4 h-4 inline mr-1" />
                  职位描述（JD）
                </label>
                <Textarea
                  placeholder={`请粘贴完整的职位描述，包括：
• 岗位职责
• 任职要求
• 加分项
• 技能要求

AI会分析其中的关键词，生成针对性简历...`}
                  value={jdText}
                  onChange={(e) => setJdText(e.target.value)}
                  rows={10}
                  className="resize-none"
                />
                <p className="text-xs text-slate-500 mt-2">
                  已输入 {jdText.length} 字符，建议至少 100 字以上以获得更好的效果
                </p>
              </div>

              {/* 提示信息 */}
              {jdText.length > 0 && jdText.length < 50 && (
                <div className="bg-amber-50 border border-amber-200 rounded-lg p-3 mb-6">
                  <p className="text-sm text-amber-700">
                    JD内容较少，建议补充更多职位要求细节，以便生成更精准的简历
                  </p>
                </div>
              )}

              {/* Navigation Buttons */}
              <div className="flex justify-between mt-8 pt-6 border-t">
                <Button
                  variant="outline"
                  onClick={() => router.push("/onboarding")}
                >
                  <ChevronLeft className="w-4 h-4 mr-2" />
                  返回修改信息
                </Button>
                
                <Button
                  onClick={handleGenerateResume}
                  disabled={!canGenerate() || isAnalyzing}
                  className="bg-blue-600 hover:bg-blue-700"
                  size="lg"
                >
                  {isAnalyzing ? (
                    <>
                      <motion.div
                        animate={{ rotate: 360 }}
                        transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
                        className="w-4 h-4 border-2 border-white border-t-transparent rounded-full mr-2"
                      />
                      AI分析中...
                    </>
                  ) : (
                    <>
                      生成初始简历
                      <Sparkles className="w-4 h-4 ml-2" />
                    </>
                  )}
                </Button>
              </div>
            </Card>
          </motion.div>

          {/* 说明文字 */}
          <div className="mt-6 text-center text-sm text-slate-500">
            <p>💡 提示：生成初始简历后，你可以通过AI对话进一步优化细节</p>
          </div>
        </div>
      </main>
    </div>
  );
}
