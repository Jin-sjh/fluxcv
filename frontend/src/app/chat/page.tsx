"use client";

import { useState, useRef, useEffect } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Separator } from "@/components/ui/separator";
import { Send, Sparkles, User, Briefcase, Code, Palette, CheckCircle, RotateCcw, Database } from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import Link from "next/link";

// 消息类型
interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  type?: "text" | "star_card" | "suggestion";
  starData?: {
    situation: string;
    task: string;
    action: string;
    result: string;
    tags: string[];
  };
}

// 岗位类型
const JOB_TYPES = [
  { id: "pm", name: "产品经理", icon: Briefcase, desc: "严谨但亲和的产品 Lead" },
  { id: "operation", name: "运营", icon: Palette, desc: "活泼有网感的运营总监" },
  { id: "dev", name: "前端开发", icon: Code, desc: "技术范儿的技术 Lead" },
];

// 模拟 AI 回复
const MOCK_AI_RESPONSES: Record<string, string[]> = {
  welcome: [
    "嗨！我是你的互联网大厂老友 👋 咱们先聊聊你想投什么岗位？",
    "别紧张，就像朋友聊天一样～我想了解你的经历，帮你挖掘亮点！",
  ],
  pm: [
    "产品经理啊，不错！这个岗位很看重逻辑思维和用户洞察。来，先说说你最近做过最有成就感的一件事？",
    "产品岗讲究的是发现问题、解决问题的能力。你有没有遇到过什么痛点，然后想办法解决的经历？",
  ],
  operation: [
    "运营岗好啊，能锻炼人！运营最看重执行力和数据敏感度。来，跟我说说你组织过什么活动？",
    "运营就是要会搞事情 😄 你有没有做过拉新、促活、或者内容相关的事情？",
  ],
  dev: [
    "前端开发，技术流！来，说说你最近做过什么项目？有没有遇到什么技术难点？",
    "前端现在变化快，持续学习很重要。你有没有为了做一个功能，现学现卖的经历？",
  ],
  followup: [
    "展开说说？这点特重要！",
    "哈哈，然后呢？",
    "有点意思！具体是怎么做的？",
    "最后结果怎么样？有数据吗？",
  ],
  star_summary: [
    "卧槽，这段经历其实特牛！我帮你润色了一下，你看看是不是瞬间高大上了？",
    "这不就有了吗！来，看看我帮你总结的：",
  ],
};

