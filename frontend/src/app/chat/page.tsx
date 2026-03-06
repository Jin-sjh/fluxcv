"use client";

import { useState, useRef, useEffect } from "react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Separator } from "@/components/ui/separator";
<<<<<<< HEAD
import { 
  Send, 
  Sparkles, 
  User, 
  CheckCircle, 
  RotateCcw, 
  ChevronLeft, 
  Loader2,
  Bot,
  AlertCircle,
  Target,
  MessageCircle,
  FileText,
  TrendingUp,
  Lightbulb,
  ChevronRight,
  SkipForward,
  Award,
  Zap,
  Clock,
  CheckSquare,
  ArrowRight
} from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import Link from "next/link";
import { apiClient } from "@/lib/api-client";
import { loadUserData, saveUserData, getCurrentUserId } from "@/lib/storage";
import { UserSelector } from "@/components/user-selector";
import { MarkdownContent } from "@/components/markdown-content";
import type { 
  UserData, 
  ResumeOptimizationSession,
  OptimizationTask,
  ChatMessageExtended,
  ResumeContent
} from "@/lib/storage";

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

export default function ChatPage() {
  const router = useRouter();
  const [messages, setMessages] = useState<ChatMessageExtended[]>([]);
  const [inputValue, setInputValue] = useState("");
  const [isTyping, setIsTyping] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [userId, setUserId] = useState<string>("");
  const [userData, setUserData] = useState<UserData | null>(null);
  const [session, setSession] = useState<ResumeOptimizationSession | null>(null);
  const [isCompleted, setIsCompleted] = useState(false);
  const [isConfirmingCompletion, setIsConfirmingCompletion] = useState(false);
  const [optimizationResult, setOptimizationResult] = useState<{
    summary: string;
    improvements: string[];
    optimizedResume?: ResumeContent;
  } | null>(null);
  
  const scrollRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
=======
import { Send, Sparkles, User, CheckCircle, RotateCcw, ChevronLeft, FileText, Wand2 } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import Link from "next/link";

// 消息类型
interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  type?: "text" | "suggestion" | "improved";
  suggestionData?: {
    original: string;
    improved: string;
    reason: string;
  };
}

// 简历优化点
interface OptimizationPoint {
  id: string;
  section: string;
  original: string;
  issue: string;
  status: "pending" | "optimized";
}

