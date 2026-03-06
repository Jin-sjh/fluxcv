"use client";

<<<<<<< HEAD
import { useState, useEffect } from "react";
=======
import { useState } from "react";
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
<<<<<<< HEAD
import { Textarea } from "@/components/ui/textarea";
import {
  Sparkles,
  User,
  Phone,
  Mail,
  GraduationCap,
  Briefcase,
  Award,
  ChevronRight,
  ChevronLeft,
  Plus,
  X,
  CheckCircle,
} from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import Link from "next/link";
import { UserSelector } from "@/components/user-selector";
import {
  loadUserData,
  saveUserData,
  getCurrentUserId,
  createNewUser,
  UserData,
} from "@/lib/storage";
import { apiClient, UserProfile } from "@/lib/api-client";
import { DateRangePicker } from "@/components/ui/date-range-picker";
=======
import { Separator } from "@/components/ui/separator";
import { Textarea } from "@/components/ui/textarea";
import { 
  Sparkles, 
  User, 
  Phone, 
  Mail, 
  GraduationCap, 
  Briefcase, 
  Award, 
  ChevronRight, 
  ChevronLeft,
  Plus,
  X,
  CheckCircle
} from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import Link from "next/link";
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7

// 步骤定义
const STEPS = [
  { id: "basic", title: "基本信息", icon: User },
  { id: "education", title: "教育背景", icon: GraduationCap },
  { id: "experience", title: "项目/实习经历", icon: Briefcase },
  { id: "honors", title: "荣誉奖项", icon: Award },
];

// 学历选项
const DEGREES = ["高中", "大专", "本科", "硕士", "博士"];

<<<<<<< HEAD
// 经历类型
const EXP_TYPES = ["实习", "项目", "兼职", "社团", "科研"];

