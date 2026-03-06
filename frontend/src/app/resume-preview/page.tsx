"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import { 
  Sparkles, 
  MessageCircle, 
  Download, 
  Edit3, 
  ChevronLeft,
  CheckCircle,
  AlertCircle,
  Target,
  FileText,
  Wand2
} from "lucide-react";
import { motion } from "framer-motion";
import Link from "next/link";

// 简历数据类型
interface ResumeData {
  basicInfo: {
    name: string;
    phone: string;
    email: string;
  };
  education: Array<{
    school: string;
    major: string;
    degree: string;
    time: string;
  }>;
  experiences: Array<{
    type: string;
    company: string;
    role: string;
    time: string;
    description: string;
    bullets: string[];
  }>;
  honors: string[];
  skills: string[];
}

// JD信息类型
interface JDInfo {
  jobType: string;
  jobTitle: string;
  company: string;
  location: string;
  jdText: string;
  keywords: string[];
}

export default function ResumePreviewPage() {
  const router = useRouter();
  const [userProfile, setUserProfile] = useState<any>(null);
  const [jdInfo, setJdInfo] = useState<JDInfo | null>(null);
  const [resumeData, setResumeData] = useState<ResumeData | null>(null);
  const [matchScore, setMatchScore] = useState(0);
  const [suggestions, setSuggestions] = useState<string[]>([]);

  // 加载数据并生成简历
  useEffect(() => {
    const savedProfile = localStorage.getItem("userProfile");
    const savedJD = localStorage.getItem("jdInfo");
    
    if (!savedProfile || !savedJD) {
      router.push("/onboarding");
      return;
    }

    const profile = JSON.parse(savedProfile);
    const jd = JSON.parse(savedJD);
    
    setUserProfile(profile);
    setJdInfo(jd);

    // 生成简历数据
    const generatedResume = generateResume(profile, jd);
    setResumeData(generatedResume);

    // 计算匹配度
    const score = calculateMatchScore(profile, jd);
    setMatchScore(score);

    // 生成优化建议
    const sugg = generateSuggestions(profile, jd);
    setSuggestions(sugg);
  }, [router]);

  // 生成简历
  const generateResume = (profile: any, jd: JDInfo): ResumeData => {
    // 将经历转换为bullet points
    const experiencesWithBullets = profile.experiences.map((exp: any) => {
      const bullets = exp.description 
        ? exp.description.split(/[。；;]/).filter((s: string) => s.trim().length > 5).slice(0, 3)
        : generateDefaultBullets(exp, jd.keywords);
      
      return {
        ...exp,
        bullets: bullets.length > 0 ? bullets : generateDefaultBullets(exp, jd.keywords),
      };
    });

    // 提取技能关键词
    const skills = extractSkills(profile, jd);

    return {
      basicInfo: profile.basicInfo,
      education: profile.education,
      experiences: experiencesWithBullets,
      honors: profile.honors.filter((h: string) => h.trim() !== ""),
      skills,
    };
  };

  // 生成默认bullet points
  const generateDefaultBullets = (exp: any, keywords: string[]) => {
    const bullets = [
      `负责${exp.role}相关工作，参与项目规划与执行`,
      `协助团队完成日常运营任务，提升工作效率`,
      `与跨部门协作，推动项目顺利落地`,
    ];
    
    // 根据JD关键词调整
    if (keywords.some(k => ["数据分析", "SQL"].includes(k))) {
      bullets.push("运用数据分析方法，为业务决策提供支持");
    }
    if (keywords.some(k => ["用户研究", "用户调研"].includes(k))) {
      bullets.push("参与用户调研，收集反馈并优化产品体验");
    }
    
    return bullets.slice(0, 3);
  };

  // 提取技能
  const extractSkills = (profile: any, jd: JDInfo): string[] => {
    const baseSkills = ["Office办公软件", "团队协作", "沟通能力"];
    const jdSkills = jd.keywords.filter(k => 
      ["数据分析", "SQL", "Python", "Excel", "PPT", "Axure", "Figma", "PS", 
       "React", "Vue", "JavaScript", "Java", "项目管理", "用户研究"].includes(k)
    );
    
    return [...new Set([...jdSkills, ...baseSkills])].slice(0, 8);
  };

  // 计算匹配度
  const calculateMatchScore = (profile: any, jd: JDInfo): number => {
    let score = 60; // 基础分
    
    // 根据经历数量加分
    score += Math.min(profile.experiences.length * 5, 15);
    
    // 根据JD关键词匹配加分
    const profileText = JSON.stringify(profile).toLowerCase();
    const matchedKeywords = jd.keywords.filter(k => 
      profileText.includes(k.toLowerCase())
    );
    score += Math.min(matchedKeywords.length * 3, 15);
    
    // 教育背景加分
    if (profile.education.some((e: any) => e.degree.includes("硕士") || e.degree.includes("博士"))) {
      score += 5;
    }
    
    return Math.min(score, 95);
  };

  // 生成优化建议
  const generateSuggestions = (profile: any, jd: JDInfo): string[] => {
    const sugg = [];
    
    // 检查经历描述
    const hasWeakDescriptions = profile.experiences.some((exp: any) => 
      !exp.description || exp.description.length < 20
    );
    if (hasWeakDescriptions) {
      sugg.push("部分经历描述较简单，建议补充具体成果和数据");
    }
    
    // 检查JD匹配
    const profileText = JSON.stringify(profile).toLowerCase();
    const unmatchedKeywords = jd.keywords.filter(k => 
      !profileText.includes(k.toLowerCase())
    );
    if (unmatchedKeywords.length > 0) {
      sugg.push(`缺少JD中的关键技能：${unmatchedKeywords.slice(0, 3).join("、")}`);
    }
    
    // 检查荣誉
    if (profile.honors.filter((h: string) => h.trim() !== "").length === 0) {
      sugg.push("可以补充奖学金、竞赛获奖等荣誉信息");
    }
    
    return sugg.length > 0 ? sugg : ["简历基础信息完整，可以通过AI对话进一步优化细节"];
  };

  // 开始AI优化
  const handleStartOptimization = () => {
    router.push("/chat");
  };

  // 返回修改
  const handleBack = () => {
    router.push("/jd-input");
  };

  if (!resumeData || !jdInfo) {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center">
        <motion.div
          animate={{ rotate: 360 }}
          transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
          className="w-8 h-8 border-4 border-blue-600 border-t-transparent rounded-full"
        />
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50">
      {/* Header */}
      <header className="border-b bg-white/80 backdrop-blur-sm sticky top-0 z-50">
        <div className="max-w-6xl mx-auto px-4 h-16 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2">
            <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center">
              <Sparkles className="w-5 h-5 text-white" />
            </div>
            <span className="font-bold text-xl text-slate-900">fluxCV</span>
          </Link>
          <div className="flex items-center gap-2">
            <Badge variant="secondary">步骤 3/4</Badge>
            <span className="text-sm text-slate-500">简历预览</span>
          </div>
        </div>
      </header>

      <main className="py-8 px-4">
        <div className="max-w-6xl mx-auto">
          <div className="grid lg:grid-cols-3 gap-6">
            {/* 左侧：简历预览 */}
            <div className="lg:col-span-2">
              <motion.div
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
              >
                <Card className="bg-white p-8 md:p-12 shadow-lg">
                  {/* 简历头部 */}
                  <div className="text-center mb-8">
                    <h1 className="text-3xl font-bold text-slate-900 mb-4">
                      {resumeData.basicInfo.name}
                    </h1>
                    <div className="flex flex-wrap justify-center gap-4 text-sm text-slate-600">
                      <span>{resumeData.basicInfo.phone}</span>
                      <span>|</span>
                      <span>{resumeData.basicInfo.email}</span>
                    </div>
                  </div>

                  {/* 求职意向 */}
                  {jdInfo.jobTitle && (
                    <div className="mb-6">
                      <h2 className="text-lg font-bold text-slate-900 border-b-2 border-slate-900 pb-1 mb-3">
                        求职意向
                      </h2>
                      <p className="text-slate-700">
                        {jdInfo.jobTitle} {jdInfo.company && `- ${jdInfo.company}`} {jdInfo.location && `| ${jdInfo.location}`}
                      </p>
                    </div>
                  )}

                  {/* 教育背景 */}
                  <div className="mb-6">
                    <h2 className="text-lg font-bold text-slate-900 border-b-2 border-slate-900 pb-1 mb-3">
                      教育背景
                    </h2>
                    {resumeData.education.map((edu, index) => (
                      <div key={index} className="mb-2">
                        <div className="flex justify-between items-baseline">
                          <span className="font-semibold text-slate-900">{edu.school}</span>
                          <span className="text-sm text-slate-500">{edu.time}</span>
                        </div>
                        <div className="text-slate-700">
                          {edu.degree} · {edu.major}
                        </div>
                      </div>
                    ))}
                  </div>

                  {/* 实习/项目经历 */}
                  <div className="mb-6">
                    <h2 className="text-lg font-bold text-slate-900 border-b-2 border-slate-900 pb-1 mb-3">
                      实习/项目经历
                    </h2>
                    {resumeData.experiences.map((exp, index) => (
                      <div key={index} className="mb-4">
                        <div className="flex justify-between items-baseline mb-1">
                          <span className="font-semibold text-slate-900">{exp.company}</span>
                          <span className="text-sm text-slate-500">{exp.time}</span>
                        </div>
                        <div className="text-slate-700 mb-2">{exp.role}</div>
                        <ul className="list-disc list-inside text-slate-600 space-y-1">
                          {exp.bullets.map((bullet, i) => (
                            <li key={i}>{bullet}</li>
                          ))}
                        </ul>
                      </div>
                    ))}
                  </div>

                  {/* 技能 */}
                  <div className="mb-6">
                    <h2 className="text-lg font-bold text-slate-900 border-b-2 border-slate-900 pb-1 mb-3">
                      技能
                    </h2>
                    <div className="flex flex-wrap gap-2">
                      {resumeData.skills.map((skill, index) => (
                        <span 
                          key={index}
                          className="px-3 py-1 bg-slate-100 text-slate-700 rounded-full text-sm"
                        >
                          {skill}
                        </span>
                      ))}
                    </div>
                  </div>

                  {/* 荣誉奖项 */}
                  {resumeData.honors.length > 0 && (
                    <div>
                      <h2 className="text-lg font-bold text-slate-900 border-b-2 border-slate-900 pb-1 mb-3">
                        荣誉奖项
                      </h2>
                      <ul className="list-disc list-inside text-slate-600 space-y-1">
                        {resumeData.honors.map((honor, index) => (
                          <li key={index}>{honor}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </Card>
              </motion.div>
            </div>

            {/* 右侧：分析和操作 */}
            <div className="space-y-6">
              {/* 匹配度分析 */}
              <motion.div
                initial={{ opacity: 0, x: 20 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: 0.1 }}
              >
                <Card className="p-6">
                  <div className="flex items-center gap-2 mb-4">
                    <Target className="w-5 h-5 text-blue-600" />
                    <h3 className="font-semibold">JD匹配度</h3>
                  </div>
                  
                  <div className="flex items-center justify-center mb-4">
                    <div className="relative w-32 h-32">
                      <svg className="w-full h-full transform -rotate-90">
                        <circle
                          cx="64"
                          cy="64"
                          r="56"
                          stroke="#e2e8f0"
                          strokeWidth="12"
                          fill="none"
                        />
                        <circle
                          cx="64"
                          cy="64"
                          r="56"
                          stroke={matchScore >= 80 ? "#22c55e" : matchScore >= 60 ? "#3b82f6" : "#f59e0b"}
                          strokeWidth="12"
                          fill="none"
                          strokeDasharray={`${matchScore * 3.52} 351.86`}
                          strokeLinecap="round"
                        />
                      </svg>
                      <div className="absolute inset-0 flex items-center justify-center">
                        <span className="text-3xl font-bold text-slate-900">{matchScore}</span>
                      </div>
                    </div>
                  </div>

                  <div className="text-center mb-4">
                    <Badge className={matchScore >= 80 ? "bg-green-100 text-green-700" : "bg-blue-100 text-blue-700"}>
                      {matchScore >= 80 ? "匹配度优秀" : matchScore >= 60 ? "匹配度良好" : "需要优化"}
                    </Badge>
                  </div>

                  <Separator className="my-4" />

                  <div>
                    <h4 className="text-sm font-medium text-slate-700 mb-2">提取的JD关键词：</h4>
                    <div className="flex flex-wrap gap-1">
                      {jdInfo.keywords.slice(0, 8).map((keyword, index) => (
                        <Badge key={index} variant="secondary" className="text-xs">
                          {keyword}
                        </Badge>
                      ))}
                    </div>
                  </div>
                </Card>
              </motion.div>

              {/* 优化建议 */}
              <motion.div
                initial={{ opacity: 0, x: 20 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: 0.2 }}
              >
                <Card className="p-6">
                  <div className="flex items-center gap-2 mb-4">
                    <Wand2 className="w-5 h-5 text-orange-600" />
                    <h3 className="font-semibold">优化建议</h3>
                  </div>
                  
                  <div className="space-y-3">
                    {suggestions.map((suggestion, index) => (
                      <div key={index} className="flex items-start gap-2">
                        <AlertCircle className="w-4 h-4 text-amber-500 mt-0.5 flex-shrink-0" />
                        <p className="text-sm text-slate-600">{suggestion}</p>
                      </div>
                    ))}
                  </div>
                </Card>
              </motion.div>

              {/* 操作按钮 */}
              <motion.div
                initial={{ opacity: 0, x: 20 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: 0.3 }}
                className="space-y-3"
              >
                <Button
                  onClick={handleStartOptimization}
                  className="w-full bg-blue-600 hover:bg-blue-700 h-12"
                  size="lg"
                >
                  <MessageCircle className="w-5 h-5 mr-2" />
                  AI对话优化简历
                </Button>
                
                <Button
                  variant="outline"
                  onClick={handleBack}
                  className="w-full"
                >
                  <ChevronLeft className="w-4 h-4 mr-2" />
                  返回修改JD
                </Button>

                <div className="bg-blue-50 p-4 rounded-lg">
                  <p className="text-sm text-blue-700">
                    <Sparkles className="w-4 h-4 inline mr-1" />
                    建议先使用AI对话优化简历细节，再导出最终版本
                  </p>
                </div>
              </motion.div>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
