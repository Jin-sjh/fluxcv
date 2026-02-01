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

  // 自动滚动到底部
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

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
            <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center">
              <Sparkles className="w-5 h-5 text-white" />
            </div>
            <span className="font-bold text-lg">fluxCV</span>
          </Link>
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
                </div>
              </motion.div>
            )}
          </div>
        </ScrollArea>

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
    </div>
  );
}