=======
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
export default function OnboardingPage() {
  const router = useRouter();
  const [currentStep, setCurrentStep] = useState(0);
  const [isCompleted, setIsCompleted] = useState(false);
<<<<<<< HEAD
  const [userId, setUserId] = useState<string>("");
  const [isSyncing, setIsSyncing] = useState(false);

=======
  
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
  // 基本信息
  const [basicInfo, setBasicInfo] = useState({
    name: "",
    phone: "",
    email: "",
  });
<<<<<<< HEAD

=======
  
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
  // 教育背景
  const [education, setEducation] = useState([
    { school: "", major: "", degree: "本科", time: "" },
  ]);
<<<<<<< HEAD

  // 项目/实习经历
  const [experiences, setExperiences] = useState([
    {
      type: "实习",
      company: "",
      role: "",
      time: "",
      description: "",
    },
  ]);

  // 荣誉奖项
  const [honors, setHonors] = useState([""]);

  // 初始化加载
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

  // 从存储加载数据
  const loadUserDataFromStorage = async (uid: string) => {
    const data = await loadUserData(uid);
    if (data.user_profile) {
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
              type: exp.type || "实习",
              company: exp.company || "",
              role: exp.role || "",
              time: exp.time || "",
              description: exp.description || exp.raw_input || "",
            }))
          : [
              {
                type: "实习",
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

  // 从后端同步数据
  const syncFromBackend = async (uid: string) => {
    setIsSyncing(true);
    try {
      const response = await apiClient.getProfile(uid);
      if ("error" in response) {
        console.log("从后端获取数据失败:", response.error);
        return;
      }

      // 检查是否有有效数据
      const basicInfoData = response.basic_info || {};
      const hasData =
        basicInfoData.name ||
        basicInfoData.phone ||
        basicInfoData.email ||
        (response.experiences && response.experiences.length > 0);

      if (!hasData) {
        console.log("后端没有用户数据，使用本地数据");
        return;
      }

      // 更新本地状态
      const newBasicInfo = {
        name: basicInfoData.name || basicInfo.name,
        phone: basicInfoData.phone || basicInfo.phone,
        email: basicInfoData.email || basicInfo.email,
      };
      setBasicInfo(newBasicInfo);

      if (response.education) {
        setEducation(response.education);
      }

      if (response.experiences) {
        const mappedExperiences = response.experiences.map((exp) => ({
          type: exp.type || "实习",
          company: exp.company || "",
          role: exp.role || "",
          time: exp.time || "",
          description: exp.raw_input || "",
        }));
        setExperiences(mappedExperiences);
      }

      // 保存到本地存储（使用新格式）
      const profile: UserProfile = {
        user_id: uid,
        basic_info: newBasicInfo,
        education: response.education || education,
        experiences:
          response.experiences?.map((exp, idx) => ({
            id: exp.id || `exp_${uid}_${idx}`,
            type: exp.type || "other",
            company: exp.company || "",
            role: exp.role || "",
            time: exp.time || "",
            raw_input: exp.raw_input || exp.description || "",
            description: exp.description || exp.raw_input || "",
            star: exp.star,
            tags: exp.tags || [],
          })) || experiences.map((exp, idx) => ({
            id: `exp_${uid}_${idx}`,
            type: exp.type || "other",
            company: exp.company || "",
            role: exp.role || "",
            time: exp.time || "",
            raw_input: exp.description || "",
            description: exp.description || "",
            tags: [],
          })),
        honors: honors.filter((h) => h.trim() !== ""),
        skills: response.skills || [],
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
      };

      saveUserData(uid, {
        user_profile: profile,
      });

      console.log("成功从后端同步数据到本地");
    } catch (error) {
      console.error("同步后端数据出错:", error);
    } finally {
      setIsSyncing(false);
    }
  };

  // 同步到后端
  const syncToBackend = async () => {
    if (!userId) return;

    try {
      const profile: UserProfile = {
        user_id: userId,
        basic_info: basicInfo,
        education: education,
        experiences: experiences.map((exp) => ({
          id: exp.id || `exp_${Date.now()}`,
          type: exp.type || "other",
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

      // 更新基本信息
      await apiClient.updateProfile(userId, profile);

      // 同步经历数据
      for (const exp of experiences) {
        await apiClient.addExperience(userId, {
          type: exp.type,
          company: exp.company,
          role: exp.role,
          time: exp.time,
          description: exp.description,
        });
      }

      console.log("成功同步数据到后端");
    } catch (error) {
      console.error("同步到后端出错:", error);
    }
  };

  // 保存到后端
  const saveToBackend = async () => {
    if (!userId) return;

    const profile: UserProfile = {
      user_id: userId,
      basic_info: basicInfo,
      education,
      experiences: experiences.map((exp, idx) => ({
        id: `exp_${userId}_${idx}`,
        type: exp.type || "other",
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

  // 自动保存（当数据变化时）
  useEffect(() => {
    const doSave = async () => {
      await saveToBackend();
    };
    doSave();
  }, [basicInfo, education, experiences, honors, userId]);

  // 添加教育经历
  const addEducation = () => {
    setEducation([
      ...education,
      { school: "", major: "", degree: "本科", time: "" },
    ]);
=======
  
  // 项目/实习经历
  const [experiences, setExperiences] = useState([
    { 
      type: "实习", 
      company: "", 
      role: "", 
      time: "", 
      description: "" 
    },
  ]);
  
  // 荣誉奖项
  const [honors, setHonors] = useState([""]);

  // 添加教育经历
  const addEducation = () => {
    setEducation([...education, { school: "", major: "", degree: "本科", time: "" }]);
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
  };

  // 删除教育经历
  const removeEducation = (index: number) => {
    setEducation(education.filter((_, i) => i !== index));
  };

  // 更新教育经历
  const updateEducation = (index: number, field: string, value: string) => {
    const newEducation = [...education];
    newEducation[index] = { ...newEducation[index], [field]: value };
    setEducation(newEducation);
  };

  // 添加经历
  const addExperience = () => {
<<<<<<< HEAD
    setExperiences([
      ...experiences,
      {
        type: "实习",
        company: "",
        role: "",
        time: "",
        description: "",
      },
    ]);
=======
    setExperiences([...experiences, { 
      type: "实习", 
      company: "", 
      role: "", 
      time: "", 
      description: "" 
    }]);
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
  };

  // 删除经历
  const removeExperience = (index: number) => {
    setExperiences(experiences.filter((_, i) => i !== index));
  };

  // 更新经历
  const updateExperience = (index: number, field: string, value: string) => {
    const newExperiences = [...experiences];
    newExperiences[index] = { ...newExperiences[index], [field]: value };
    setExperiences(newExperiences);
  };

  // 添加荣誉
  const addHonor = () => {
    setHonors([...honors, ""]);
  };

  // 删除荣誉
  const removeHonor = (index: number) => {
    setHonors(honors.filter((_, i) => i !== index));
  };

  // 更新荣誉
  const updateHonor = (index: number, value: string) => {
    const newHonors = [...honors];
    newHonors[index] = value;
    setHonors(newHonors);
  };

  // 下一步
<<<<<<< HEAD
  const handleNext = async () => {
    if (currentStep < STEPS.length - 1) {
      setCurrentStep(currentStep + 1);
    } else {
      // 完成，同步到后端并跳转
      setIsCompleted(true);
      await syncToBackend();
      setTimeout(() => {
        router.push("/resume");
=======
  const handleNext = () => {
    if (currentStep < STEPS.length - 1) {
      setCurrentStep(currentStep + 1);
    } else {
      // 完成，保存数据并跳转到JD输入页面
      const userData = {
        basicInfo,
        education,
        experiences,
        honors: honors.filter(h => h.trim() !== ""),
      };
      localStorage.setItem("userProfile", JSON.stringify(userData));
      setIsCompleted(true);
      setTimeout(() => {
        router.push("/jd-input");
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
      }, 1500);
    }
  };

  // 上一步
  const handlePrev = () => {
    if (currentStep > 0) {
      setCurrentStep(currentStep - 1);
    }
  };

  // 检查当前步骤是否可以继续
  const canProceed = () => {
    switch (currentStep) {
      case 0: // 基本信息
<<<<<<< HEAD
        return (
          basicInfo.name.trim() !== "" &&
          basicInfo.phone.trim() !== "" &&
          basicInfo.email.trim() !== ""
        );
      case 1: // 教育背景
        return education.every(
          (edu) =>
            edu.school.trim() !== "" &&
            edu.major.trim() !== "" &&
            edu.time.trim() !== ""
        );
      case 2: // 项目/实习经历
        return experiences.every(
          (exp) =>
            exp.company.trim() !== "" &&
            exp.role.trim() !== "" &&
            exp.time.trim() !== ""
=======
        return basicInfo.name.trim() !== "" && 
               basicInfo.phone.trim() !== "" && 
               basicInfo.email.trim() !== "";
      case 1: // 教育背景
        return education.every(edu => 
          edu.school.trim() !== "" && 
          edu.major.trim() !== "" && 
          edu.time.trim() !== ""
        );
      case 2: // 项目/实习经历
        return experiences.every(exp => 
          exp.company.trim() !== "" && 
          exp.role.trim() !== "" && 
          exp.time.trim() !== ""
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
        );
      case 3: // 荣誉奖项
        return true; // 荣誉可选
      default:
        return false;
    }
  };

<<<<<<< HEAD
  // 处理用户切换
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
              type: exp.type || "实习",
              company: exp.company || "",
              role: exp.role || "",
              time: exp.time || "",
              description: exp.description || exp.raw_input || "",
            }))
          : [
              {
                type: "实习",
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
    setCurrentStep(0);
  };

=======
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
  // 渲染步骤指示器
  const renderStepIndicator = () => (
    <div className="flex items-center justify-center mb-8">
      {STEPS.map((step, index) => {
        const Icon = step.icon;
        const isActive = index === currentStep;
        const isCompleted = index < currentStep;
<<<<<<< HEAD

        return (
          <div key={step.id} className="flex items-center">
            <div
              className={`flex items-center gap-2 px-4 py-2 rounded-full transition-all ${
                isActive
                  ? "bg-blue-600 text-white"
                  : isCompleted
                  ? "bg-green-100 text-green-700"
                  : "bg-slate-100 text-slate-500"
              }`}
            >
              <Icon className="w-4 h-4" />
              <span className="text-sm font-medium hidden sm:inline">
                {step.title}
              </span>
            </div>
            {index < STEPS.length - 1 && (
              <div
                className={`w-8 h-0.5 mx-2 ${
                  isCompleted ? "bg-green-400" : "bg-slate-200"
                }`}
              />
=======
        
        return (
          <div key={step.id} className="flex items-center">
            <div 
              className={`flex items-center gap-2 px-4 py-2 rounded-full transition-all ${
                isActive 
                  ? "bg-blue-600 text-white" 
                  : isCompleted 
                    ? "bg-green-100 text-green-700" 
                    : "bg-slate-100 text-slate-500"
              }`}
            >
              <Icon className="w-4 h-4" />
              <span className="text-sm font-medium hidden sm:inline">{step.title}</span>
            </div>
            {index < STEPS.length - 1 && (
              <div className={`w-8 h-0.5 mx-2 ${
                isCompleted ? "bg-green-400" : "bg-slate-200"
              }`} />
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
            )}
          </div>
        );
      })}
    </div>
  );

  // 渲染基本信息步骤
  const renderBasicStep = () => (
    <div className="space-y-6">
      <div className="text-center mb-8">
<<<<<<< HEAD
        <h2 className="text-2xl font-bold text-slate-900 mb-2">
          让我们先认识一下
        </h2>
        <p className="text-slate-600">
          请填写你的基本信息，方便我们为你生成简历
        </p>
      </div>

=======
        <h2 className="text-2xl font-bold text-slate-900 mb-2">让我们先认识一下</h2>
        <p className="text-slate-600">请填写你的基本信息，方便我们为你生成简历</p>
      </div>
      
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
      <div className="space-y-4">
        <div>
          <label className="block text-sm font-medium text-slate-700 mb-2">
            <User className="w-4 h-4 inline mr-1" />
<<<<<<< HEAD
            姓名 *
=======
            姓名
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
          </label>
          <Input
            placeholder="请输入你的姓名"
            value={basicInfo.name}
<<<<<<< HEAD
            onChange={(e) =>
              setBasicInfo({ ...basicInfo, name: e.target.value })
            }
            className="h-12"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-700 mb-2">
            <Phone className="w-4 h-4 inline mr-1" />
            电话 *
=======
            onChange={(e) => setBasicInfo({ ...basicInfo, name: e.target.value })}
            className="h-12"
          />
        </div>
        
        <div>
          <label className="block text-sm font-medium text-slate-700 mb-2">
            <Phone className="w-4 h-4 inline mr-1" />
            电话
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
          </label>
          <Input
            placeholder="请输入你的手机号码"
            value={basicInfo.phone}
<<<<<<< HEAD
            onChange={(e) =>
              setBasicInfo({ ...basicInfo, phone: e.target.value })
            }
            className="h-12"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-700 mb-2">
            <Mail className="w-4 h-4 inline mr-1" />
            邮箱 *
=======
            onChange={(e) => setBasicInfo({ ...basicInfo, phone: e.target.value })}
            className="h-12"
          />
        </div>
        
        <div>
          <label className="block text-sm font-medium text-slate-700 mb-2">
            <Mail className="w-4 h-4 inline mr-1" />
            邮箱
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
          </label>
          <Input
            placeholder="请输入你的邮箱地址"
            type="email"
            value={basicInfo.email}
<<<<<<< HEAD
            onChange={(e) =>
              setBasicInfo({ ...basicInfo, email: e.target.value })
            }
=======
            onChange={(e) => setBasicInfo({ ...basicInfo, email: e.target.value })}
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
            className="h-12"
          />
        </div>
      </div>
<<<<<<< HEAD

      {!canProceed() && (
        <div className="bg-blue-50 p-4 rounded-lg">
          <p className="text-sm text-blue-700">
            请填写所有必填字段后才能继续
          </p>
        </div>
      )}
=======
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
    </div>
  );

  // 渲染教育背景步骤
  const renderEducationStep = () => (
    <div className="space-y-6">
      <div className="text-center mb-8">
<<<<<<< HEAD
        <h2 className="text-2xl font-bold text-slate-900 mb-2">
          你的教育背景
        </h2>
        <p className="text-slate-600">
          填写你的学历信息，支持多段教育经历
        </p>
      </div>

=======
        <h2 className="text-2xl font-bold text-slate-900 mb-2">你的教育背景</h2>
        <p className="text-slate-600">填写你的学历信息，支持多段教育经历</p>
      </div>
      
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
      <div className="space-y-4">
        {education.map((edu, index) => (
          <Card key={index} className="p-4 relative">
            {education.length > 1 && (
              <button
                onClick={() => removeEducation(index)}
                className="absolute top-2 right-2 p-1 hover:bg-slate-100 rounded-full"
              >
                <X className="w-4 h-4 text-slate-400" />
              </button>
            )}
            <div className="grid gap-4">
              <div>
<<<<<<< HEAD
                <label className="block text-sm font-medium text-slate-700 mb-2">
                  学校名称 *
                </label>
                <Input
                  placeholder="例如：北京大学"
                  value={edu.school}
                  onChange={(e) =>
                    updateEducation(index, "school", e.target.value)
                  }
=======
                <label className="block text-sm font-medium text-slate-700 mb-2">学校名称</label>
                <Input
                  placeholder="例如：北京大学"
                  value={edu.school}
                  onChange={(e) => updateEducation(index, "school", e.target.value)}
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
                />
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
<<<<<<< HEAD
                  <label className="block text-sm font-medium text-slate-700 mb-2">
                    专业 *
                  </label>
                  <Input
                    placeholder="例如：计算机科学"
                    value={edu.major}
                    onChange={(e) =>
                      updateEducation(index, "major", e.target.value)
                    }
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-2">
                    学历
                  </label>
                  <select
                    value={edu.degree}
                    onChange={(e) =>
                      updateEducation(index, "degree", e.target.value)
                    }
                    className="w-full h-10 px-3 rounded-md border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500"
                  >
                    {DEGREES.map((d) => (
                      <option key={d} value={d}>
                        {d}
                      </option>
=======
                  <label className="block text-sm font-medium text-slate-700 mb-2">专业</label>
                  <Input
                    placeholder="例如：计算机科学"
                    value={edu.major}
                    onChange={(e) => updateEducation(index, "major", e.target.value)}
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-2">学历</label>
                  <select
                    value={edu.degree}
                    onChange={(e) => updateEducation(index, "degree", e.target.value)}
                    className="w-full h-10 px-3 rounded-md border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500"
                  >
                    {DEGREES.map((d) => (
                      <option key={d} value={d}>{d}</option>
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
                    ))}
                  </select>
                </div>
              </div>
              <div>
<<<<<<< HEAD
                <label className="block text-sm font-medium text-slate-700 mb-2">
                  时间段 *
                </label>
                <DateRangePicker
                  value={edu.time}
                  onChange={(value) => updateEducation(index, "time", value)}
                  placeholder="例如：2020.09 - 2024.06"
=======
                <label className="block text-sm font-medium text-slate-700 mb-2">时间段</label>
                <Input
                  placeholder="例如：2020.09 - 2024.06"
                  value={edu.time}
                  onChange={(e) => updateEducation(index, "time", e.target.value)}
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
                />
              </div>
            </div>
          </Card>
        ))}
<<<<<<< HEAD

=======
        
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
        <Button
          type="button"
          variant="outline"
          onClick={addEducation}
          className="w-full"
        >
          <Plus className="w-4 h-4 mr-2" />
          添加教育经历
        </Button>
      </div>
    </div>
  );

  // 渲染项目/实习经历步骤
  const renderExperienceStep = () => (
    <div className="space-y-6">
      <div className="text-center mb-8">
<<<<<<< HEAD
        <h2 className="text-2xl font-bold text-slate-900 mb-2">
          项目与实习经历
        </h2>
        <p className="text-slate-600">填写你的实践经历，AI会帮你深度挖掘亮点</p>
      </div>

=======
        <h2 className="text-2xl font-bold text-slate-900 mb-2">项目与实习经历</h2>
        <p className="text-slate-600">填写你的实践经历，AI会帮你深度挖掘亮点</p>
      </div>
      
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
      <div className="space-y-4">
        {experiences.map((exp, index) => (
          <Card key={index} className="p-4 relative">
            {experiences.length > 1 && (
              <button
                onClick={() => removeExperience(index)}
                className="absolute top-2 right-2 p-1 hover:bg-slate-100 rounded-full"
              >
                <X className="w-4 h-4 text-slate-400" />
              </button>
            )}
            <div className="grid gap-4">
              <div className="flex gap-4">
<<<<<<< HEAD
                <div className="w-1/3">
                  <label className="block text-sm font-medium text-slate-700 mb-2">
                    类型
                  </label>
                  <select
                    value={exp.type}
                    onChange={(e) =>
                      updateExperience(index, "type", e.target.value)
                    }
                    className="w-full h-10 px-3 rounded-md border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500"
                  >
                    {EXP_TYPES.map((t) => (
                      <option key={t} value={t}>
                        {t}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="flex-1">
                  <label className="block text-sm font-medium text-slate-700 mb-2">
                    {exp.type === "实习" ? "公司/组织 *" : "项目名称 *"}
                  </label>
                  <Input
                    placeholder={
                      exp.type === "实习" ? "例如：字节跳动" : "例如：校园二手交易平台"
                    }
                    value={exp.company}
                    onChange={(e) =>
                      updateExperience(index, "company", e.target.value)
                    }
=======
                <div className="flex-1">
                  <label className="block text-sm font-medium text-slate-700 mb-2">类型</label>
                  <select
                    value={exp.type}
                    onChange={(e) => updateExperience(index, "type", e.target.value)}
                    className="w-full h-10 px-3 rounded-md border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500"
                  >
                    <option value="实习">实习</option>
                    <option value="项目">项目</option>
                    <option value="兼职">兼职</option>
                    <option value="社团">社团</option>
                    <option value="科研">科研</option>
                  </select>
                </div>
                <div className="flex-[2]">
                  <label className="block text-sm font-medium text-slate-700 mb-2">
                    {exp.type === "实习" ? "公司/组织" : "项目名称"}
                  </label>
                  <Input
                    placeholder={exp.type === "实习" ? "例如：字节跳动" : "例如：校园二手交易平台"}
                    value={exp.company}
                    onChange={(e) => updateExperience(index, "company", e.target.value)}
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
<<<<<<< HEAD
                  <label className="block text-sm font-medium text-slate-700 mb-2">
                    职位/角色 *
                  </label>
                  <Input
                    placeholder="例如：产品运营实习生"
                    value={exp.role}
                    onChange={(e) =>
                      updateExperience(index, "role", e.target.value)
                    }
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-2">
                    时间段 *
                  </label>
                  <DateRangePicker
                    value={exp.time}
                    onChange={(value) => updateExperience(index, "time", value)}
                    placeholder="例如：2024.06 - 2024.09"
=======
                  <label className="block text-sm font-medium text-slate-700 mb-2">职位/角色</label>
                  <Input
                    placeholder="例如：产品运营实习生"
                    value={exp.role}
                    onChange={(e) => updateExperience(index, "role", e.target.value)}
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-slate-700 mb-2">时间段</label>
                  <Input
                    placeholder="例如：2024.06 - 2024.09"
                    value={exp.time}
                    onChange={(e) => updateExperience(index, "time", e.target.value)}
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
                  />
                </div>
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-2">
<<<<<<< HEAD
                  经历描述{" "}
                  <span className="text-slate-400 font-normal">
                    （选填，AI会帮你优化）
                  </span>
=======
                  经历描述 <span className="text-slate-400 font-normal">（选填，AI会帮你优化）</span>
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
                </label>
                <Textarea
                  placeholder="简单描述你做了什么，取得了什么成果..."
                  value={exp.description}
<<<<<<< HEAD
                  onChange={(e) =>
                    updateExperience(index, "description", e.target.value)
                  }
=======
                  onChange={(e) => updateExperience(index, "description", e.target.value)}
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
                  rows={3}
                />
              </div>
            </div>
          </Card>
        ))}
<<<<<<< HEAD

=======
        
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
        <Button
          type="button"
          variant="outline"
          onClick={addExperience}
          className="w-full"
        >
          <Plus className="w-4 h-4 mr-2" />
          添加经历
        </Button>
      </div>
    </div>
  );

  // 渲染荣誉奖项步骤
  const renderHonorsStep = () => (
    <div className="space-y-6">
      <div className="text-center mb-8">
        <h2 className="text-2xl font-bold text-slate-900 mb-2">荣誉与奖项</h2>
<<<<<<< HEAD
        <p className="text-slate-600">
          填写你获得的荣誉、奖项、证书等（选填）
        </p>
      </div>

=======
        <p className="text-slate-600">填写你获得的荣誉、奖项、证书等（选填）</p>
      </div>
      
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
      <div className="space-y-4">
        {honors.map((honor, index) => (
          <div key={index} className="flex gap-2">
            <Input
              placeholder="例如：国家奖学金、挑战杯金奖、CFA证书..."
              value={honor}
              onChange={(e) => updateHonor(index, e.target.value)}
            />
            {honors.length > 1 && (
              <button
                onClick={() => removeHonor(index)}
                className="p-2 hover:bg-slate-100 rounded-md"
              >
                <X className="w-4 h-4 text-slate-400" />
              </button>
            )}
          </div>
        ))}
<<<<<<< HEAD

=======
        
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
        <Button
          type="button"
          variant="outline"
          onClick={addHonor}
          className="w-full"
        >
          <Plus className="w-4 h-4 mr-2" />
          添加荣誉
        </Button>
      </div>
<<<<<<< HEAD

=======
      
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
      <div className="bg-blue-50 p-4 rounded-lg">
        <p className="text-sm text-blue-700">
          <Sparkles className="w-4 h-4 inline mr-1" />
          提示：填写完这些信息后，AI会根据你的经历进行深度访谈，挖掘更多亮点！
        </p>
      </div>
    </div>
  );

  // 渲染完成状态
  const renderCompleted = () => (
<<<<<<< HEAD
    <motion.div
=======
    <motion.div 
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
      initial={{ opacity: 0, scale: 0.9 }}
      animate={{ opacity: 1, scale: 1 }}
      className="text-center py-12"
    >
      <div className="w-20 h-20 bg-green-100 rounded-full flex items-center justify-center mx-auto mb-6">
        <CheckCircle className="w-10 h-10 text-green-600" />
      </div>
<<<<<<< HEAD
      <h2 className="text-2xl font-bold text-slate-900 mb-2">
        信息收集完成！
      </h2>
      <p className="text-slate-600 mb-6">正在为你准备简历生成...</p>
      {isSyncing && (
        <p className="text-sm text-slate-500">正在同步数据到服务器...</p>
      )}
=======
      <h2 className="text-2xl font-bold text-slate-900 mb-2">信息收集完成！</h2>
      <p className="text-slate-600 mb-6">正在为你准备简历生成...</p>
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
    </motion.div>
  );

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
<<<<<<< HEAD
          <div className="flex items-center gap-4">
            <UserSelector
              currentUserId={userId}
              onUserChange={handleUserChange}
            />
            <Badge variant="secondary">第一部分 · 信息录入</Badge>
          </div>
=======
          <Badge variant="secondary">信息录入</Badge>
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
        </div>
      </header>

      {/* Main Content */}
      <main className="py-8 px-4">
        <div className="max-w-2xl mx-auto">
          {!isCompleted && renderStepIndicator()}
<<<<<<< HEAD

=======
          
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
          <AnimatePresence mode="wait">
            {isCompleted ? (
              <motion.div
                key="completed"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
              >
                {renderCompleted()}
              </motion.div>
            ) : (
              <motion.div
                key={currentStep}
                initial={{ opacity: 0, x: 20 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -20 }}
                transition={{ duration: 0.3 }}
              >
                <Card className="p-6 md:p-8">
                  {currentStep === 0 && renderBasicStep()}
                  {currentStep === 1 && renderEducationStep()}
                  {currentStep === 2 && renderExperienceStep()}
                  {currentStep === 3 && renderHonorsStep()}
<<<<<<< HEAD

=======
                  
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
                  {/* Navigation Buttons */}
                  <div className="flex justify-between mt-8 pt-6 border-t">
                    <Button
                      variant="outline"
                      onClick={handlePrev}
                      disabled={currentStep === 0}
                    >
                      <ChevronLeft className="w-4 h-4 mr-2" />
                      上一步
                    </Button>
<<<<<<< HEAD

=======
                    
>>>>>>> df4f1e6acdb38c220312d80701c674b64060b7b7
                    <Button
                      onClick={handleNext}
                      disabled={!canProceed()}
                      className="bg-blue-600 hover:bg-blue-700"
                    >
                      {currentStep === STEPS.length - 1 ? (
                        <>
                          完成，开始AI访谈
                          <Sparkles className="w-4 h-4 ml-2" />
                        </>
                      ) : (
                        <>
                          下一步
                          <ChevronRight className="w-4 h-4 ml-2" />
                        </>
                      )}
                    </Button>
                  </div>
                </Card>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </main>
    </div>
  );
}