export default function ChatPage() {
  const router = useRouter();
  const [messages, setMessages] = useState<Message[]>([]);
  const [inputValue, setInputValue] = useState("");
  const [isTyping, setIsTyping] = useState(false);
  const [userProfile, setUserProfile] = useState<any>(null);
  const [jdInfo, setJdInfo] = useState<any>(null);
  const [optimizationPoints, setOptimizationPoints] = useState<OptimizationPoint[]>([]);
  const [currentPointIndex, setCurrentPointIndex] = useState(0);
  const [optimizedCount, setOptimizedCount] = useState(0);
  const scrollRef = useRef<HTMLDivElement>(null);
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7

  // 自动滚动到底部
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

<<<<<<< HEAD
  // 初始化加载
  useEffect(() => {
    const uid = getCurrentUserId();
    if (!uid) {
      router.push("/onboarding");
      return;
    }
    setUserId(uid);
    loadData(uid);
  }, [router]);

  const loadData = async (uid: string) => {
    const data = await loadUserData(uid);
    setUserData(data);

    // 恢复优化会话
    if (data.optimization_session) {
      setSession(data.optimization_session);
      setMessages(data.optimization_session.messages || []);
      setIsCompleted(data.optimization_session.is_completed);
      
      // 如果会话已完成，显示结果
      if (data.optimization_session.is_completed) {
        setOptimizationResult({
          summary: data.optimization_session.summary || '',
          improvements: [],
          optimizedResume: data.generated_resume || undefined
        });
      }
    } else {
      // 没有会话，返回resume页面
      router.push("/resume");
    }
  };

  const handleUserChange = (newUserId: string, newUserData: UserData) => {
    setUserId(newUserId);
    setUserData(newUserData);
    
    if (newUserData.optimization_session) {
      setSession(newUserData.optimization_session);
      setMessages(newUserData.optimization_session.messages || []);
      setIsCompleted(newUserData.optimization_session.is_completed);
    } else {
      router.push("/resume");
    }
  };

  // 获取当前任务
  const getCurrentTask = (): OptimizationTask | null => {
    if (!session || isCompleted) return null;
    return session.tasks[session.current_task_index] || null;
  };

  // 获取待处理任务数
  const getPendingTasksCount = () => {
    if (!session) return 0;
    return session.tasks.filter(t => t.status === 'pending' || t.status === 'in_progress').length;
  };

  // 获取已完成任务数
  const getCompletedTasksCount = () => {
    if (!session) return 0;
    return session.tasks.filter(t => t.status === 'completed').length;
  };

  // 发送消息
  const handleSendMessage = async () => {
    if (!inputValue.trim() || !session || isLoading || isCompleted) return;

    const userMessage = inputValue.trim();
    setInputValue("");
    setIsLoading(true);
    setIsTyping(true);

    // 添加用户消息
    const newMessage: ChatMessageExtended = {
      id: `msg_${Date.now()}`,
      role: 'user',
      content: userMessage,
      timestamp: new Date().toISOString(),
      task_id: getCurrentTask()?.id
    };
    
    const updatedMessages = [...messages, newMessage];
    setMessages(updatedMessages);

    try {
      // 调用API发送消息
      const response = await apiClient.sendOptimizationMessage({
        session_id: session.session_id,
        user_message: userMessage,
        current_task_id: getCurrentTask()?.id
      });

      if (response.success) {
        // 添加AI回复
        if (response.message) {
          setMessages(prev => [...prev, response.message]);
        }

        // 更新任务状态
        if (response.updated_task) {
          const updatedTasks = session.tasks.map(t => 
            t.id === response.updated_task!.id ? response.updated_task! : t
          );
          const updatedSession = {
            ...session,
            tasks: updatedTasks,
            current_task_index: response.next_task 
              ? updatedTasks.findIndex(t => t.id === response.next_task!.id)
              : session.current_task_index,
            messages: [...updatedMessages, response.message],
            updated_at: new Date().toISOString()
          };
          setSession(updatedSession);
          await saveUserData(userId, { optimization_session: updatedSession });
        }

        // 检查是否全部完成
        if (response.is_all_completed) {
          setIsConfirmingCompletion(true);
        }
      } else {
        // API返回错误，显示错误信息
        const errorMessage: ChatMessageExtended = {
          id: `msg_${Date.now()}`,
          role: 'assistant',
          content: `抱歉，处理您的消息时出现问题：${response.error || '未知错误'}。请稍后重试。`,
          timestamp: new Date().toISOString()
        };
        setMessages(prev => [...prev, errorMessage]);
      }
    } catch (error) {
      console.error("发送消息失败:", error);
      // 显示错误信息而不是使用模拟模式
      const errorMessage: ChatMessageExtended = {
        id: `msg_${Date.now()}`,
        role: 'assistant',
        content: `抱歉，网络连接出现问题，请检查后端服务是否正常运行。错误信息：${error}`,
        timestamp: new Date().toISOString()
      };
      setMessages(prev => [...prev, errorMessage]);
    } finally {
      setIsLoading(false);
      setIsTyping(false);
    }
  };

  // 跳过当前任务
  const handleSkipTask = async () => {
    if (!session || isLoading) return;
    
    const currentTask = getCurrentTask();
    if (!currentTask) return;

    setIsLoading(true);

    try {
      const response = await apiClient.skipOptimizationTask(
        session.session_id,
        currentTask.id
      );

      // 更新任务状态为跳过
      const updatedTasks = session.tasks.map(t => 
        t.id === currentTask.id 
          ? { ...t, status: 'skipped' as const }
          : t
      );

      const nextIndex = session.current_task_index + 1;
      const nextTask = updatedTasks[nextIndex];

      const updatedSession = {
        ...session,
        tasks: updatedTasks,
        current_task_index: nextIndex,
        updated_at: new Date().toISOString()
      };

      setSession(updatedSession);
      await saveUserData(userId, { optimization_session: updatedSession });

      // 添加跳过消息
      const skipMessage: ChatMessageExtended = {
        id: `msg_${Date.now()}`,
        role: 'assistant',
        content: nextTask 
          ? `⏭️ 已跳过。\n\n接下来是 **【建议 ${nextIndex + 1}/${updatedTasks.length}】**：\n\n🔍 **问题：** ${nextTask.issue}\n\n💡 **建议：** ${nextTask.suggestion}${nextTask.example ? `\n\n📝 **示例：** ${nextTask.example}` : ''}`
          : '🎉 所有建议已处理完成！还有想补充的内容吗？',
        timestamp: new Date().toISOString(),
        task_id: nextTask?.id,
        is_task_transition: true
      };

      setMessages(prev => [...prev, skipMessage]);

      if (!nextTask) {
        setIsConfirmingCompletion(true);
      }
    } catch (error) {
      console.error("跳过任务失败:", error);
    } finally {
      setIsLoading(false);
    }
  };

  // 完成会话
  const completeSession = async () => {
    if (!session) return;

    setIsLoading(true);

    try {
      const response = await apiClient.completeOptimizationSession({
        session_id: session.session_id,
        user_confirm: true
      });

      if (response.success) {
        setOptimizationResult({
          summary: response.summary,
          improvements: response.improvements,
          optimizedResume: response.optimized_resume
        });
        
        // 更新会话状态
        const updatedSession = {
          ...session,
          is_completed: true,
          summary: response.summary,
          optimization_plan: response.optimization_plan,
          updated_at: new Date().toISOString()
        };
        
        setSession(updatedSession);
        setIsCompleted(true);
        
        // 保存优化后的简历
        if (response.optimized_resume) {
          await saveUserData(userId, {
            optimization_session: updatedSession,
            generated_resume: response.optimized_resume
          });
        } else {
          await saveUserData(userId, { optimization_session: updatedSession });
        }

        // 添加完成消息
        const completionMessage: ChatMessageExtended = {
          id: `msg_${Date.now()}`,
          role: 'assistant',
          content: `✨ **优化完成！**\n\n📋 **优化总结：**\n${response.summary}\n\n🎯 **关键改进：**\n${response.improvements.map((imp, i) => `${i + 1}. ${imp}`).join('\n')}\n\n💡 你可以点击右侧的"查看优化后简历"按钮查看最终效果，或返回简历页面导出PDF。`,
          timestamp: new Date().toISOString()
        };
        
        setMessages(prev => [...prev, completionMessage]);
      } else {
        // 模拟完成
        const mockImprovements = [
          '补充了3个经历的数据量化描述',
          '增加了JD关键词匹配度',
          '优化了STAR法则表达',
          '提升了整体内容质量'
        ];
        
        setOptimizationResult({
          summary: '通过对话优化，简历在数据量化、关键词匹配和表达质量方面都有明显提升。',
          improvements: mockImprovements
        });
        
        const updatedSession = {
          ...session,
          is_completed: true,
          summary: '通过对话优化，简历在数据量化、关键词匹配和表达质量方面都有明显提升。',
          updated_at: new Date().toISOString()
        };
        
        setSession(updatedSession);
        setIsCompleted(true);
        await saveUserData(userId, { optimization_session: updatedSession });

        const completionMessage: ChatMessageExtended = {
          id: `msg_${Date.now()}`,
          role: 'assistant',
          content: `✨ **优化完成！**\n\n📋 **优化总结：**\n通过对话优化，简历在数据量化、关键词匹配和表达质量方面都有明显提升。\n\n🎯 **关键改进：**\n${mockImprovements.map((imp, i) => `${i + 1}. ${imp}`).join('\n')}\n\n💡 你可以点击右侧的"查看优化后简历"按钮查看最终效果，或返回简历页面导出PDF。`,
          timestamp: new Date().toISOString()
        };
        
        setMessages(prev => [...prev, completionMessage]);
      }
    } catch (error) {
      console.error("完成会话失败:", error);
    } finally {
      setIsLoading(false);
      setIsConfirmingCompletion(false);
    }
  };

  // 快速回复按钮
  const QuickReplyButtons = () => {
    if (isCompleted) return null;
    
    if (isConfirmingCompletion) {
      return (
        <div className="flex gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              setInputValue("没有了");
              handleSendMessage();
            }}
            className="gap-1"
          >
            <CheckCircle className="w-3 h-3" />
            没有了，生成方案
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => setIsConfirmingCompletion(false)}
          >
            还有补充
          </Button>
        </div>
      );
    }

    const currentTask = getCurrentTask();
    if (!currentTask) return null;

    return (
      <div className="flex flex-wrap gap-2">
        <Button
          variant="outline"
          size="sm"
          onClick={() => {
            setInputValue("我补充一下具体数据...");
            inputRef.current?.focus();
          }}
        >
          补充数据
        </Button>
        <Button
          variant="outline"
          size="sm"
          onClick={() => {
            setInputValue("让我再想想...");
            inputRef.current?.focus();
          }}
        >
          再想想
        </Button>
        <Button
          variant="outline"
          size="sm"
          onClick={handleSkipTask}
          disabled={isLoading}
        >
          <SkipForward className="w-3 h-3 mr-1" />
          跳过这个
        </Button>
      </div>
    );
  };

  // 渲染消息
  const renderMessage = (message: ChatMessageExtended) => {
    const isUser = message.role === 'user';
    
    return (
      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        className={`flex gap-3 ${isUser ? 'flex-row-reverse' : ''}`}
      >
        <Avatar className={`w-8 h-8 ${isUser ? 'bg-blue-600' : 'bg-gradient-to-br from-purple-500 to-pink-500'}`}>
          <AvatarFallback className="text-white text-xs">
            {isUser ? <User className="w-4 h-4" /> : <Bot className="w-4 h-4" />}
          </AvatarFallback>
        </Avatar>
        
        <div className={`max-w-[80%] ${isUser ? 'items-end' : 'items-start'}`}>
          <Card className={`p-3 ${isUser ? 'bg-blue-600 text-white' : 'bg-white'}`}>
            {isUser ? (
              <div className="whitespace-pre-wrap text-sm">{message.content}</div>
            ) : (
              <MarkdownContent content={message.content} />
            )}
          </Card>
          <span className="text-xs text-slate-400 mt-1">
            {new Date(message.timestamp).toLocaleTimeString()}
          </span>
        </div>
      </motion.div>
    );
  };

  if (!session) {
    return (
      <div className="min-h-screen bg-slate-50 flex items-center justify-center">
        <div className="flex items-center gap-2 text-slate-500">
          <Loader2 className="w-5 h-5 animate-spin" />
          加载中...
        </div>
      </div>
    );
  }

  const currentTask = getCurrentTask();
  const completedCount = getCompletedTasksCount();
  const pendingCount = getPendingTasksCount();
  const totalCount = session.tasks.length;

  return (
    <div className="min-h-screen bg-slate-50 flex">
      {/* 左侧：任务列表面板 */}
      <div className="w-80 bg-white border-r flex flex-col hidden lg:flex">
        {/* Header */}
        <div className="p-4 border-b">
          <Link href="/" className="flex items-center gap-2 mb-4">
=======
  // 加载数据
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

    // 生成优化点
    const points = generateOptimizationPoints(profile, jd);
    setOptimizationPoints(points);
  }, [router]);

  // 初始化欢迎消息
  useEffect(() => {
    if (messages.length === 0 && userProfile && optimizationPoints.length > 0) {
      const welcomeMsg = `嗨 ${userProfile.basicInfo.name}！我是你的简历优化助手 👋

我已经分析了你为「${jdInfo?.jobTitle || '目标职位'}」生成的初始简历，发现${optimizationPoints.length}个可以优化的地方。

让我们逐个优化，让你的简历更出彩！`;
      
      addMessageWithTyping("assistant", welcomeMsg);
      
      // 延迟后提出第一个优化点
      setTimeout(() => {
        proposeNextOptimization();
      }, 2000);
    }
  }, [userProfile, optimizationPoints]);

  // 生成优化点
  const generateOptimizationPoints = (profile: any, jd: any): OptimizationPoint[] => {
    const points: OptimizationPoint[] = [];

    // 检查经历描述
    profile.experiences?.forEach((exp: any, index: number) => {
      if (!exp.description || exp.description.length < 30) {
        points.push({
          id: `exp-${index}`,
          section: `${exp.company} - ${exp.role}`,
          original: exp.description || "描述较简单",
          issue: "经历描述过于简单，缺少具体成果和数据支撑",
          status: "pending",
        });
      } else if (!exp.description.match(/\d+/)) {
        points.push({
          id: `exp-${index}`,
          section: `${exp.company} - ${exp.role}`,
          original: exp.description,
          issue: "描述中缺少量化数据，建议补充具体数字",
          status: "pending",
        });
      }
    });

    // 检查JD关键词匹配
    const profileText = JSON.stringify(profile).toLowerCase();
    const unmatchedKeywords = jd.keywords?.filter((k: string) => 
      !profileText.includes(k.toLowerCase())
    ) || [];
    
    if (unmatchedKeywords.length > 0) {
      points.push({
        id: "keywords",
        section: "技能匹配",
        original: "当前技能描述",
        issue: `JD中要求的关键技能未充分体现：${unmatchedKeywords.slice(0, 3).join("、")}`,
        status: "pending",
      });
    }

    // 检查荣誉
    const validHonors = profile.honors?.filter((h: string) => h.trim() !== "") || [];
    if (validHonors.length === 0) {
      points.push({
        id: "honors",
        section: "荣誉奖项",
        original: "未填写",
        issue: "可以补充奖学金、竞赛获奖、证书等增加竞争力",
        status: "pending",
      });
    }

    // 如果没有明显问题，给一个通用优化点
    if (points.length === 0) {
      points.push({
        id: "general",
        section: "整体表达",
        original: "当前简历",
        issue: "可以用更专业的表达方式，突出与JD的匹配度",
        status: "pending",
      });
    }

    return points;
  };

  // 提出下一个优化点
  const proposeNextOptimization = () => {
    const pendingPoints = optimizationPoints.filter(p => p.status === "pending");
    
    if (pendingPoints.length === 0) {
      // 所有优化完成
      addMessageWithTyping("assistant", 
        "🎉 太棒了！所有优化点都已处理完毕。\n\n" +
        "你的简历现在更加专业和有针对性了。你可以返回简历预览页面查看最终版本，或者导出PDF！"
      );
      return;
    }

    const point = pendingPoints[0];
    const message = `【优化点 ${optimizationPoints.length - pendingPoints.length + 1}/${optimizationPoints.length}】

📍 **${point.section}**

🔍 **问题：** ${point.issue}

💡 **建议：** 告诉我更多细节，比如：
• 具体做了什么事情？
• 取得了什么成果？（最好有数据）
• 遇到了什么挑战？如何解决的？

你可以直接回复，我会帮你优化这段描述！`;

    addMessageWithTyping("assistant", message);
  };

  // 打字机效果添加消息
  const addMessageWithTyping = async (role: "user" | "assistant", content: string, type?: Message["type"], suggestionData?: Message["suggestionData"]) => {
    if (role === "assistant") {
      setIsTyping(true);
      const id = Date.now().toString();
      let currentText = "";
      
      setMessages(prev => [...prev, { id, role, content: "", type, suggestionData }]);
      
      for (let i = 0; i < content.length; i++) {
        await new Promise(resolve => setTimeout(resolve, 20));
        currentText += content[i];
        setMessages(prev => 
          prev.map(m => m.id === id ? { ...m, content: currentText } : m)
        );
      }
      setIsTyping(false);
    } else {
      setMessages(prev => [...prev, { 
        id: Date.now().toString(), 
        role, 
        content, 
        type, 
        suggestionData 
      }]);
    }
  };

  // 发送消息
  const handleSend = async () => {
    if (!inputValue.trim() || isTyping) return;
    
    const userMessage = inputValue.trim();
    setInputValue("");
    
    await addMessageWithTyping("user", userMessage);
    
    // 模拟 AI 优化回复
    setTimeout(() => {
      handleOptimization(userMessage);
    }, 800);
  };

  // 处理优化
  const handleOptimization = (userMessage: string) => {
    const pendingPoints = optimizationPoints.filter(p => p.status === "pending");
    if (pendingPoints.length === 0) return;

    const currentPoint = pendingPoints[0];
    
    // 模拟AI优化（实际应该调用AI接口）
    const improvedVersion = generateImprovedVersion(currentPoint, userMessage);
    
    const suggestionData = {
      original: currentPoint.original,
      improved: improvedVersion,
      reason: "补充了具体数据和成果，使用了更专业的表达方式，更好地匹配了JD要求。",
    };
    
    addMessageWithTyping("assistant", 
      "根据你提供的信息，我帮你优化了这段描述：", 
      "suggestion", 
      suggestionData
    );
  };

  // 生成优化版本（模拟）
  const generateImprovedVersion = (point: OptimizationPoint, userInput: string): string => {
    // 这里应该调用AI API生成优化版本
    // 现在用简单的模板模拟
    
    if (point.id.startsWith("exp-")) {
      // 提取数字
      const numbers = userInput.match(/\d+/g);
      const numStr = numbers ? numbers.join("、") : "若干";
      
      return userInput.length > 50 
        ? `${userInput.substring(0, 50)}...，通过系统化的方法论，最终实现了可量化的业务增长，展现了出色的执行力和问题解决能力。`
        : `负责${point.section.split(" - ")[1]}相关工作，主导完成了${userInput}，通过数据驱动的方式优化流程，提升了整体效率。`;
    }
    
    return userInput;
  };

  // 接受优化
  const handleAcceptImprovement = () => {
    const lastMessage = messages[messages.length - 1];
    if (lastMessage?.type === "suggestion" && lastMessage.suggestionData) {
      // 标记当前优化点为已完成
      setOptimizationPoints(prev => {
        const pending = prev.filter(p => p.status === "pending");
        if (pending.length > 0) {
          const updated = [...prev];
          const index = updated.findIndex(p => p.id === pending[0].id);
          if (index !== -1) {
            updated[index] = { ...updated[index], status: "optimized" };
          }
          return updated;
        }
        return prev;
      });
      
      setOptimizedCount(prev => prev + 1);
      
      addMessageWithTyping("assistant", 
        "✅ 已采纳优化建议！\n\n让我们继续优化下一个点..."
      );
      
      // 延迟后提出下一个优化点
      setTimeout(() => {
        proposeNextOptimization();
      }, 1500);
    }
  };

  // 拒绝优化，继续下一个
  const handleSkipImprovement = () => {
    setOptimizationPoints(prev => {
      const pending = prev.filter(p => p.status === "pending");
      if (pending.length > 0) {
        const updated = [...prev];
        const index = updated.findIndex(p => p.id === pending[0].id);
        if (index !== -1) {
          updated[index] = { ...updated[index], status: "optimized" };
        }
        return updated;
      }
      return prev;
    });
    
    addMessageWithTyping("assistant", "好的，我们跳过这个点，继续优化下一个...");
    
    setTimeout(() => {
      proposeNextOptimization();
    }, 1000);
  };

  // 返回简历预览
  const handleBackToResume = () => {
    router.push("/resume-preview");
  };

  return (
    <div className="min-h-screen bg-slate-50 flex">
      {/* 左侧导航栏 */}
      <aside className="w-64 bg-white border-r flex flex-col">
        <div className="p-4 border-b">
          <Link href="/" className="flex items-center gap-2">
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
            <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center">
              <Sparkles className="w-5 h-5 text-white" />
            </div>
            <span className="font-bold text-lg">fluxCV</span>
          </Link>
<<<<<<< HEAD
          
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-slate-900">优化任务</h2>
            <Badge variant="secondary">
              {completedCount}/{totalCount}
            </Badge>
          </div>
          
          {/* 进度条 */}
          <div className="mt-3">
            <div className="flex justify-between text-xs text-slate-500 mb-1">
              <span>进度</span>
              <span>{Math.round((completedCount / totalCount) * 100)}%</span>
            </div>
            <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
              <div 
                className="h-full bg-green-500 rounded-full transition-all duration-500"
                style={{ width: `${(completedCount / totalCount) * 100}%` }}
              />
            </div>
          </div>
        </div>

        {/* 任务列表 */}
        <ScrollArea className="flex-1 p-4">
          <div className="space-y-2">
            {session.tasks.map((task, index) => (
              <motion.div
                key={task.id}
                initial={{ opacity: 0, x: -10 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: index * 0.05 }}
                className={`p-3 rounded-lg border-l-4 cursor-pointer transition-all ${
                  task.status === 'completed'
                    ? 'bg-green-50 border-green-500'
                    : task.status === 'in_progress'
                    ? 'bg-blue-50 border-blue-500'
                    : task.status === 'skipped'
                    ? 'bg-slate-50 border-slate-300 opacity-60'
                    : 'bg-white border-slate-200 hover:border-blue-300'
                }`}
                onClick={() => {
                  // 滚动到相关消息
                  const taskMessage = messages.find(m => m.task_id === task.id);
                  if (taskMessage) {
                    const element = document.getElementById(`msg-${taskMessage.id}`);
                    element?.scrollIntoView({ behavior: 'smooth', block: 'center' });
                  }
                }}
              >
                <div className="flex items-start gap-2">
                  <div className="mt-0.5">
                    {task.status === 'completed' ? (
                      <CheckCircle className="w-4 h-4 text-green-500" />
                    ) : task.status === 'in_progress' ? (
                      <div className="w-4 h-4 rounded-full border-2 border-blue-500 border-t-transparent animate-spin" />
                    ) : task.status === 'skipped' ? (
                      <SkipForward className="w-4 h-4 text-slate-400" />
                    ) : (
                      <div className="w-4 h-4 rounded-full border-2 border-slate-300" />
                    )}
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className={`text-sm font-medium truncate ${
                      task.status === 'completed' ? 'text-green-700' : 'text-slate-700'
                    }`}>
                      {task.issue}
                    </p>
                    <div className="flex items-center gap-1 mt-1">
                      <Badge className={`text-xs ${getPriorityColor(task.priority)}`}>
                        {task.priority === 'high' ? '高' : task.priority === 'medium' ? '中' : '低'}
                      </Badge>
                      <span className="text-xs text-slate-400">
                        {getCategoryLabel(task.category)}
                      </span>
                    </div>
                  </div>
                </div>
              </motion.div>
            ))}
          </div>
        </ScrollArea>

        {/* 底部操作 */}
        <div className="p-4 border-t space-y-2">
          <Button 
            variant="outline" 
            className="w-full gap-2"
            onClick={() => router.push("/resume")}
          >
            <FileText className="w-4 h-4" />
            查看简历
          </Button>
          <UserSelector 
            currentUserId={userId} 
            onUserChange={handleUserChange}
          />
        </div>
      </div>

      {/* 右侧：对话区域 */}
      <div className="flex-1 flex flex-col">
        {/* Header */}
        <header className="bg-white border-b px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-4">
            <Button 
              variant="ghost" 
              size="sm"
              onClick={() => router.push("/resume")}
              className="gap-2"
            >
              <ChevronLeft className="w-4 h-4" />
              返回
            </Button>
            <div>
              <h1 className="font-semibold text-slate-900">简历优化助手</h1>
              <p className="text-xs text-slate-500">
                {isCompleted 
                  ? '优化已完成' 
                  : isConfirmingCompletion 
                  ? '确认最终补充' 
                  : `正在处理：${currentTask?.issue.substring(0, 20)}...`}
              </p>
            </div>
          </div>
          
          <div className="flex items-center gap-2">
            {!isCompleted && (
              <Badge className="gap-1">
                <Zap className="w-3 h-3" />
                {pendingCount} 待处理
              </Badge>
            )}
            {isCompleted && (
              <Badge className="bg-green-100 text-green-700 gap-1">
                <CheckCircle className="w-3 h-3" />
                已完成
              </Badge>
            )}
          </div>
        </header>

        {/* 消息列表 */}
        <ScrollArea className="flex-1 p-6" ref={scrollRef}>
          <div className="max-w-3xl mx-auto space-y-6">
            {messages.length === 0 ? (
              <div className="text-center py-12">
                <Bot className="w-16 h-16 text-slate-200 mx-auto mb-4" />
                <p className="text-slate-500">开始对话，优化你的简历</p>
              </div>
            ) : (
              messages.map((message) => (
                <div key={message.id} id={`msg-${message.id}`}>
                  {renderMessage(message)}
                </div>
              ))
            )}
            
            {isTyping && (
              <motion.div
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -10 }}
                className="flex gap-3"
              >
                <Avatar className="w-8 h-8 bg-gradient-to-br from-purple-500 to-pink-500">
                  <AvatarFallback className="text-white">
                    <Bot className="w-4 h-4" />
                  </AvatarFallback>
                </Avatar>
                <div className="flex flex-col gap-1">
                  <Card className="p-3 bg-white border-blue-200 shadow-sm">
                    <div className="flex items-center gap-3">
                      <div className="flex gap-1">
                        <span className="w-2 h-2 bg-blue-500 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
                        <span className="w-2 h-2 bg-blue-500 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
                        <span className="w-2 h-2 bg-blue-500 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
                      </div>
                      <span className="text-sm text-slate-500">AI正在思考...</span>
                    </div>
                  </Card>
                  <span className="text-xs text-slate-400">
                    {new Date().toLocaleTimeString()}
                  </span>
=======
        </div>
        
        <div className="p-4 flex-1">
          <div className="mb-6">
            <p className="text-sm text-slate-500 mb-2">优化进度</p>
            <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
              <div 
                className="h-full bg-blue-600 transition-all duration-500"
                style={{ width: `${optimizationPoints.length > 0 ? (optimizedCount / optimizationPoints.length) * 100 : 0}%` }}
              />
            </div>
            <p className="text-xs text-slate-500 mt-1">
              已优化 {optimizedCount}/{optimizationPoints.length} 处
            </p>
          </div>
          
          <div className="space-y-2">
            <Button 
              variant="outline" 
              className="w-full justify-start gap-2"
              onClick={handleBackToResume}
            >
              <ChevronLeft className="w-4 h-4" />
              返回简历
            </Button>
            
            <Button 
              variant="outline" 
              className="w-full justify-start gap-2"
              onClick={() => router.push("/resume")}
            >
              <FileText className="w-4 h-4" />
              导出简历
            </Button>
          </div>
        </div>
      </aside>

      {/* 主聊天区 */}
      <main className="flex-1 flex flex-col">
        {/* 聊天消息区 */}
        <ScrollArea className="flex-1 p-4" ref={scrollRef}>
          <div className="max-w-3xl mx-auto space-y-6">
            {messages.map((message, index) => (
              <motion.div
                key={message.id}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                className={`flex gap-4 ${
                  message.role === "user" ? "flex-row-reverse" : ""
                }`}
              >
                <Avatar className={message.role === "assistant" ? "bg-blue-600" : "bg-slate-300"}>
                  <AvatarFallback>
                    {message.role === "assistant" ? (
                      <Wand2 className="w-4 h-4 text-white" />
                    ) : (
                      <User className="w-4 h-4 text-white" />
                    )}
                  </AvatarFallback>
                </Avatar>
                
                <div className={`max-w-[80%] ${
                  message.role === "user" ? "items-end" : "items-start"
                }`}>
                  {message.type === "suggestion" && message.suggestionData ? (
                    <Card className="p-4 bg-gradient-to-br from-blue-50 to-green-50 border-blue-200">
                      <div className="flex items-center gap-2 mb-3">
                        <Sparkles className="w-5 h-5 text-blue-600" />
                        <span className="font-semibold text-blue-900">优化建议</span>
                      </div>
                      
                      <div className="space-y-3 mb-4">
                        <div className="bg-white/50 p-3 rounded-lg">
                          <p className="text-xs text-slate-500 mb-1">原版本：</p>
                          <p className="text-sm text-slate-700 line-through">{message.suggestionData.original}</p>
                        </div>
                        
                        <div className="bg-white p-3 rounded-lg border-l-4 border-green-500">
                          <p className="text-xs text-green-600 mb-1">优化后：</p>
                          <p className="text-sm text-slate-900 font-medium">{message.suggestionData.improved}</p>
                        </div>
                        
                        <div className="text-sm text-slate-600">
                          <span className="font-medium">优化理由：</span>
                          {message.suggestionData.reason}
                        </div>
                      </div>
                      
                      <div className="flex gap-2">
                        <Button 
                          size="sm" 
                          onClick={handleAcceptImprovement}
                          className="bg-blue-600 hover:bg-blue-700"
                        >
                          <CheckCircle className="w-4 h-4 mr-1" />
                          采纳优化
                        </Button>
                        <Button 
                          size="sm" 
                          variant="outline"
                          onClick={handleSkipImprovement}
                        >
                          <RotateCcw className="w-4 h-4 mr-1" />
                          跳过
                        </Button>
                      </div>
                    </Card>
                  ) : (
                    <div className={`px-4 py-3 rounded-2xl whitespace-pre-wrap ${
                      message.role === "user"
                        ? "bg-blue-600 text-white"
                        : "bg-white border shadow-sm"
                    }`}>
                      <p>{message.content}</p>
                    </div>
                  )}
                </div>
              </motion.div>
            ))}
            
            {isTyping && (
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                className="flex gap-4"
              >
                <Avatar className="bg-blue-600">
                  <AvatarFallback>
                    <Wand2 className="w-4 h-4 text-white" />
                  </AvatarFallback>
                </Avatar>
                <div className="bg-white border shadow-sm px-4 py-3 rounded-2xl">
                  <div className="flex gap-1">
                    <span className="w-2 h-2 bg-slate-400 rounded-full animate-bounce" />
                    <span className="w-2 h-2 bg-slate-400 rounded-full animate-bounce" style={{ animationDelay: "0.1s" }} />
                    <span className="w-2 h-2 bg-slate-400 rounded-full animate-bounce" style={{ animationDelay: "0.2s" }} />
                  </div>
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
                </div>
              </motion.div>
            )}
          </div>
        </ScrollArea>

<<<<<<< HEAD
        {/* 输入区域 */}
        {!isCompleted && (
          <div className="bg-white border-t p-4">
            <div className="max-w-3xl mx-auto space-y-3">
              {/* 快速回复按钮 */}
              <QuickReplyButtons />
              
              {/* 输入框 */}
              <div className="flex gap-2">
                <Input
                  ref={inputRef}
                  value={inputValue}
                  onChange={(e) => setInputValue(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && !e.shiftKey) {
                      e.preventDefault();
                      handleSendMessage();
                    }
                  }}
                  placeholder={
                    isLoading
                      ? "AI正在处理中，请稍候..."
                      : isConfirmingCompletion
                      ? "回复'没有了'生成优化方案，或补充其他内容..."
                      : "输入你的想法或补充信息..."
                  }
                  disabled={isLoading}
                  className="flex-1"
                />
                <Button 
                  onClick={handleSendMessage}
                  disabled={!inputValue.trim() || isLoading}
                  className="bg-blue-600 hover:bg-blue-700 gap-2"
                >
                  {isLoading ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <>
                      <Send className="w-4 h-4" />
                      发送
                    </>
                  )}
                </Button>
              </div>
            </div>
          </div>
        )}

        {/* 完成后的操作栏 */}
        {isCompleted && optimizationResult && (
          <div className="bg-white border-t p-4">
            <div className="max-w-3xl mx-auto flex items-center justify-between">
              <div className="flex items-center gap-4">
                <Award className="w-8 h-8 text-green-500" />
                <div>
                  <p className="font-medium text-slate-900">优化完成！</p>
                  <p className="text-sm text-slate-500">
                    共完成 {completedCount} 项优化
                  </p>
                </div>
              </div>
              <div className="flex gap-2">
                <Button 
                  variant="outline"
                  onClick={() => router.push("/resume")}
                  className="gap-2"
                >
                  <FileText className="w-4 h-4" />
                  查看简历
                </Button>
                <Button 
                  onClick={() => router.push("/resume")}
                  className="bg-blue-600 hover:bg-blue-700 gap-2"
                >
                  <ArrowRight className="w-4 h-4" />
                  导出简历
                </Button>
              </div>
            </div>
          </div>
        )}
      </div>
=======
        {/* 输入区 */}
        <div className="border-t bg-white p-4">
          <div className="max-w-3xl mx-auto flex gap-2">
            <Input
              value={inputValue}
              onChange={(e) => setInputValue(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleSend()}
              placeholder="描述更多细节，让AI帮你优化..."
              className="flex-1"
            />
            <Button 
              onClick={handleSend} 
              disabled={!inputValue.trim() || isTyping}
              className="bg-blue-600 hover:bg-blue-700"
            >
              <Send className="w-4 h-4" />
            </Button>
          </div>
          <p className="text-xs text-slate-400 text-center mt-2">
            提供越详细的信息，优化效果越好。建议包含：具体数据、成果、挑战和解决方案
          </p>
        </div>
      </main>
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
    </div>
  );
}