export default function ChatPage() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [inputValue, setInputValue] = useState("");
  const [selectedJob, setSelectedJob] = useState<string | null>(null);
  const [showJobSelector, setShowJobSelector] = useState(true);
  const [isTyping, setIsTyping] = useState(false);
  const [extractedStars, setExtractedStars] = useState<Message["starData"][]>([]);
  const [showStarDialog, setShowStarDialog] = useState(false);
  const [currentStar, setCurrentStar] = useState<Message["starData"] | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);

  // 自动滚动到底部
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

  // 初始化欢迎消息
  useEffect(() => {
    if (messages.length === 0) {
      addMessageWithTyping("assistant", MOCK_AI_RESPONSES.welcome[0]);
    }
  }, []);

  // 打字机效果添加消息
  const addMessageWithTyping = async (role: "user" | "assistant", content: string, type?: Message["type"], starData?: Message["starData"]) => {
    if (role === "assistant") {
      setIsTyping(true);
      const id = Date.now().toString();
      let currentText = "";
      
      setMessages(prev => [...prev, { id, role, content: "", type, starData }]);
      
      for (let i = 0; i < content.length; i++) {
        await new Promise(resolve => setTimeout(resolve, 30));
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
        starData 
      }]);
    }
  };

  // 选择岗位
  const handleSelectJob = (jobId: string) => {
    setSelectedJob(jobId);
    setShowJobSelector(false);
    
    const job = JOB_TYPES.find(j => j.id === jobId);
    addMessageWithTyping("user", `我想投${job?.name}岗位`);
    
    setTimeout(() => {
      const responses = MOCK_AI_RESPONSES[jobId as keyof typeof MOCK_AI_RESPONSES] as string[];
      const randomResponse = responses[Math.floor(Math.random() * responses.length)];
      addMessageWithTyping("assistant", randomResponse);
    }, 500);
  };

  // 发送消息
  const handleSend = async () => {
    if (!inputValue.trim() || isTyping) return;
    
    const userMessage = inputValue.trim();
    setInputValue("");
    
    await addMessageWithTyping("user", userMessage);
    
    // 模拟 AI 回复逻辑
    setTimeout(() => {
      const randomFollowup = MOCK_AI_RESPONSES.followup[Math.floor(Math.random() * MOCK_AI_RESPONSES.followup.length)];
      
      // 随机生成 STAR 卡片（模拟 AI 提取到足够信息后）
      if (Math.random() > 0.7 && userMessage.length > 20) {
        const starData = {
          situation: "负责校园社团招新工作",
          task: "需要在两周内招募50名新成员",
          action: "设计线上线下联动方案，制作宣传物料，组织3场宣讲会",
          result: "最终招募68人，超额完成36%，社团活跃度提升40%",
          tags: ["活动策划", "团队协作", "执行力"],
        };
        
        const summaryText = MOCK_AI_RESPONSES.star_summary[0];
        addMessageWithTyping("assistant", summaryText, "text");
        
        setTimeout(() => {
          addMessageWithTyping("assistant", "", "star_card", starData);
        }, 1500);
      } else {
        addMessageWithTyping("assistant", randomFollowup);
      }
    }, 800);
  };

  // 保存 STAR 到仓库
  const handleSaveStar = (starData: Message["starData"]) => {
    if (starData) {
      setExtractedStars(prev => [...prev, starData]);
      setCurrentStar(starData);
      setShowStarDialog(true);
      
      // 添加确认消息
      addMessageWithTyping("assistant", "太棒了！这段经历已存入你的元数据仓库 ✨ 咱们继续聊聊别的经历？");
    }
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
            <p className="text-sm text-slate-500 mb-2">挖掘进度</p>
            <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
              <div 
                className="h-full bg-blue-600 transition-all duration-500"
                style={{ width: `${Math.min((extractedStars.length / 5) * 100, 100)}%` }}
              />
            </div>
            <p className="text-xs text-slate-500 mt-1">
              已挖掘 {extractedStars.length}/5 个亮点
            </p>
          </div>
          
          <Link href="/warehouse">
            <Button variant="outline" className="w-full justify-start gap-2">
              <Database className="w-4 h-4" />
              我的仓库
              {extractedStars.length > 0 && (
                <Badge variant="secondary" className="ml-auto">
                  {extractedStars.length}
                </Badge>
              )}
            </Button>
          </Link>
        </div>
      </aside>

      {/* 主聊天区 */}
      <main className="flex-1 flex flex-col">
        {/* 岗位选择弹窗 */}
        <AnimatePresence>
          {showJobSelector && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="absolute inset-0 bg-black/50 z-50 flex items-center justify-center"
            >
              <motion.div
                initial={{ scale: 0.9, opacity: 0 }}
                animate={{ scale: 1, opacity: 1 }}
                className="bg-white rounded-2xl p-8 max-w-lg w-full mx-4"
              >
                <h2 className="text-2xl font-bold text-center mb-2">你想投什么岗位？</h2>
                <p className="text-slate-500 text-center mb-6">AI 会根据岗位调整面试官人设</p>
                <div className="space-y-3">
                  {JOB_TYPES.map((job) => (
                    <button
                      key={job.id}
                      onClick={() => handleSelectJob(job.id)}
                      className="w-full p-4 border rounded-xl hover:border-blue-500 hover:bg-blue-50 transition-all text-left flex items-center gap-4"
                    >
                      <div className="w-12 h-12 bg-blue-100 rounded-xl flex items-center justify-center">
                        <job.icon className="w-6 h-6 text-blue-600" />
                      </div>
                      <div>
                        <h3 className="font-semibold">{job.name}</h3>
                        <p className="text-sm text-slate-500">{job.desc}</p>
                      </div>
                    </button>
                  ))}
                </div>
              </motion.div>
            </motion.div>
          )}
        </AnimatePresence>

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
                      <Sparkles className="w-4 h-4 text-white" />
                    ) : (
                      <User className="w-4 h-4 text-white" />
                    )}
                  </AvatarFallback>
                </Avatar>
                
                <div className={`max-w-[80%] ${
                  message.role === "user" ? "items-end" : "items-start"
                }`}>
                  {message.type === "star_card" && message.starData ? (
                    <Card className="p-4 bg-gradient-to-br from-blue-50 to-orange-50 border-blue-200">
                      <div className="flex items-center gap-2 mb-3">
                        <Sparkles className="w-5 h-5 text-orange-500" />
                        <span className="font-semibold text-blue-900">挖掘成功！</span>
                      </div>
                      <div className="flex flex-wrap gap-2 mb-3">
                        {message.starData.tags.map((tag) => (
                          <Badge key={tag} variant="secondary" className="bg-blue-100 text-blue-700">
                            #{tag}
                          </Badge>
                        ))}
                      </div>
                      <div className="space-y-2 text-sm">
                        <p><span className="font-medium text-slate-700">背景：</span>{message.starData.situation}</p>
                        <p><span className="font-medium text-slate-700">任务：</span>{message.starData.task}</p>
                        <p><span className="font-medium text-slate-700">行动：</span>{message.starData.action}</p>
                        <p><span className="font-medium text-slate-700">结果：</span>{message.starData.result}</p>
                      </div>
                      <div className="flex gap-2 mt-4">
                        <Button 
                          size="sm" 
                          onClick={() => handleSaveStar(message.starData)}
                          className="bg-blue-600 hover:bg-blue-700"
                        >
                          <CheckCircle className="w-4 h-4 mr-1" />
                          存入仓库
                        </Button>
                        <Button size="sm" variant="outline">
                          <RotateCcw className="w-4 h-4 mr-1" />
                          重写
                        </Button>
                      </div>
                    </Card>
                  ) : (
                    <div className={`px-4 py-3 rounded-2xl ${
                      message.role === "user"
                        ? "bg-blue-600 text-white"
                        : "bg-white border shadow-sm"
                    }`}>
                      <p className="whitespace-pre-wrap">{message.content}</p>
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
                    <Sparkles className="w-4 h-4 text-white" />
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
              placeholder="像和朋友聊天一样，说说你的经历..."
              className="flex-1"
              disabled={showJobSelector}
            />
            <Button 
              onClick={handleSend} 
              disabled={!inputValue.trim() || isTyping || showJobSelector}
              className="bg-blue-600 hover:bg-blue-700"
            >
              <Send className="w-4 h-4" />
            </Button>
          </div>
        </div>
      </main>

      {/* 保存成功弹窗 */}
      <Dialog open={showStarDialog} onOpenChange={setShowStarDialog}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <CheckCircle className="w-5 h-5 text-green-500" />
              经历已存入仓库
            </DialogTitle>
          </DialogHeader>
          {currentStar && (
            <div className="space-y-4">
              <div className="flex flex-wrap gap-2">
                {currentStar.tags.map((tag) => (
                  <Badge key={tag} variant="secondary" className="bg-blue-100 text-blue-700">
                    #{tag}
                  </Badge>
                ))}
              </div>
              <Separator />
              <div className="space-y-2 text-sm">
                <p><span className="font-medium">背景：</span>{currentStar.situation}</p>
                <p><span className="font-medium">任务：</span>{currentStar.task}</p>
                <p><span className="font-medium">行动：</span>{currentStar.action}</p>
                <p><span className="font-medium">结果：</span>{currentStar.result}</p>
              </div>
              <Button onClick={() => setShowStarDialog(false)} className="w-full">
                继续挖掘
              </Button>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}
