"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Separator } from "@/components/ui/separator";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { 
  Sparkles, 
  Database, 
  Edit2, 
  Trash2, 
  Plus, 
  GraduationCap,
  Briefcase,
  Award,
  FileSearch,
  Download,
  Upload,
  AlertCircle,
  CheckCircle,
  Clock,
  Tag,
  FileText
} from "lucide-react";
import Link from "next/link";
import { motion } from "framer-motion";
import { 
  loadUserData, 
  saveUserData, 
  getCurrentUserId,
  exportUserData,
  importUserData
} from "@/lib/storage";
import { UserSelector } from "@/components/user-selector";
import type { UserData } from "@/lib/storage";

const TYPE_LABELS: Record<string, string> = {
  internship: "实习经历",
  project: "项目经历",
  campus: "校园活动",
  research: "科研经历",
  volunteer: "志愿活动",
  other: "其他经历",
};

const TYPE_COLORS: Record<string, string> = {
  internship: "bg-blue-100 text-blue-700",
  project: "bg-green-100 text-green-700",
  campus: "bg-purple-100 text-purple-700",
  research: "bg-orange-100 text-orange-700",
  volunteer: "bg-pink-100 text-pink-700",
  other: "bg-slate-100 text-slate-700",
};

export default function WarehousePage() {
  const router = useRouter();
  const [userId, setUserId] = useState<string>("");
  const [userData, setUserData] = useState<UserData | null>(null);
  const [activeTab, setActiveTab] = useState("experiences");
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  // 初始化加载
  useEffect(() => {
    const init = async () => {
      const uid = getCurrentUserId();
      if (!uid) {
        router.push("/onboarding");
        return;
      }
      setUserId(uid);
      await loadData(uid);
    };
    init();
  }, [router]);

  // 加载用户数据
  const loadData = async (uid: string) => {
    const data = await loadUserData(uid);
    setUserData(data);
  };

  // 用户切换
  const handleUserChange = (newUserId: string, newUserData: UserData) => {
    setUserId(newUserId);
    setUserData(newUserData);
  };

  // 删除经历
  const handleDeleteExperience = async (index: number) => {
    if (!userData?.user_profile?.experiences) return;

    if (confirm("确定要删除这条经历吗？")) {
      const newExperiences = [...userData.user_profile.experiences];
      newExperiences.splice(index, 1);

      const newProfile = {
        ...userData.user_profile,
        experiences: newExperiences,
        updated_at: new Date().toISOString(), // 更新时间戳
      };

      await saveUserData(userId, { user_profile: newProfile });
      setUserData({ ...userData, user_profile: newProfile });
      setSuccess("经历已删除");
      setTimeout(() => setSuccess(null), 3000);
    }
  };

  // 删除教育背景
  const handleDeleteEducation = async (index: number) => {
    if (!userData?.user_profile?.education) return;

    if (confirm("确定要删除这条教育背景吗？")) {
      const newEducation = [...userData.user_profile.education];
      newEducation.splice(index, 1);

      const newProfile = {
        ...userData.user_profile,
        education: newEducation,
        updated_at: new Date().toISOString(), // 更新时间戳
      };

      await saveUserData(userId, { user_profile: newProfile });
      setUserData({ ...userData, user_profile: newProfile });
      setSuccess("教育背景已删除");
      setTimeout(() => setSuccess(null), 3000);
    }
  };

  // 删除JD记录
  const handleDeleteJD = async (index: number) => {
    if (!userData?.jd_list) return;

    if (confirm("确定要删除这条JD记录吗？")) {
      const newJDList = [...userData.jd_list];
      newJDList.splice(index, 1);

      await saveUserData(userId, { jd_list: newJDList });
      setUserData({ ...userData, jd_list: newJDList });
      setSuccess("JD记录已删除");
      setTimeout(() => setSuccess(null), 3000);
    }
  };

  // 导出用户数据
  const handleExportData = async () => {
    const jsonStr = await exportUserData(userId);
    if (jsonStr) {
      const blob = new Blob([jsonStr], { type: "application/json" });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `fluxCV_backup_${userId}_${new Date().toISOString().split("T")[0]}.json`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
      setSuccess("数据已导出");
      setTimeout(() => setSuccess(null), 3000);
    }
  };

  // 导入用户数据
  const handleImportData = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;

    const reader = new FileReader();
    reader.onload = async (e) => {
      try {
        const jsonStr = e.target?.result as string;
        const success = await importUserData(jsonStr);
        if (success) {
          await loadData(userId);
          setSuccess("数据导入成功");
          setTimeout(() => setSuccess(null), 3000);
        } else {
          setError("数据导入失败，请检查文件格式");
          setTimeout(() => setError(null), 3000);
        }
      } catch {
        setError("文件读取失败");
        setTimeout(() => setError(null), 3000);
      }
    };
    reader.readAsText(file);
    event.target.value = "";
  };

  // 获取所有技能标签
  const getAllSkills = () => {
    const skills = new Set<string>();
    
    // 从用户档案获取
    userData?.user_profile?.skills?.forEach(skill => skills.add(skill));
    
    // 从JD关键词获取
    userData?.jd_list?.forEach(jd => {
      jd.match_result?.keywords?.forEach(keyword => skills.add(keyword));
    });
    
    return Array.from(skills);
  };

  // 获取统计数据
  const getStats = () => {
    return {
      experiences: userData?.user_profile?.experiences?.length || 0,
      education: userData?.user_profile?.education?.length || 0,
      honors: userData?.user_profile?.honors?.filter(h => h.trim()).length || 0,
      jdCount: userData?.jd_list?.length || 0,
      skills: getAllSkills().length,
    };
  };

  const stats = getStats();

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
          <div className="flex items-center gap-4">
            <Link href="/resume">
              <Button className="bg-blue-600 hover:bg-blue-700">
                <FileText className="w-4 h-4 mr-2" />
                创建简历
              </Button>
            </Link>
            <UserSelector onUserChange={handleUserChange} currentUserId={userId} />
            <Link href="/onboarding">
              <Button variant="ghost">编辑资料</Button>
            </Link>
          </div>
        </div>
      </header>

      <main className="max-w-6xl mx-auto p-6">
        {/* 页面标题 */}
        <div className="flex items-center justify-between mb-8">
          <div>
            <h1 className="text-2xl font-bold flex items-center gap-2">
              <Database className="w-6 h-6 text-blue-600" />
              信息仓库
            </h1>
            <p className="text-slate-500 mt-1">
              管理你所有的个人信息、经历、教育背景和JD记录
            </p>
          </div>
          <div className="flex gap-2">
            <Button variant="outline" onClick={handleExportData}>
              <Download className="w-4 h-4 mr-2" />
              导出数据
            </Button>
            <label className="cursor-pointer">
              <input
                type="file"
                accept=".json"
                onChange={handleImportData}
                className="hidden"
              />
              <Button variant="outline" asChild>
                <span>
                  <Upload className="w-4 h-4 mr-2" />
                  导入数据
                </span>
              </Button>
            </label>
          </div>
        </div>

        {/* 提示消息 */}
        {error && (
          <motion.div
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            className="mb-6 p-4 bg-red-50 border border-red-200 rounded-lg"
          >
            <div className="flex items-center gap-2 text-red-700">
              <AlertCircle className="w-5 h-5" />
              <span>{error}</span>
            </div>
          </motion.div>
        )}

        {success && (
          <motion.div
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            className="mb-6 p-4 bg-green-50 border border-green-200 rounded-lg"
          >
            <div className="flex items-center gap-2 text-green-700">
              <CheckCircle className="w-5 h-5" />
              <span>{success}</span>
            </div>
          </motion.div>
        )}

        {/* 统计卡片 */}
        <div className="grid grid-cols-2 md:grid-cols-5 gap-4 mb-8">
          <Card className="p-4 text-center">
            <Briefcase className="w-8 h-8 text-blue-600 mx-auto mb-2" />
            <div className="text-2xl font-bold">{stats.experiences}</div>
            <div className="text-sm text-slate-500">经历</div>
          </Card>
          <Card className="p-4 text-center">
            <GraduationCap className="w-8 h-8 text-green-600 mx-auto mb-2" />
            <div className="text-2xl font-bold">{stats.education}</div>
            <div className="text-sm text-slate-500">教育</div>
          </Card>
          <Card className="p-4 text-center">
            <Award className="w-8 h-8 text-purple-600 mx-auto mb-2" />
            <div className="text-2xl font-bold">{stats.honors}</div>
            <div className="text-sm text-slate-500">荣誉</div>
          </Card>
          <Card className="p-4 text-center">
            <FileSearch className="w-8 h-8 text-orange-600 mx-auto mb-2" />
            <div className="text-2xl font-bold">{stats.jdCount}</div>
            <div className="text-sm text-slate-500">JD</div>
          </Card>
          <Card className="p-4 text-center">
            <Tag className="w-8 h-8 text-pink-600 mx-auto mb-2" />
            <div className="text-2xl font-bold">{stats.skills}</div>
            <div className="text-sm text-slate-500">技能</div>
          </Card>
        </div>

        {/* 内容标签页 */}
        <Tabs value={activeTab} onValueChange={setActiveTab}>
          <TabsList className="mb-6">
            <TabsTrigger value="experiences">
              <Briefcase className="w-4 h-4 mr-2" />
              经历 ({stats.experiences})
            </TabsTrigger>
            <TabsTrigger value="education">
              <GraduationCap className="w-4 h-4 mr-2" />
              教育 ({stats.education})
            </TabsTrigger>
            <TabsTrigger value="honors">
              <Award className="w-4 h-4 mr-2" />
              荣誉 ({stats.honors})
            </TabsTrigger>
            <TabsTrigger value="jd">
              <FileSearch className="w-4 h-4 mr-2" />
              JD记录 ({stats.jdCount})
            </TabsTrigger>
            <TabsTrigger value="skills">
              <Tag className="w-4 h-4 mr-2" />
              技能 ({stats.skills})
            </TabsTrigger>
          </TabsList>

          {/* 经历列表 */}
          <TabsContent value="experiences">
            <div className="space-y-4">
              {userData?.user_profile?.experiences?.map((exp, index) => (
                <motion.div
                  key={index}
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: index * 0.05 }}
                >
                  <Card className="p-6 hover:shadow-lg transition-shadow">
                    <div className="flex items-start justify-between">
                      <div className="flex-1">
                        {/* 头部信息 */}
                        <div className="flex items-center gap-3 mb-3">
                          <Badge className={TYPE_COLORS[exp.type] || TYPE_COLORS.other}>
                            {TYPE_LABELS[exp.type] || "其他经历"}
                          </Badge>
                          <span className="text-slate-500 text-sm">{exp.time}</span>
                        </div>

                        <h3 className="text-lg font-semibold mb-1">{exp.company}</h3>
                        <p className="text-slate-600 mb-4">{exp.role}</p>

                        <Separator className="my-4" />

                        {/* 描述内容 */}
                        <div className="text-sm text-slate-600 mb-4">
                          {exp.description}
                        </div>

                        {/* 原始输入 */}
                        {exp.raw_input && exp.raw_input !== exp.description && (
                          <div className="mt-4 p-3 bg-slate-50 rounded-lg">
                            <p className="text-xs text-slate-500 mb-1">原始描述：</p>
                            <p className="text-sm text-slate-600 italic">&ldquo;{exp.raw_input}&rdquo;</p>
                          </div>
                        )}
                      </div>

                      {/* 操作按钮 */}
                      <div className="flex flex-col gap-2 ml-4">
                        <Link href={`/onboarding?edit=experience&index=${index}`}>
                          <Button variant="outline" size="sm">
                            <Edit2 className="w-4 h-4" />
                          </Button>
                        </Link>
                        <Button 
                          variant="outline" 
                          size="sm" 
                          className="text-red-600 hover:text-red-700"
                          onClick={() => handleDeleteExperience(index)}
                        >
                          <Trash2 className="w-4 h-4" />
                        </Button>
                      </div>
                    </div>
                  </Card>
                </motion.div>
              ))}

              {(!userData?.user_profile?.experiences || userData.user_profile.experiences.length === 0) && (
                <Card className="p-12 text-center">
                  <Briefcase className="w-12 h-12 text-slate-300 mx-auto mb-4" />
                  <h3 className="text-lg font-semibold text-slate-700 mb-2">暂无经历</h3>
                  <p className="text-slate-500 mb-4">去完善个人资料，添加你的经历</p>
                  <Link href="/onboarding">
                    <Button className="bg-blue-600 hover:bg-blue-700">
                      <Plus className="w-4 h-4 mr-2" />
                      添加经历
                    </Button>
                  </Link>
                </Card>
              )}
            </div>
          </TabsContent>

          {/* 教育背景 */}
          <TabsContent value="education">
            <div className="space-y-4">
              {userData?.user_profile?.education?.map((edu, index) => (
                <motion.div
                  key={index}
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: index * 0.05 }}
                >
                  <Card className="p-6 hover:shadow-lg transition-shadow">
                    <div className="flex items-start justify-between">
                      <div className="flex-1">
                        <div className="flex items-center gap-3 mb-3">
                          <Badge className="bg-green-100 text-green-700">
                            {edu.degree}
                          </Badge>
                          <span className="text-slate-500 text-sm">{edu.time}</span>
                        </div>

                        <h3 className="text-lg font-semibold mb-1">{edu.school}</h3>
                        <p className="text-slate-600">{edu.major}</p>
                      </div>

                      <div className="flex flex-col gap-2 ml-4">
                        <Link href={`/onboarding?edit=education&index=${index}`}>
                          <Button variant="outline" size="sm">
                            <Edit2 className="w-4 h-4" />
                          </Button>
                        </Link>
                        <Button 
                          variant="outline" 
                          size="sm" 
                          className="text-red-600 hover:text-red-700"
                          onClick={() => handleDeleteEducation(index)}
                        >
                          <Trash2 className="w-4 h-4" />
                        </Button>
                      </div>
                    </div>
                  </Card>
                </motion.div>
              ))}

              {(!userData?.user_profile?.education || userData.user_profile.education.length === 0) && (
                <Card className="p-12 text-center">
                  <GraduationCap className="w-12 h-12 text-slate-300 mx-auto mb-4" />
                  <h3 className="text-lg font-semibold text-slate-700 mb-2">暂无教育背景</h3>
                  <p className="text-slate-500 mb-4">去完善个人资料，添加你的教育经历</p>
                  <Link href="/onboarding">
                    <Button className="bg-blue-600 hover:bg-blue-700">
                      <Plus className="w-4 h-4 mr-2" />
                      添加教育
                    </Button>
                  </Link>
                </Card>
              )}
            </div>
          </TabsContent>

          {/* 荣誉奖项 */}
          <TabsContent value="honors">
            <Card className="p-6">
              {userData?.user_profile?.honors?.filter(h => h.trim()).length ? (
                <div className="space-y-3">
                  {userData.user_profile.honors.filter(h => h.trim()).map((honor, index) => (
                    <motion.div
                      key={index}
                      initial={{ opacity: 0, x: -20 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ delay: index * 0.05 }}
                      className="flex items-center gap-3 p-3 bg-slate-50 rounded-lg"
                    >
                      <Award className="w-5 h-5 text-amber-500" />
                      <span className="flex-1">{honor}</span>
                    </motion.div>
                  ))}
                </div>
              ) : (
                <div className="text-center py-12">
                  <Award className="w-12 h-12 text-slate-300 mx-auto mb-4" />
                  <h3 className="text-lg font-semibold text-slate-700 mb-2">暂无荣誉奖项</h3>
                  <p className="text-slate-500 mb-4">去完善个人资料，添加你的荣誉</p>
                  <Link href="/onboarding">
                    <Button className="bg-blue-600 hover:bg-blue-700">
                      <Plus className="w-4 h-4 mr-2" />
                      添加荣誉
                    </Button>
                  </Link>
                </div>
              )}
            </Card>
          </TabsContent>

          {/* JD记录 */}
          <TabsContent value="jd">
            <div className="space-y-4">
              {userData?.jd_list?.map((jd, index) => (
                <motion.div
                  key={jd.id || index}
                  initial={{ opacity: 0, y: 20 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: index * 0.05 }}
                >
                  <Card className="p-6 hover:shadow-lg transition-shadow">
                    <div className="flex items-start justify-between">
                      <div className="flex-1">
                        <div className="flex items-center gap-3 mb-3">
                          <Badge className="bg-orange-100 text-orange-700">
                            <Clock className="w-3 h-3 mr-1" />
                            {new Date(jd.timestamp).toLocaleDateString()}
                          </Badge>
                          {jd.job_title && (
                            <span className="font-medium">{jd.job_title}</span>
                          )}
                        </div>

                        <div className="text-sm text-slate-600 mb-4 line-clamp-3">
                          {jd.content}
                        </div>

                        {jd.match_result?.keywords && (
                          <div className="flex flex-wrap gap-2">
                            {jd.match_result.keywords.slice(0, 8).map((keyword, kidx) => (
                              <Badge key={kidx} variant="secondary" className="text-xs">
                                {keyword}
                              </Badge>
                            ))}
                          </div>
                        )}
                      </div>

                      <div className="flex flex-col gap-2 ml-4">
                        <Link href={`/jd-input?edit=${jd.id}`}>
                          <Button variant="outline" size="sm">
                            <Edit2 className="w-4 h-4" />
                          </Button>
                        </Link>
                        <Button 
                          variant="outline" 
                          size="sm" 
                          className="text-red-600 hover:text-red-700"
                          onClick={() => handleDeleteJD(index)}
                        >
                          <Trash2 className="w-4 h-4" />
                        </Button>
                      </div>
                    </div>
                  </Card>
                </motion.div>
              ))}

              {(!userData?.jd_list || userData.jd_list.length === 0) && (
                <Card className="p-12 text-center">
                  <FileSearch className="w-12 h-12 text-slate-300 mx-auto mb-4" />
                  <h3 className="text-lg font-semibold text-slate-700 mb-2">暂无JD记录</h3>
                  <p className="text-slate-500 mb-4">去录入JD，生成针对性简历</p>
                  <Link href="/jd-input">
                    <Button className="bg-blue-600 hover:bg-blue-700">
                      <Plus className="w-4 h-4 mr-2" />
                      录入JD
                    </Button>
                  </Link>
                </Card>
              )}
            </div>
          </TabsContent>

          {/* 技能标签 */}
          <TabsContent value="skills">
            <Card className="p-6">
              {getAllSkills().length > 0 ? (
                <div className="flex flex-wrap gap-2">
                  {getAllSkills().map((skill, index) => (
                    <motion.div
                      key={skill}
                      initial={{ opacity: 0, scale: 0.8 }}
                      animate={{ opacity: 1, scale: 1 }}
                      transition={{ delay: index * 0.02 }}
                    >
                      <Badge className="bg-blue-100 text-blue-700 px-3 py-1 text-sm">
                        {skill}
                      </Badge>
                    </motion.div>
                  ))}
                </div>
              ) : (
                <div className="text-center py-12">
                  <Tag className="w-12 h-12 text-slate-300 mx-auto mb-4" />
                  <h3 className="text-lg font-semibold text-slate-700 mb-2">暂无技能标签</h3>
                  <p className="text-slate-500 mb-4">完善资料和录入JD后会自动识别技能</p>
                </div>
              )}
            </Card>
          </TabsContent>
        </Tabs>
      </main>
    </div>
  );
}
