"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import {
  Sparkles,
  User,
  Phone,
  Mail,
  Plus,
  X,
  CheckCircle,
} from "lucide-react";
import { motion } from "framer-motion";
import Link from "next/link";
import { UserSelector } from "@/components/user-selector";
import {
  loadUserData,
  saveUserData,
  getCurrentUserId,
  createNewUser,
  UserData,
} from "@/lib/storage";
import { apiClient, APIError } from "@/lib/api-client";
import type { UserProfile } from "@/types";
import { EXPERIENCE_TYPE_OPTIONS, normalizeExperienceType } from "@/lib/experience-type";
import { DateRangePicker } from "@/components/ui/date-range-picker";

const DEGREES = ["高中", "大专", "本科", "硕士", "博士"];
const EXP_TYPES = EXPERIENCE_TYPE_OPTIONS;

interface ExpForm {
  id?: string;
  type: string;
  company: string;
  role: string;
  time: string;
  description: string;
}

export default function OnboardingPage() {
  const router = useRouter();
  const [isCompleted, setIsCompleted] = useState(false);
  const [userId, setUserId] = useState<string>("");
  const [isSyncing, setIsSyncing] = useState(false);
  const [syncErrors, setSyncErrors] = useState<string[]>([]);

  const [basicInfo, setBasicInfo] = useState({
    name: "",
    phone: "",
    email: "",
  });

  const [education, setEducation] = useState([
    { school: "", major: "", degree: "本科", time: "" },
  ]);

  const [experiences, setExperiences] = useState<ExpForm[]>([
    {
      type: "internship",
      company: "",
      role: "",
      time: "",
      description: "",
    },
  ]);

  const [honors, setHonors] = useState([""]);

  useEffect(() => {
    const init = async () => {
      let uid = getCurrentUserId();
      if (!uid) {
        uid = await createNewUser();
      }
      setUserId(uid);
      await loadUserDataFromStorage(uid);
    };
    init();
  }, []);

  const loadUserDataFromStorage = async (uid: string) => {
    const data = await loadUserData(uid);
    if (data?.user_profile) {
      setBasicInfo(
        data.user_profile.basic_info || { name: "", phone: "", email: "" }
      );
      setEducation(
        data.user_profile.education?.length > 0
          ? data.user_profile.education
          : [{ school: "", major: "", degree: "本科", time: "" }]
      );
      setExperiences(
        data.user_profile.experiences?.length > 0
          ? data.user_profile.experiences.map((exp) => ({
              id: exp.id,
              type: normalizeExperienceType(exp.type),
              company: exp.company || "",
              role: exp.role || "",
              time: exp.time || "",
              description: exp.description || exp.raw_input || "",
            }))
          : [
              {
                type: "internship",
                company: "",
                role: "",
                time: "",
                description: "",
              },
            ]
      );
      setHonors(
        data.user_profile.honors?.length > 0
          ? data.user_profile.honors
          : [""]
      );
    }
  };

  const syncToBackend = async () => {
    if (!userId) return;

    setIsSyncing(true);
    const errors: string[] = [];
    
    try {
      const profile: UserProfile = {
        user_id: userId,
        basic_info: basicInfo,
        education: education,
        experiences: experiences.map((exp) => ({
          id: exp.id || `exp_${Date.now()}`,
          type: normalizeExperienceType(exp.type),
          company: exp.company || "",
          role: exp.role || "",
          time: exp.time || "",
          raw_input: exp.description || "",
          description: exp.description || "",
          tags: [],
        })),
        honors: honors.filter((h) => h.trim() !== ""),
        skills: [],
      };

      try {
        await apiClient.updateProfile(userId, profile);
      } catch (error) {
        if (error instanceof APIError) {
          errors.push(`更新档案失败: ${error.message}`);
        } else {
          errors.push(`更新档案失败: ${error instanceof Error ? error.message : '未知错误'}`);
        }
      }

      for (let i = 0; i < experiences.length; i++) {
        const exp = experiences[i];
        if (!exp.company?.trim() && !exp.role?.trim()) continue;
        
        try {
          await apiClient.addExperience(userId, {
            type: exp.type,
            company: exp.company,
            role: exp.role,
            time: exp.time,
            description: exp.description,
          });
        } catch (error) {
          if (error instanceof APIError) {
            errors.push(`添加经历 #${i + 1} 失败: ${error.message}`);
          } else {
            errors.push(`添加经历 #${i + 1} 失败`);
          }
        }
      }

      if (errors.length > 0) {
        console.warn("同步部分失败:", errors);
      } else {
        console.log("成功同步数据到后端");
      }
    } catch (error) {
      console.error("同步到后端出错:", error);
      errors.push(error instanceof Error ? error.message : '同步失败');
    } finally {
      setIsSyncing(false);
    }
    
    return errors;
  };

  const saveToBackend = async () => {
    if (!userId) return;

    const profile: UserProfile = {
      user_id: userId,
      basic_info: basicInfo,
      education,
      experiences: experiences.map((exp, idx) => ({
        id: `exp_${userId}_${idx}`,
        type: normalizeExperienceType(exp.type),
        company: exp.company || "",
        role: exp.role || "",
        time: exp.time || "",
        raw_input: exp.description || "",
        description: exp.description || "",
        tags: [],
      })),
      honors: honors.filter((h) => h.trim() !== ""),
      skills: [],
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    };

    await saveUserData(userId, {
      user_profile: profile,
    });
  };

  useEffect(() => {
    const doSave = async () => {
      await saveToBackend();
    };
    doSave();
  }, [basicInfo, education, experiences, honors, userId]);

  const addEducation = () => {
    setEducation([
      ...education,
      { school: "", major: "", degree: "本科", time: "" },
    ]);
  };

  const removeEducation = (index: number) => {
    setEducation(education.filter((_, i) => i !== index));
  };

  const updateEducation = (index: number, field: string, value: string) => {
    const newEducation = [...education];
    newEducation[index] = { ...newEducation[index], [field]: value };
    setEducation(newEducation);
  };

  const addExperience = () => {
    setExperiences([
      ...experiences,
      {
        type: "internship",
        company: "",
        role: "",
        time: "",
        description: "",
      },
    ]);
  };

  const removeExperience = (index: number) => {
    setExperiences(experiences.filter((_, i) => i !== index));
  };

  const updateExperience = (index: number, field: string, value: string) => {
    const newExperiences = [...experiences];
    newExperiences[index] = { ...newExperiences[index], [field]: value };
    setExperiences(newExperiences);
  };

  const addHonor = () => {
    setHonors([...honors, ""]);
  };

  const removeHonor = (index: number) => {
    setHonors(honors.filter((_, i) => i !== index));
  };

  const updateHonor = (index: number, value: string) => {
    const newHonors = [...honors];
    newHonors[index] = value;
    setHonors(newHonors);
  };

  const handleSubmit = async () => {
    setIsCompleted(true);
    const errors = await syncToBackend();
    if (errors && errors.length > 0) {
      setSyncErrors(errors);
    }
    setTimeout(() => {
      router.push("/warehouse");
    }, 1500);
  };

  const handleUserChange = (newUserId: string, userData: UserData) => {
    setUserId(newUserId);
    if (userData.user_profile) {
      setBasicInfo(
        userData.user_profile.basic_info || { name: "", phone: "", email: "" }
      );
      setEducation(
        userData.user_profile.education?.length > 0
          ? userData.user_profile.education
          : [{ school: "", major: "", degree: "本科", time: "" }]
      );
      setExperiences(
        userData.user_profile.experiences?.length > 0
          ? userData.user_profile.experiences.map((exp) => ({
              type: normalizeExperienceType(exp.type),
              company: exp.company || "",
              role: exp.role || "",
              time: exp.time || "",
              description: exp.description || exp.raw_input || "",
            }))
          : [
              {
                type: "internship",
                company: "",
                role: "",
                time: "",
                description: "",
              },
            ]
      );
      setHonors(
        userData.user_profile.honors?.length > 0
          ? userData.user_profile.honors
          : [""]
      );
    }
  };

  const renderCompleted = () => (
    <motion.div
      initial={{ opacity: 0, scale: 0.9 }}
      animate={{ opacity: 1, scale: 1 }}
      className="text-center py-12"
    >
      <div className={`w-20 h-20 ${syncErrors.length > 0 ? 'bg-yellow-100' : 'bg-green-100'} rounded-full flex items-center justify-center mx-auto mb-6`}>
        <CheckCircle className={`w-10 h-10 ${syncErrors.length > 0 ? 'text-yellow-600' : 'text-green-600'}`} />
      </div>
      <h2 className="text-2xl font-bold text-slate-900 mb-2">
        {syncErrors.length > 0 ? '信息已保存' : '信息录入完成！'}
      </h2>
      <p className="text-slate-600 mb-6">正在跳转到数据仓库...</p>
      {isSyncing && (
        <p className="text-sm text-slate-500">正在同步数据到服务器...</p>
      )}
      {syncErrors.length > 0 && (
        <div className="mt-4 p-4 bg-yellow-50 rounded-lg text-left max-w-md mx-auto">
          <p className="text-sm font-medium text-yellow-800 mb-2">部分数据同步失败：</p>
          <ul className="text-sm text-yellow-700 space-y-1">
            {syncErrors.map((err, idx) => (
              <li key={idx}>• {err}</li>
            ))}
          </ul>
          <p className="text-xs text-yellow-600 mt-2">数据已保存到本地，可稍后重试同步</p>
        </div>
      )}
    </motion.div>
  );

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b bg-white/80 backdrop-blur-sm sticky top-0 z-50">
        <div className="max-w-4xl mx-auto px-4 h-14 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2">
            <div className="w-8 h-8 bg-blue-600 rounded-lg flex items-center justify-center">
              <Sparkles className="w-5 h-5 text-white" />
            </div>
            <span className="font-bold text-xl text-slate-900">fluxCV</span>
          </Link>
          <div className="flex items-center gap-4">
            <UserSelector
              currentUserId={userId}
              onUserChange={handleUserChange}
            />
            <Badge variant="secondary">信息录入</Badge>
          </div>
        </div>
      </header>

      <main className="py-6 px-4">
        <div className="max-w-3xl mx-auto">
          {isCompleted ? (
            renderCompleted()
          ) : (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
            >
              <div className="text-center mb-6">
                <h1 className="text-2xl font-bold text-slate-900 mb-2">
                  填写你的简历信息
                </h1>
                <p className="text-sm text-slate-600">
                  完成以下信息，AI将帮你生成专业简历
                </p>
              </div>

              <div className="space-y-6">
                {/* 基本信息 */}
                <Card className="p-4">
                  <h2 className="text-base font-semibold text-slate-900 mb-4 flex items-center gap-2">
                    <User className="w-4 h-4 text-blue-600" />
                    基本信息
                  </h2>
                  <div className="grid grid-cols-3 gap-3">
                    <div>
                      <label className="block text-sm font-medium text-slate-700 mb-1">
                        姓名 *
                      </label>
                      <Input
                        placeholder="请输入姓名"
                        value={basicInfo.name}
                        onChange={(e) =>
                          setBasicInfo({ ...basicInfo, name: e.target.value })
                        }
                        className="h-9"
                      />
                    </div>
                    <div>
                      <label className="block text-sm font-medium text-slate-700 mb-1">
                        <Phone className="w-3 h-3 inline mr-1" />
                        电话 *
                      </label>
                      <Input
                        placeholder="手机号码"
                        value={basicInfo.phone}
                        onChange={(e) =>
                          setBasicInfo({ ...basicInfo, phone: e.target.value })
                        }
                        className="h-9"
                      />
                    </div>
                    <div>
                      <label className="block text-sm font-medium text-slate-700 mb-1">
                        <Mail className="w-3 h-3 inline mr-1" />
                        邮箱 *
                      </label>
                      <Input
                        placeholder="邮箱地址"
                        type="email"
                        value={basicInfo.email}
                        onChange={(e) =>
                          setBasicInfo({ ...basicInfo, email: e.target.value })
                        }
                        className="h-9"
                      />
                    </div>
                  </div>
                </Card>

                {/* 教育背景 */}
                <Card className="p-4">
                  <h2 className="text-base font-semibold text-slate-900 mb-4">
                    教育背景
                  </h2>
                  <div className="space-y-3">
                    {education.map((edu, index) => (
                      <div key={index} className="relative border rounded-lg p-3">
                        {education.length > 1 && (
                          <button
                            onClick={() => removeEducation(index)}
                            className="absolute top-2 right-2 p-1 hover:bg-slate-100 rounded"
                          >
                            <X className="w-3 h-3 text-slate-400" />
                          </button>
                        )}
                        <div className="grid grid-cols-4 gap-3">
                          <div className="col-span-2">
                            <label className="block text-xs font-medium text-slate-600 mb-1">
                              学校 *
                            </label>
                            <Input
                              placeholder="例如：北京大学"
                              value={edu.school}
                              onChange={(e) =>
                                updateEducation(index, "school", e.target.value)
                              }
                              className="h-9"
                            />
                          </div>
                          <div>
                            <label className="block text-xs font-medium text-slate-600 mb-1">
                              专业 *
                            </label>
                            <Input
                              placeholder="计算机科学"
                              value={edu.major}
                              onChange={(e) =>
                                updateEducation(index, "major", e.target.value)
                              }
                              className="h-9"
                            />
                          </div>
                          <div>
                            <label className="block text-xs font-medium text-slate-600 mb-1">
                              学历
                            </label>
                            <select
                              value={edu.degree}
                              onChange={(e) =>
                                updateEducation(index, "degree", e.target.value)
                              }
                              className="w-full h-9 px-2 rounded-md border border-slate-200 text-sm"
                            >
                              {DEGREES.map((d) => (
                                <option key={d} value={d}>{d}</option>
                              ))}
                            </select>
                          </div>
                        </div>
                        <div className="mt-2">
                          <label className="block text-xs font-medium text-slate-600 mb-1">
                            时间段 *
                          </label>
                          <DateRangePicker
                            value={edu.time}
                            onChange={(value) => updateEducation(index, "time", value)}
                            placeholder="2020.09 - 2024.06"
                          />
                        </div>
                      </div>
                    ))}
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={addEducation}
                      className="w-full h-8"
                    >
                      <Plus className="w-3 h-3 mr-1" />
                      添加教育经历
                    </Button>
                  </div>
                </Card>

                {/* 项目/实习经历 */}
                <Card className="p-4">
                  <h2 className="text-base font-semibold text-slate-900 mb-4">
                    项目/实习经历
                  </h2>
                  <div className="space-y-3">
                    {experiences.map((exp, index) => (
                      <div key={index} className="relative border rounded-lg p-3">
                        {experiences.length > 1 && (
                          <button
                            onClick={() => removeExperience(index)}
                            className="absolute top-2 right-2 p-1 hover:bg-slate-100 rounded"
                          >
                            <X className="w-3 h-3 text-slate-400" />
                          </button>
                        )}
                        <div className="grid grid-cols-4 gap-3 mb-2">
                          <div>
                            <label className="block text-xs font-medium text-slate-600 mb-1">
                              类型
                            </label>
                            <select
                              value={exp.type}
                              onChange={(e) =>
                                updateExperience(index, "type", e.target.value)
                              }
                              className="w-full h-9 px-2 rounded-md border border-slate-200 text-sm"
                            >
                              {EXP_TYPES.map((t) => (
                                <option key={t.value} value={t.value}>{t.label}</option>
                              ))}
                            </select>
                          </div>
                          <div className="col-span-2">
                            <label className="block text-xs font-medium text-slate-600 mb-1">
                              {exp.type === "internship" ? "公司/组织 *" : "项目名称 *"}
                            </label>
                            <Input
                              placeholder={exp.type === "internship" ? "例如：字节跳动" : "例如：校园二手交易平台"}
                              value={exp.company}
                              onChange={(e) =>
                                updateExperience(index, "company", e.target.value)
                              }
                              className="h-9"
                            />
                          </div>
                          <div>
                            <label className="block text-xs font-medium text-slate-600 mb-1">
                              职位/角色 *
                            </label>
                            <Input
                              placeholder="例如：产品运营"
                              value={exp.role}
                              onChange={(e) =>
                                updateExperience(index, "role", e.target.value)
                              }
                              className="h-9"
                            />
                          </div>
                        </div>
                        <div className="grid grid-cols-2 gap-3">
                          <div>
                            <label className="block text-xs font-medium text-slate-600 mb-1">
                              时间段 *
                            </label>
                            <DateRangePicker
                              value={exp.time}
                              onChange={(value) => updateExperience(index, "time", value)}
                              placeholder="2024.06 - 2024.09"
                            />
                          </div>
                          <div>
                            <label className="block text-xs font-medium text-slate-600 mb-1">
                              经历描述 <span className="text-slate-400">(选填)</span>
                            </label>
                            <Input
                              placeholder="简单描述做了什么..."
                              value={exp.description}
                              onChange={(e) =>
                                updateExperience(index, "description", e.target.value)
                              }
                              className="h-9"
                            />
                          </div>
                        </div>
                      </div>
                    ))}
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={addExperience}
                      className="w-full h-8"
                    >
                      <Plus className="w-3 h-3 mr-1" />
                      添加经历
                    </Button>
                  </div>
                </Card>

                {/* 荣誉奖项 */}
                <Card className="p-4">
                  <h2 className="text-base font-semibold text-slate-900 mb-4">
                    荣誉奖项 <span className="text-slate-400 font-normal text-sm">(选填)</span>
                  </h2>
                  <div className="space-y-2">
                    {honors.map((honor, index) => (
                      <div key={index} className="flex gap-2">
                        <Input
                          placeholder="例如：国家奖学金、挑战杯金奖..."
                          value={honor}
                          onChange={(e) => updateHonor(index, e.target.value)}
                          className="h-9"
                        />
                        {honors.length > 1 && (
                          <button
                            onClick={() => removeHonor(index)}
                            className="p-2 hover:bg-slate-100 rounded"
                          >
                            <X className="w-4 h-4 text-slate-400" />
                          </button>
                        )}
                      </div>
                    ))}
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={addHonor}
                      className="w-full h-8"
                    >
                      <Plus className="w-3 h-3 mr-1" />
                      添加荣誉
                    </Button>
                  </div>
                </Card>

                {/* 提交按钮 */}
                <div className="flex justify-center pt-4">
                  <Button
                    onClick={handleSubmit}
                    className="bg-blue-600 hover:bg-blue-700 px-8 h-10"
                  >
                    完成填写，录入数据仓库
                    <Sparkles className="w-4 h-4 ml-2" />
                  </Button>
                </div>
              </div>
            </motion.div>
          )}
        </div>
      </main>
    </div>
  );
}
