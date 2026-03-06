"use client";

<<<<<<< HEAD
import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
=======
import { useState } from "react";
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Separator } from "@/components/ui/separator";
<<<<<<< HEAD
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { 
  Sparkles, 
  FileText, 
  Target, 
  Download, 
  Wand2, 
  AlertCircle, 
  CheckCircle, 
  User, 
  Loader2,
  ChevronRight,
  MessageCircle,
  RefreshCw,
  TrendingUp,
  Award,
  Zap,
  BarChart3,
  Wifi,
  WifiOff,
  ChevronLeft,
  Lightbulb,
  Clock,
  ArrowRight
} from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import Link from "next/link";
import { UserSelector } from "@/components/user-selector";
import { apiClient } from "@/lib/api-client";
import type { 
  JDAnalysisResponse, 
  ResumeContent, 
  ResumeEvaluation,
  OptimizationTask,
  ResumeOptimizationSession 
} from "@/types";
import {
  loadUserData,
  saveUserData,
  getCurrentUserId,
  setCurrentUserId,
  UserData,
} from "@/lib/storage";

// 转换后端简历数据为前端显示格式
const formatResumeForDisplay = (resume: ResumeContent, userData: UserData) => {
  return {
    name: resume.basic_info?.name || userData.user_profile?.basic_info?.name || "未命名",
    phone: resume.basic_info?.phone || userData.user_profile?.basic_info?.phone || "",
    email: resume.basic_info?.email || userData.user_profile?.basic_info?.email || "",
    education: resume.education || userData.user_profile?.education || [],
    experiences: resume.experiences || [],
    honors: resume.honors || userData.user_profile?.honors || [],
    skills: resume.skills || userData.user_profile?.skills || [],
  };
};

// 获取优先级颜色
const getPriorityColor = (priority: string) => {
  switch (priority) {
    case 'high': return 'bg-red-100 text-red-700 border-red-200';
    case 'medium': return 'bg-amber-100 text-amber-700 border-amber-200';
    case 'low': return 'bg-blue-100 text-blue-700 border-blue-200';
    default: return 'bg-slate-100 text-slate-700 border-slate-200';
  }
};

// 获取类别标签
const getCategoryLabel = (category: string) => {
  const labels: Record<string, string> = {
    experience: '经历描述',
    skills: '技能展示',
    education: '教育背景',
    format: '格式规范',
    keywords: '关键词匹配',
    quantification: '数据量化',
    star_method: 'STAR法则',
    jd_alignment: 'JD对齐'
  };
  return labels[category] || category;
};

// 获取类别图标颜色
const getCategoryIconColor = (category: string) => {
  const colors: Record<string, string> = {
    experience: 'text-blue-600',
    skills: 'text-green-600',
    education: 'text-purple-600',
    format: 'text-gray-600',
    keywords: 'text-orange-600',
    quantification: 'text-red-600',
    star_method: 'text-indigo-600',
    jd_alignment: 'text-teal-600'
  };
  return colors[category] || 'text-slate-600';
};

export default function ResumePage() {
  const router = useRouter();
  const [currentUserId, setCurrentUserIdState] = useState<string>("");
  const [userData, setUserData] = useState<UserData | null>(null);
  const [jdText, setJdText] = useState("");
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [isEvaluating, setIsEvaluating] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [isStartingOptimization, setIsStartingOptimization] = useState(false);
  const [showAnalysis, setShowAnalysis] = useState(false);
  const [showGapDialog, setShowGapDialog] = useState(false);
  const [currentGap, setCurrentGap] = useState<string | null>(null);
  const [generatedResume, setGeneratedResume] = useState<ReturnType<typeof formatResumeForDisplay> | null>(null);
  const [matchResult, setMatchResult] = useState<JDAnalysisResponse | null>(null);
  const [resumeEvaluation, setResumeEvaluation] = useState<ResumeEvaluation | null>(null);
  const [activeTab, setActiveTab] = useState("preview");
  const [connectionStatus, setConnectionStatus] = useState<"idle" | "success" | "error">("idle");
  const [connectionMessage, setConnectionMessage] = useState<string>("");
  const [isTestingConnection, setIsTestingConnection] = useState(false);

  // 初始化加载当前用户
  useEffect(() => {
    const init = async () => {
      setIsLoading(true);
      try {
        let userId = getCurrentUserId();
        if (!userId) {
          const response = await apiClient.getAllProfiles();
          if ("error" in response || !response.users || response.users.length === 0) {
            const newUserId = `user_${Math.random().toString(36).substring(2, 10)}`;
            await apiClient.updateProfile(newUserId, {
              user_id: newUserId,
              basic_info: { name: "", phone: "", email: "" },
              education: [],
              experiences: [],
              honors: [],
              skills: [],
            });
            userId = newUserId;
          } else {
            const profilesResponse = response as { users: Array<{ user_id: string }> };
            userId = profilesResponse.users[0].user_id;
          }
          if (userId) {
            setCurrentUserId(userId);
          }
        }
        if (userId) {
          setCurrentUserIdState(userId);
          await loadUser(userId);
        }
      } catch (error) {
        console.error("初始化失败:", error);
      } finally {
        setIsLoading(false);
      }
    };
    init();
  }, []);

  // 加载用户数据
  const loadUser = async (userId: string) => {
    try {
      const data = await loadUserData(userId);
      setUserData(data);
      
      // 恢复之前的JD
      if (data.jd_info?.content) {
        setJdText(data.jd_info.content);
      }
      
      // 恢复已生成的简历
      if (data.generated_resume) {
        setGeneratedResume(formatResumeForDisplay(data.generated_resume, data));
      }
      
      // 恢复评价结果
      if (data.resume_evaluation) {
        setResumeEvaluation(data.resume_evaluation);
      }
      
      // 恢复匹配结果
      if (data.match_result) {
        setMatchResult({
          analysis: {
            keywords: data.match_result.keywords || [],
            hard_skills: data.match_result.matched_keywords || [],
            soft_skills: [],
            core_responsibilities: []
          },
          matched_skills: data.match_result.matched_keywords || [],
          gaps: data.match_result.unmatched_keywords || [],
          score: data.match_result.score || 0,
          keyword_score: data.match_result.score || 0,
          semantic_score: data.match_result.score || 0,
          match_details: [],
          detailed_suggestions: data.match_result.detailed_suggestions || []
        });
        setShowAnalysis(true);
      }
    } catch (error) {
      console.error("加载用户数据失败:", error);
    }
  };

  // 处理用户切换
  const handleUserChange = async (userId: string, newUserData: UserData) => {
    setCurrentUserIdState(userId);
    setCurrentUserId(userId);
    setUserData(newUserData);
    setGeneratedResume(null);
    setShowAnalysis(false);
    setMatchResult(null);
    setResumeEvaluation(null);
    setActiveTab("preview");
    
    if (newUserData.jd_info?.content) {
      setJdText(newUserData.jd_info.content);
    } else {
      setJdText("");
    }
    
    if (newUserData.generated_resume) {
      setGeneratedResume(formatResumeForDisplay(newUserData.generated_resume, newUserData));
    }
    
    if (newUserData.resume_evaluation) {
      setResumeEvaluation(newUserData.resume_evaluation);
    }
  };

  // 测试API连接
  const handleTestConnection = async () => {
    setIsTestingConnection(true);
    setConnectionStatus("idle");
    setConnectionMessage("");
    
    try {
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL || ""}/api/test-connection`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
      });
      
      const data = await response.json();
      
      if (data.success) {
        setConnectionStatus("success");
        setConnectionMessage(`连接成功！模型: ${data.model_used || data.config?.model}`);
      } else {
        setConnectionStatus("error");
        setConnectionMessage(`连接失败: ${data.error || "未知错误"}`);
      }
    } catch (error) {
      setConnectionStatus("error");
      setConnectionMessage(`请求失败: ${error instanceof Error ? error.message : "未知错误"}`);
    } finally {
      setIsTestingConnection(false);
    }
  };

  // 分析 JD
  const handleAnalyze = async () => {
    if (!jdText.trim() || !currentUserId) return;

    setIsAnalyzing(true);
    setShowAnalysis(false);

    try {
      // 保存JD到本地
      await saveUserData(currentUserId, {
        jd_info: {
          content: jdText,
          timestamp: new Date().toISOString(),
        }
      });

      // 调用后端API分析JD
      const result = await apiClient.analyzeJd(jdText, currentUserId);
      if ("error" in result) {
        console.error("JD分析失败:", result.error);
        setMatchResult({
          score: 72,
          keyword_score: 70,
          semantic_score: 75,
          analysis: {
            keywords: ["数据分析", "SQL", "用户增长", "活动策划", "社群运营"],
            hard_skills: ["数据分析", "SQL"],
            soft_skills: ["用户增长", "活动策划", "社群运营"],
            core_responsibilities: [],
          },
          matched_skills: ["数据分析", "活动策划", "社群运营"],
          gaps: ["SQL", "用户增长"],
          match_details: [],
          detailed_suggestions: [],
        });
      } else {
        setMatchResult(result);
        // 保存匹配结果
        await saveUserData(currentUserId, {
          match_result: {
            score: result.score || 0,
            suggestions: result.gaps?.length > 0 ? [`建议补充: ${result.gaps.slice(0, 3).join('、')}`] : [],
            keywords: result.analysis?.keywords || [],
            matched_keywords: result.matched_skills || [],
            unmatched_keywords: result.gaps || [],
            detailed_suggestions: result.detailed_suggestions || []
          }
        });
      }
      setShowAnalysis(true);
    } catch (error) {
      console.error("分析JD失败:", error);
    } finally {
      setIsAnalyzing(false);
    }
  };

  // 生成简历
  const handleGenerate = async () => {
    if (!currentUserId || !userData) return;

    setIsGenerating(true);
    try {
      const result = await apiClient.generateResume(userData.user_profile, jdText, currentUserId);
      if (result && typeof result === "object" && "error" in result) {
        console.error("生成简历失败:", (result as { error: string }).error);
        const fallbackResume: ResumeContent = {
          basic_info: userData.user_profile?.basic_info,
          education: (userData.user_profile?.education || []).map(edu => ({ ...edu })) as Record<string, unknown>[],
          experiences: (userData.user_profile?.experiences?.map(exp => ({
            type: exp.type,
            company: exp.company,
            role: exp.role,
            time: exp.time,
            description: exp.description,
            bullets: exp.star
              ? [exp.star.situation, exp.star.task, exp.star.action, exp.star.result].filter(Boolean)
              : [exp.description],
          })) || []),
          honors: userData.user_profile?.honors,
          skills: userData.user_profile?.skills || [],
        };
        setGeneratedResume(formatResumeForDisplay(fallbackResume, userData));
        await saveUserData(currentUserId, { generated_resume: fallbackResume });
      } else {
        const resumeResult = result as ResumeContent;
        setGeneratedResume(formatResumeForDisplay(resumeResult, userData));
        await saveUserData(currentUserId, { generated_resume: resumeResult });
      }
    } catch (error) {
      console.error("生成简历失败:", error);
    } finally {
      setIsGenerating(false);
    }
  };

  // 评价简历
  const handleEvaluate = async () => {
    if (!currentUserId || !userData || !generatedResume) return;

    setIsEvaluating(true);
    try {
      // 构建简历内容
      const resumeContent: ResumeContent = {
        basic_info: {
          name: generatedResume.name,
          phone: generatedResume.phone,
          email: generatedResume.email
        },
        education: generatedResume.education as Record<string, unknown>[],
        experiences: generatedResume.experiences.map(exp => ({
          type: exp.type || 'internship',
          company: exp.company,
          role: exp.role,
          time: exp.time,
          description: exp.description,
          bullets: exp.bullets || []
        })),
        honors: generatedResume.honors,
        skills: generatedResume.skills,
        generated_at: new Date().toISOString()
      };

      const response = await apiClient.evaluateResume({
        user_id: currentUserId,
        jd_text: jdText,
        resume_content: resumeContent
      });

      if (response.success && response.evaluation) {
        setResumeEvaluation(response.evaluation);
        await saveUserData(currentUserId, { 
          resume_evaluation: response.evaluation 
        });
        setActiveTab("evaluation");
      } else {
        console.error("评价失败:", response.error);
        // 使用模拟数据
        const mockEvaluation: ResumeEvaluation = {
          overall_score: 75,
          dimensions: {
            jd_match: 80,
            content_quality: 70,
            skill_coverage: 75,
            format_score: 85,
            experience_depth: 65
          },
          summary: "简历整体质量良好，但在经历深度和数据量化方面还有提升空间。",
          suggestions: [
            {
              id: '1',
              category: 'quantification',
              priority: 'high',
              issue: '经历描述缺乏具体数据支撑',
              suggestion: '补充具体的数据指标，如用户数、转化率、增长率等',
              example: '将"负责用户运营"改为"负责5000+用户的运营，月活提升30%"',
              target_section: '实习经历',
              status: 'pending'
            },
            {
              id: '2',
              category: 'star_method',
              priority: 'medium',
              issue: '项目描述未使用STAR法则',
              suggestion: '按照情境-任务-行动-结果的格式重新组织描述',
              target_section: '项目经历',
              status: 'pending'
            },
            {
              id: '3',
              category: 'keywords',
              priority: 'medium',
              issue: '缺少JD中的核心关键词',
              suggestion: '在技能和经验部分增加"数据分析"、"SQL"等关键词',
              related_jd_keywords: ['数据分析', 'SQL'],
              status: 'pending'
            }
          ],
          evaluated_at: new Date().toISOString()
        };
        setResumeEvaluation(mockEvaluation);
        await saveUserData(currentUserId, { 
          resume_evaluation: mockEvaluation 
        });
        setActiveTab("evaluation");
      }
    } catch (error) {
      console.error("评价简历失败:", error);
    } finally {
      setIsEvaluating(false);
    }
  };

  // 开始AI对话优化
  const handleStartOptimization = async () => {
    console.log("handleStartOptimization called", { currentUserId, userData: !!userData, resumeEvaluation: !!resumeEvaluation, generatedResume: !!generatedResume });
    
    if (!currentUserId) {
      alert('用户信息缺失，请刷新页面重试');
      return;
    }
    if (!userData) {
      alert('用户数据加载失败，请刷新页面重试');
      return;
    }
    if (!resumeEvaluation) {
      alert('请先进行简历评价');
      return;
    }
    if (!generatedResume) {
      alert('简历数据缺失，请重新生成简历');
      return;
    }
    
    setIsStartingOptimization(true);
    try {
      // 创建优化会话
      // 过滤并清理 experiences 数据，确保必填字段不为空
      const validExperiences = (generatedResume.experiences || [])
        .filter((exp: { company?: string; role?: string; time?: string }) => 
          exp && exp.company && exp.role && exp.time
        )
        .map((exp: { type?: string; company: string; role: string; time: string; description?: string; bullets?: string[] }) => ({
          type: exp.type || 'internship',
          company: exp.company || '未知公司',
          role: exp.role || '未知职位',
          time: exp.time || '未知时间',
          description: exp.description || '',
          bullets: (exp.bullets || []).filter((b: string) => b && b.trim())
        }));

      const resumeContent: ResumeContent = {
        basic_info: {
          name: generatedResume.name || '未命名',
          phone: generatedResume.phone || '',
          email: generatedResume.email || ''
        },
        education: (generatedResume.education || []) as Record<string, unknown>[],
        experiences: validExperiences,
        honors: (generatedResume.honors || []).filter((h: string) => h && h.trim()),
        skills: (generatedResume.skills || []).filter((s: string) => s && s.trim()),
      };

      // 准备请求数据
      const requestData = {
        user_id: currentUserId,
        jd_text: jdText || '',
        resume_content: resumeContent,
        evaluation: resumeEvaluation
      };
      
      console.log("Creating optimization session with:", JSON.stringify(requestData, null, 2));

      const response = await apiClient.createOptimizationSession(requestData);

      console.log("Optimization session response:", response);

      if (response.success && response.session) {
        await saveUserData(currentUserId, {
          optimization_session: response.session
        });
        router.push("/chat");
      } else {
        alert(`创建优化会话失败：${response.error || '未知错误'}。请检查后端服务是否正常运行。`);
      }
    } catch (error) {
      console.error("创建优化会话失败:", error);
      // 尝试提取更详细的错误信息
      let errorMessage = error instanceof Error ? error.message : '网络连接出现问题';
      
      // 如果是 APIError，尝试提取详细的验证错误
      if (error && typeof error === 'object' && 'status' in error && 'details' in error) {
        const apiError = error as { status: number; details?: Record<string, unknown> };
        if (apiError.status === 422 && apiError.details) {
          errorMessage = `数据验证失败: ${JSON.stringify(apiError.details)}`;
        }
      }
      
      alert(`创建优化会话失败：${errorMessage}。请检查后端服务是否正常运行。`);
    } finally {
      setIsStartingOptimization(false);
    }
=======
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
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
  };

  // 处理 Gap 补充
  const handleFillGap = () => {
    setShowGapDialog(false);
<<<<<<< HEAD
    handleGenerate();
  };

  // 导出简历
  const handleExport = async (format: "pdf" | "docx" | "markdown" = "pdf") => {
    if (!currentUserId || !generatedResume) {
      alert("请先生成简历");
      return;
    }
    try {
      let blob: Blob;
      let filename: string;
      
      if (format === "pdf") {
        blob = await apiClient.exportPdf(currentUserId, jdText, "standard");
        filename = `resume_${generatedResume.name || currentUserId}.md`;
      } else {
        const resumeContent: ResumeContent = {
          basic_info: {
            name: generatedResume.name,
            phone: generatedResume.phone,
            email: generatedResume.email
          },
          education: generatedResume.education as Record<string, unknown>[],
          experiences: generatedResume.experiences.map(exp => ({
            type: exp.type || 'internship',
            company: exp.company,
            role: exp.role,
            time: exp.time,
            description: exp.description,
            bullets: exp.bullets || []
          })),
          honors: generatedResume.honors,
          skills: generatedResume.skills,
        };
        blob = await apiClient.exportResume(resumeContent, format, currentUserId);
        
        const ext = format === "markdown" ? "md" : format === "docx" ? "txt" : format;
        filename = `resume_${generatedResume.name || currentUserId}.${ext}`;
      }
      
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
    } catch (error) {
      console.error("导出简历失败:", error);
      alert(`导出失败: ${error instanceof Error ? error.message : "未知错误"}`);
    }
  };

  // 计算已完成任务数
  const completedTasksCount = resumeEvaluation?.suggestions.filter(
    t => t.status === 'completed'
  ).length || 0;
  const totalTasksCount = resumeEvaluation?.suggestions.length || 0;

  if (isLoading) {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center">
        <div className="flex items-center gap-2 text-slate-500">
          <Loader2 className="w-5 h-5 animate-spin" />
          加载中...
        </div>
      </div>
    );
  }

=======
    // 模拟补充后重新生成
    handleGenerate();
  };

>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
  return (
    <div className="min-h-screen bg-slate-50">
      {/* Header */}
      <header className="border-b bg-white sticky top-0 z-50">
<<<<<<< HEAD
        <div className="max-w-7xl mx-auto px-4 h-16 flex items-center justify-between">
=======
        <div className="max-w-6xl mx-auto px-4 h-16 flex items-center justify-between">
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
          <Link href="/" className="flex items-center gap-2">
            <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center">
              <Sparkles className="w-5 h-5 text-white" />
            </div>
            <span className="font-bold text-lg">fluxCV</span>
          </Link>
          <nav className="flex items-center gap-4">
<<<<<<< HEAD
            <Button
              variant="outline"
              size="sm"
              onClick={handleTestConnection}
              disabled={isTestingConnection}
              className="gap-2"
            >
              {isTestingConnection ? (
                <motion.div
                  animate={{ rotate: 360 }}
                  transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
                  className="w-4 h-4 border-2 border-current border-t-transparent rounded-full"
                />
              ) : connectionStatus === "success" ? (
                <Wifi className="w-4 h-4 text-green-500" />
              ) : connectionStatus === "error" ? (
                <WifiOff className="w-4 h-4 text-red-500" />
              ) : (
                <Wifi className="w-4 h-4" />
              )}
              {isTestingConnection ? "测试中..." : "测试API"}
            </Button>
=======
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
            <Link href="/chat">
              <Button variant="ghost">AI 访谈</Button>
            </Link>
            <Link href="/warehouse">
              <Button variant="ghost">我的仓库</Button>
            </Link>
<<<<<<< HEAD
            <UserSelector onUserChange={handleUserChange} currentUserId={currentUserId} />
=======
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
          </nav>
        </div>
      </header>

<<<<<<< HEAD
      {/* Connection Status Message */}
      {connectionMessage && (
        <div className={`text-center py-2 text-sm ${
          connectionStatus === "success" ? "bg-green-50 text-green-700" : "bg-red-50 text-red-700"
        }`}>
          {connectionStatus === "success" ? "✅" : "❌"} {connectionMessage}
        </div>
      )}

      <main className="max-w-7xl mx-auto p-6">
        {!generatedResume ? (
          /* 步骤1: JD输入和分析 */
          <div className="grid lg:grid-cols-2 gap-8">
            {/* 左侧：JD 输入 */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <h1 className="text-2xl font-bold">简历生成器</h1>
                {userData?.user_profile?.basic_info?.name && (
                  <Badge variant="secondary" className="flex items-center gap-1">
                    <User className="w-3 h-3" />
                    {userData.user_profile.basic_info.name}
                  </Badge>
                )}
              </div>
              <p className="text-slate-500 mb-6">粘贴目标职位的 JD，AI 会为你生成最匹配的简历</p>

=======
      <main className="max-w-6xl mx-auto p-6">
        {!generatedResume ? (
          <div className="grid lg:grid-cols-2 gap-8">
            {/* 左侧：JD 输入 */}
            <div>
              <h1 className="text-2xl font-bold mb-2">简历生成器</h1>
              <p className="text-slate-500 mb-6">粘贴目标职位的 JD，AI 会为你生成最匹配的简历</p>
              
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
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
<<<<<<< HEAD
                <Button
                  onClick={handleAnalyze}
                  disabled={!jdText.trim() || isAnalyzing || !currentUserId}
=======
                <Button 
                  onClick={handleAnalyze}
                  disabled={!jdText.trim() || isAnalyzing}
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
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
<<<<<<< HEAD
                {showAnalysis && matchResult && (
=======
                {showAnalysis && (
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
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
<<<<<<< HEAD
                          <span className="text-2xl font-bold text-blue-600">{matchResult.score}</span>
                          <span className="text-slate-500">/ 100</span>
                        </div>
                      </div>

                      <div className="space-y-4">
                        {matchResult.matched_skills && matchResult.matched_skills.length > 0 && (
                          <div>
                            <p className="text-sm text-slate-500 mb-2">已匹配技能</p>
                            <div className="flex flex-wrap gap-2">
                              {matchResult.matched_skills.map((skill) => (
                                <Badge key={skill} className="bg-green-100 text-green-700">
                                  <CheckCircle className="w-3 h-3 mr-1" />
                                  {skill}
                                </Badge>
                              ))}
                            </div>
                          </div>
                        )}

                        {matchResult.gaps && matchResult.gaps.length > 0 && (
                          <div>
                            <p className="text-sm text-slate-500 mb-2">待补充能力</p>
                            <div className="flex flex-wrap gap-2">
                              {matchResult.gaps.map((gap) => (
=======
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
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
                                <Badge key={gap} variant="secondary" className="bg-orange-100 text-orange-700">
                                  <AlertCircle className="w-3 h-3 mr-1" />
                                  {gap}
                                </Badge>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>

<<<<<<< HEAD
                      <Button
                        onClick={handleGenerate}
                        disabled={isGenerating}
                        className="w-full mt-6 bg-blue-600 hover:bg-blue-700"
                      >
                        {isGenerating ? (
                          <>
                            <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                            生成中...
                          </>
                        ) : (
                          <>
                            <FileText className="w-4 h-4 mr-2" />
                            生成简历
                          </>
                        )}
=======
                      <Button 
                        onClick={handleGenerate}
                        className="w-full mt-6 bg-blue-600 hover:bg-blue-700"
                      >
                        <FileText className="w-4 h-4 mr-2" />
                        生成简历
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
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
<<<<<<< HEAD

                {/* 用户信息预览 */}
                {userData?.user_profile && (
                  <div className="mt-6 pt-6 border-t border-blue-200">
                    <h4 className="font-medium text-sm text-slate-700 mb-3">当前用户资料</h4>
                    <div className="space-y-2 text-sm">
                      <div className="flex justify-between">
                        <span className="text-slate-500">姓名</span>
                        <span>{userData.user_profile.basic_info?.name || "未填写"}</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-slate-500">经历</span>
                        <span>{userData.user_profile.experiences?.length || 0} 段</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-slate-500">教育</span>
                        <span>{userData.user_profile.education?.length || 0} 条</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-slate-500">技能</span>
                        <span>{userData.user_profile.skills?.length || 0} 个</span>
                      </div>
                    </div>
                    {(!userData.user_profile.experiences || userData.user_profile.experiences.length === 0) && (
                      <div className="mt-3 p-3 bg-orange-50 rounded-lg text-xs text-orange-700">
                        ⚠️ 您的经历库为空，建议先去<a href="/onboarding" className="underline">完善资料</a>
                      </div>
                    )}
                  </div>
                )}
=======
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
              </Card>
            </div>
          </div>
        ) : (
<<<<<<< HEAD
          /* 步骤2: 简历预览和评价 */
          <div className="space-y-6">
            {/* 顶部操作栏 */}
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-4">
                <h1 className="text-2xl font-bold">简历预览与优化</h1>
                {resumeEvaluation && (
                  <Badge className="bg-green-100 text-green-700 gap-1">
                    <Award className="w-3 h-3" />
                    评分 {resumeEvaluation.overall_score}
                  </Badge>
                )}
              </div>
              <div className="flex items-center gap-2">
                <Button
                  variant="outline"
                  onClick={() => setGeneratedResume(null)}
                  className="gap-2"
                >
                  <RefreshCw className="w-4 h-4" />
                  重新生成
                </Button>
                <Button
                  variant="outline"
                  onClick={() => handleExport("pdf")}
                  className="gap-2"
                >
                  <Download className="w-4 h-4" />
                  导出PDF
                </Button>
              </div>
            </div>

            {/* 主内容区 */}
            <div className="grid lg:grid-cols-3 gap-6">
              {/* 左侧：简历预览 */}
              <div className="lg:col-span-2">
                <Tabs value={activeTab} onValueChange={setActiveTab}>
                  <TabsList className="mb-4">
                    <TabsTrigger value="preview" className="gap-2">
                      <FileText className="w-4 h-4" />
                      简历预览
                    </TabsTrigger>
                    <TabsTrigger value="evaluation" className="gap-2">
                      <BarChart3 className="w-4 h-4" />
                      AI评价
                      {resumeEvaluation && (
                        <Badge variant="secondary" className="ml-1 text-xs">
                          {resumeEvaluation.overall_score}分
                        </Badge>
                      )}
                    </TabsTrigger>
                    <TabsTrigger value="analysis" className="gap-2">
                      <Target className="w-4 h-4" />
                      匹配分析
                    </TabsTrigger>
                  </TabsList>

                  <TabsContent value="preview">
                    <Card className="p-8 bg-white shadow-lg max-h-[calc(100vh-280px)] overflow-y-auto">
                      {/* 简历头部 */}
                      <div className="text-center mb-6">
                        <h1 className="text-3xl font-bold text-slate-900 mb-2">{generatedResume.name}</h1>
                        <p className="text-slate-600">{generatedResume.phone} | {generatedResume.email}</p>
                      </div>

                      <Separator className="my-4" />

                      {/* 教育背景 */}
                      {generatedResume.education && generatedResume.education.length > 0 && (
                        <div className="mb-6">
                          <h2 className="text-lg font-bold text-slate-900 mb-3 border-b pb-1">教育背景</h2>
                          {generatedResume.education.map((edu, index) => {
                            const eduItem = edu as { school?: string; major?: string; degree?: string; time?: string };
                            return (
                              <div key={index} className="flex justify-between items-start mb-2">
                                <div>
                                  <p className="font-semibold">{eduItem.school}</p>
                                  <p className="text-slate-600">{eduItem.major} · {eduItem.degree}</p>
                                </div>
                                <span className="text-slate-500 text-sm">{eduItem.time}</span>
                              </div>
                            );
                          })}
                        </div>
                      )}

                      {/* 实习经历 */}
                      {generatedResume.experiences && generatedResume.experiences.length > 0 && (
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
                                {exp.bullets?.map((bullet, i) => (
                                  <li key={i} className="flex items-start gap-2">
                                    <span className="text-blue-600 mt-1">•</span>
                                    {bullet}
                                  </li>
                                ))}
                              </ul>
                            </div>
                          ))}
                        </div>
                      )}

                      {/* 荣誉奖项 */}
                      {generatedResume.honors && generatedResume.honors.length > 0 && (
                        <div className="mb-6">
                          <h2 className="text-lg font-bold text-slate-900 mb-3 border-b pb-1">荣誉奖项</h2>
                          <ul className="space-y-1 text-sm text-slate-700">
                            {generatedResume.honors.map((honor, index) => (
                              <li key={index} className="flex items-start gap-2">
                                <span className="text-blue-600 mt-1">•</span>
                                {honor}
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {/* 技能 */}
                      {generatedResume.skills && generatedResume.skills.length > 0 && (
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
                      )}
                    </Card>
                  </TabsContent>

                  <TabsContent value="evaluation">
                    {!resumeEvaluation ? (
                      <Card className="p-8 text-center">
                        <BarChart3 className="w-16 h-16 text-slate-300 mx-auto mb-4" />
                        <h3 className="text-lg font-semibold text-slate-700 mb-2">AI简历评价</h3>
                        <p className="text-slate-500 mb-6">让AI对生成的简历进行多维度评价，获取个性化优化建议</p>
                        <Button 
                          onClick={handleEvaluate}
                          disabled={isEvaluating}
                          className="bg-blue-600 hover:bg-blue-700"
                        >
                          {isEvaluating ? (
                            <>
                              <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                              评价中...
                            </>
                          ) : (
                            <>
                              <TrendingUp className="w-4 h-4 mr-2" />
                              开始评价
                            </>
                          )}
                        </Button>
                      </Card>
                    ) : (
                      <div className="space-y-6">
                        {/* 评分总览 */}
                        <Card className="p-6">
                          <h3 className="font-semibold mb-6 flex items-center gap-2">
                            <Award className="w-5 h-5 text-blue-600" />
                            简历评分
                          </h3>
                          
                          <div className="flex items-center justify-center mb-6">
                            <div className="relative w-40 h-40">
                              <svg className="w-full h-full transform -rotate-90">
                                <circle
                                  cx="80"
                                  cy="80"
                                  r="70"
                                  stroke="#e2e8f0"
                                  strokeWidth="12"
                                  fill="none"
                                />
                                <circle
                                  cx="80"
                                  cy="80"
                                  r="70"
                                  stroke={resumeEvaluation.overall_score >= 80 ? "#22c55e" : 
                                          resumeEvaluation.overall_score >= 60 ? "#3b82f6" : "#f59e0b"}
                                  strokeWidth="12"
                                  fill="none"
                                  strokeDasharray={`${resumeEvaluation.overall_score * 4.4} 440`}
                                  strokeLinecap="round"
                                />
                              </svg>
                              <div className="absolute inset-0 flex items-center justify-center flex-col">
                                <span className="text-4xl font-bold text-slate-900">{resumeEvaluation.overall_score}</span>
                                <span className="text-sm text-slate-500">综合评分</span>
                              </div>
                            </div>
                          </div>

                          {/* 各维度得分 */}
                          <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
                            {Object.entries(resumeEvaluation.dimensions).map(([key, score]) => (
                              <div key={key} className="text-center p-3 bg-slate-50 rounded-lg">
                                <div className="text-2xl font-bold text-blue-600">{score}</div>
                                <div className="text-xs text-slate-500 mt-1">
                                  {key === 'jd_match' && 'JD匹配'}
                                  {key === 'content_quality' && '内容质量'}
                                  {key === 'skill_coverage' && '技能覆盖'}
                                  {key === 'format_score' && '格式规范'}
                                  {key === 'experience_depth' && '经历深度'}
                                </div>
                              </div>
                            ))}
                          </div>

                          {/* 评价总结 */}
                          <div className="mt-6 p-4 bg-blue-50 rounded-lg">
                            <div className="flex items-start gap-2">
                              <Lightbulb className="w-5 h-5 text-blue-600 mt-0.5" />
                              <p className="text-slate-700">{resumeEvaluation.summary}</p>
                            </div>
                          </div>
                        </Card>

                        {/* 优化建议看板 */}
                        <Card className="p-6">
                          <div className="flex items-center justify-between mb-6">
                            <h3 className="font-semibold flex items-center gap-2">
                              <Zap className="w-5 h-5 text-amber-500" />
                              优化建议
                            </h3>
                            <div className="flex items-center gap-2">
                              <span className="text-sm text-slate-500">
                                进度: {completedTasksCount}/{totalTasksCount}
                              </span>
                              <div className="w-24 h-2 bg-slate-100 rounded-full overflow-hidden">
                                <div 
                                  className="h-full bg-green-500 rounded-full transition-all"
                                  style={{ width: `${totalTasksCount > 0 ? (completedTasksCount / totalTasksCount) * 100 : 0}%` }}
                                />
                              </div>
                            </div>
                          </div>

                          <div className="space-y-3">
                            {resumeEvaluation.suggestions.map((task, index) => (
                              <motion.div
                                key={task.id}
                                initial={{ opacity: 0, y: 10 }}
                                animate={{ opacity: 1, y: 0 }}
                                transition={{ delay: index * 0.05 }}
                                className={`p-4 rounded-lg border-l-4 transition-all ${
                                  task.status === 'completed' 
                                    ? 'bg-green-50 border-green-500' 
                                    : 'bg-slate-50 border-slate-300 hover:border-blue-400'
                                }`}
                              >
                                <div className="flex items-start justify-between gap-4">
                                  <div className="flex-1">
                                    <div className="flex items-center gap-2 mb-2">
                                      <Badge className={getPriorityColor(task.priority)}>
                                        {task.priority === 'high' ? '高' : task.priority === 'medium' ? '中' : '低'}
                                      </Badge>
                                      <Badge variant="secondary" className="text-xs">
                                        {getCategoryLabel(task.category)}
                                      </Badge>
                                      {task.target_section && (
                                        <span className="text-xs text-slate-500">
                                          {task.target_section}
                                        </span>
                                      )}
                                    </div>
                                    <p className="font-medium text-slate-900 mb-1">{task.issue}</p>
                                    <p className="text-sm text-slate-600 mb-2">{task.suggestion}</p>
                                    {task.example && (
                                      <div className="p-2 bg-white rounded border text-sm text-slate-600">
                                        <span className="text-slate-400">示例: </span>{task.example}
                                      </div>
                                    )}
                                  </div>
                                  <div className="flex items-center">
                                    {task.status === 'completed' ? (
                                      <CheckCircle className="w-6 h-6 text-green-500" />
                                    ) : (
                                      <div className="w-6 h-6 rounded-full border-2 border-slate-300" />
                                    )}
                                  </div>
                                </div>
                              </motion.div>
                            ))}
                          </div>

                          {/* 开始优化按钮 */}
                          {completedTasksCount < totalTasksCount && (
                            <div className="mt-6 text-center">
                              <Button 
                                onClick={(e) => {
                                  console.log("Button clicked!", e);
                                  handleStartOptimization();
                                }}
                                disabled={isStartingOptimization}
                                className="bg-blue-600 hover:bg-blue-700 gap-2"
                                size="lg"
                                type="button"
                              >
                                {isStartingOptimization ? (
                                  <>
                                    <Loader2 className="w-5 h-5 animate-spin" />
                                    创建会话中...
                                  </>
                                ) : (
                                  <>
                                    <MessageCircle className="w-5 h-5" />
                                    AI对话优化简历
                                    <ChevronRight className="w-5 h-5" />
                                  </>
                                )}
                              </Button>
                              <p className="text-sm text-slate-500 mt-2">
                                逐个解决 {totalTasksCount - completedTasksCount} 条建议，让简历更完美
                              </p>
                            </div>
                          )}

                          {completedTasksCount === totalTasksCount && totalTasksCount > 0 && (
                            <div className="mt-6 p-4 bg-green-50 rounded-lg text-center">
                              <CheckCircle className="w-8 h-8 text-green-500 mx-auto mb-2" />
                              <p className="text-green-700 font-medium">所有建议已解决！</p>
                              <p className="text-sm text-green-600 mt-1">你的简历已经达到最佳状态</p>
                            </div>
                          )}
                        </Card>
                      </div>
                    )}
                  </TabsContent>

                  <TabsContent value="analysis">
                    <Card className="p-6">
                      {matchResult ? (
                        <div className="space-y-6">
                          <div className="text-center">
                            <h3 className="text-lg font-semibold mb-4">JD匹配度分析</h3>
                            <div className="relative w-40 h-40 mx-auto">
                              <svg className="w-full h-full transform -rotate-90">
                                <circle
                                  cx="80"
                                  cy="80"
                                  r="70"
                                  stroke="#e2e8f0"
                                  strokeWidth="12"
                                  fill="none"
                                />
                                <circle
                                  cx="80"
                                  cy="80"
                                  r="70"
                                  stroke={matchResult.score >= 80 ? "#22c55e" : 
                                          matchResult.score >= 60 ? "#3b82f6" : "#f59e0b"}
                                  strokeWidth="12"
                                  fill="none"
                                  strokeDasharray={`${matchResult.score * 4.4} 440`}
                                  strokeLinecap="round"
                                />
                              </svg>
                              <div className="absolute inset-0 flex items-center justify-center">
                                <span className="text-4xl font-bold text-slate-900">{matchResult.score}</span>
                              </div>
                            </div>
                            <Badge className={matchResult.score >= 80 ? "bg-green-100 text-green-700" : "bg-blue-100 text-blue-700"}>
                              {matchResult.score >= 80 ? "匹配度优秀" : 
                               matchResult.score >= 60 ? "匹配度良好" : "需要优化"}
                            </Badge>
                          </div>

                          <Separator />

                          {matchResult.matched_skills && matchResult.matched_skills.length > 0 && (
                            <div>
                              <h4 className="font-medium mb-3">已匹配技能</h4>
                              <div className="flex flex-wrap gap-2">
                                {matchResult.matched_skills.map((skill, index) => (
                                  <Badge key={index} className="bg-green-100 text-green-700">
                                    <CheckCircle className="w-3 h-3 mr-1" />
                                    {skill}
                                  </Badge>
                                ))}
                              </div>
                            </div>
                          )}

                          {matchResult.gaps && matchResult.gaps.length > 0 && (
                            <div>
                              <h4 className="font-medium mb-3">待补充能力</h4>
                              <div className="flex flex-wrap gap-2">
                                {matchResult.gaps.map((gap, index) => (
                                  <Badge key={index} variant="secondary">
                                    {gap}
                                  </Badge>
                                ))}
                              </div>
                            </div>
                          )}
                        </div>
                      ) : (
                        <div className="text-center py-12 text-slate-500">
                          <Target className="w-16 h-16 mx-auto mb-4 opacity-50" />
                          <p>暂无匹配分析数据</p>
                        </div>
                      )}
                    </Card>
                  </TabsContent>
                </Tabs>
              </div>

              {/* 右侧：操作面板 */}
              <div className="space-y-4">
                {/* 快速操作 */}
                <Card className="p-6 sticky top-24">
                  <h3 className="font-semibold mb-4">操作</h3>
                  
                  {!resumeEvaluation ? (
                    <div className="space-y-3">
                      <Button 
                        onClick={handleEvaluate}
                        disabled={isEvaluating}
                        className="w-full bg-blue-600 hover:bg-blue-700 gap-2"
                      >
                        {isEvaluating ? (
                          <Loader2 className="w-4 h-4 animate-spin" />
                        ) : (
                          <TrendingUp className="w-4 h-4" />
                        )}
                        AI评价简历
                      </Button>
                      <Button 
                        variant="outline" 
                        onClick={() => handleExport("pdf")}
                        className="w-full gap-2"
                      >
                        <Download className="w-4 h-4" />
                        导出PDF
                      </Button>
                    </div>
                  ) : (
                    <div className="space-y-3">
                      {completedTasksCount < totalTasksCount && (
                        <Button 
                          onClick={(e) => {
                            console.log("AI对话优化 button clicked!", e);
                            handleStartOptimization();
                          }}
                          disabled={isStartingOptimization}
                          className="w-full bg-blue-600 hover:bg-blue-700 gap-2"
                          type="button"
                        >
                          {isStartingOptimization ? (
                            <Loader2 className="w-4 h-4 animate-spin" />
                          ) : (
                            <>
                              <MessageCircle className="w-4 h-4" />
                              AI对话优化
                              <ArrowRight className="w-4 h-4" />
                            </>
                          )}
                        </Button>
                      )}
                      
                      <div className="grid grid-cols-3 gap-2">
                        <Button 
                          variant="outline" 
                          size="sm"
                          onClick={() => handleExport("pdf")}
                          className="gap-1"
                        >
                          <Download className="w-3 h-3" />
                          PDF
                        </Button>
                        <Button 
                          variant="outline" 
                          size="sm"
                          onClick={() => handleExport("docx")}
                          className="gap-1"
                        >
                          <FileText className="w-3 h-3" />
                          Word
                        </Button>
                        <Button 
                          variant="outline" 
                          size="sm"
                          onClick={() => handleExport("markdown")}
                          className="gap-1"
                        >
                          <FileText className="w-3 h-3" />
                          MD
                        </Button>
                      </div>

                      <Button 
                        variant="outline" 
                        onClick={() => setGeneratedResume(null)}
                        className="w-full gap-2"
                      >
                        <RefreshCw className="w-4 h-4" />
                        重新生成
                      </Button>
                    </div>
                  )}

                  <Separator className="my-4" />

                  {/* 状态提示 */}
                  <div className="space-y-2 text-sm">
                    <div className="flex justify-between">
                      <span className="text-slate-500">简历状态</span>
                      <Badge variant="secondary">已生成</Badge>
                    </div>
                    {resumeEvaluation && (
                      <>
                        <div className="flex justify-between">
                          <span className="text-slate-500">综合评分</span>
                          <span className="font-medium">{resumeEvaluation.overall_score}/100</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-slate-500">待优化项</span>
                          <span className="font-medium">{totalTasksCount - completedTasksCount} 条</span>
                        </div>
                      </>
                    )}
                  </div>

                  {/* 提示信息 */}
                  <div className="mt-4 p-3 bg-amber-50 rounded-lg">
                    <p className="text-xs text-amber-700 flex items-start gap-1">
                      <Lightbulb className="w-3 h-3 mt-0.5 flex-shrink-0" />
                      {resumeEvaluation 
                        ? "建议先使用AI对话优化，再导出最终版本"
                        : "先生成AI评价，获取个性化优化建议"
                      }
                    </p>
                  </div>
                </Card>

                {/* JD关键词 */}
                {matchResult?.analysis?.keywords && matchResult.analysis.keywords.length > 0 && (
                  <Card className="p-4">
                    <h4 className="text-sm font-medium text-slate-700 mb-3">JD关键词</h4>
                    <div className="flex flex-wrap gap-1">
                      {matchResult.analysis.keywords.slice(0, 10).map((keyword, index) => (
                        <Badge key={index} variant="secondary" className="text-xs">
                          {keyword}
                        </Badge>
                      ))}
                    </div>
                  </Card>
                )}
              </div>
=======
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
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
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
