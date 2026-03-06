"use client";

import { useState } from "react";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Separator } from "@/components/ui/separator";
import { DateRangePicker } from "@/components/ui/date-range-picker";
import {
  ChevronDown,
  ChevronUp,
  User,
  GraduationCap,
  Briefcase,
  Award,
  Plus,
  X,
  Save,
} from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import type { BasicInfo, Education, Experience } from "@/types";

interface ProfilePanelProps {
  basicInfo: BasicInfo;
  education: Education[];
  experiences: Experience[];
  honors: string[];
  skills: string[];
  onUpdateBasicInfo: (info: BasicInfo) => void;
  onUpdateEducation: (education: Education[]) => void;
  onUpdateExperiences: (experiences: Experience[]) => void;
  onUpdateHonors: (honors: string[]) => void;
  onUpdateSkills: (skills: string[]) => void;
}

const DEGREES = ["高中", "大专", "本科", "硕士", "博士"];
const EXP_TYPES = ["实习", "项目", "兼职", "社团", "科研"];

export default function ProfilePanel({
  basicInfo,
  education,
  experiences,
  honors,
  skills,
  onUpdateBasicInfo,
  onUpdateEducation,
  onUpdateExperiences,
  onUpdateHonors,
  onUpdateSkills,
}: ProfilePanelProps) {
  const [isExpanded, setIsExpanded] = useState(false);
  const [activeTab, setActiveTab] = useState("basic");
  const [isSaving, setIsSaving] = useState(false);

  const handleSave = async () => {
    setIsSaving(true);
    await new Promise(resolve => setTimeout(resolve, 500));
    setIsSaving(false);
  };

  const addEducation = () => {
    onUpdateEducation([...education, { school: "", major: "", degree: "本科", time: "" }]);
  };

  const removeEducation = (index: number) => {
    onUpdateEducation(education.filter((_, i) => i !== index));
  };

  const updateEducation = (index: number, field: string, value: string) => {
    const newEducation = [...education];
    newEducation[index] = { ...newEducation[index], [field]: value };
    onUpdateEducation(newEducation);
  };

  const addExperience = () => {
    onUpdateExperiences([
      ...experiences,
      {
        id: `exp_${Date.now()}`,
        type: "internship",
        company: "",
        role: "",
        time: "",
        raw_input: "",
        description: "",
        tags: [],
      },
    ]);
  };

  const removeExperience = (index: number) => {
    onUpdateExperiences(experiences.filter((_, i) => i !== index));
  };

  const updateExperience = (index: number, field: string, value: string | string[]) => {
    const newExperiences = [...experiences];
    newExperiences[index] = { ...newExperiences[index], [field]: value };
    onUpdateExperiences(newExperiences);
  };

  const addHonor = () => {
    onUpdateHonors([...honors, ""]);
  };

  const removeHonor = (index: number) => {
    onUpdateHonors(honors.filter((_, i) => i !== index));
  };

  const updateHonor = (index: number, value: string) => {
    const newHonors = [...honors];
    newHonors[index] = value;
    onUpdateHonors(newHonors);
  };

  const addSkill = () => {
    onUpdateSkills([...skills, ""]);
  };

  const removeSkill = (index: number) => {
    onUpdateSkills(skills.filter((_, i) => i !== index));
  };

  const updateSkill = (index: number, value: string) => {
    const newSkills = [...skills];
    newSkills[index] = value;
    onUpdateSkills(newSkills);
  };

  return (
    <Card className="border-2 border-blue-200 bg-gradient-to-br from-blue-50 to-white">
      <div
        className="flex items-center justify-between p-4 cursor-pointer hover:bg-blue-50/50 transition-colors"
        onClick={() => setIsExpanded(!isExpanded)}
      >
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 bg-blue-600 rounded-lg flex items-center justify-center">
            <User className="w-5 h-5 text-white" />
          </div>
          <div>
            <h3 className="font-semibold text-slate-900">个人信息库</h3>
            <p className="text-sm text-slate-500">
              {education.length} 段教育 · {experiences.length} 段经历 · {skills.length} 项技能
            </p>
          </div>
        </div>
        <Button variant="ghost" size="sm">
          {isExpanded ? <ChevronUp className="w-5 h-5" /> : <ChevronDown className="w-5 h-5" />}
        </Button>
      </div>

      <AnimatePresence>
        {isExpanded && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.3 }}
          >
            <div className="p-4 pt-0">
              <Tabs value={activeTab} onValueChange={setActiveTab} className="w-full">
                <TabsList className="grid w-full grid-cols-4 h-auto">
                  <TabsTrigger value="basic" className="gap-2">
                    <User className="w-4 h-4" />
                    基本信息
                  </TabsTrigger>
                  <TabsTrigger value="education" className="gap-2">
                    <GraduationCap className="w-4 h-4" />
                    教育背景
                  </TabsTrigger>
                  <TabsTrigger value="experience" className="gap-2">
                    <Briefcase className="w-4 h-4" />
                    经历库
                  </TabsTrigger>
                  <TabsTrigger value="honors" className="gap-2">
                    <Award className="w-4 h-4" />
                    荣誉技能
                  </TabsTrigger>
                </TabsList>

                <TabsContent value="basic" className="space-y-4 mt-4">
                  <div className="grid gap-4">
                    <div>
                      <label className="block text-sm font-medium text-slate-700 mb-2">
                        姓名
                      </label>
                      <Input
                        placeholder="请输入姓名"
                        value={basicInfo.name}
                        onChange={(e) => onUpdateBasicInfo({ ...basicInfo, name: e.target.value })}
                      />
                    </div>
                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <label className="block text-sm font-medium text-slate-700 mb-2">
                          电话
                        </label>
                        <Input
                          placeholder="请输入电话"
                          value={basicInfo.phone}
                          onChange={(e) => onUpdateBasicInfo({ ...basicInfo, phone: e.target.value })}
                        />
                      </div>
                      <div>
                        <label className="block text-sm font-medium text-slate-700 mb-2">
                          邮箱
                        </label>
                        <Input
                          placeholder="请输入邮箱"
                          type="email"
                          value={basicInfo.email}
                          onChange={(e) => onUpdateBasicInfo({ ...basicInfo, email: e.target.value })}
                        />
                      </div>
                    </div>
                  </div>
                </TabsContent>

                <TabsContent value="education" className="space-y-4 mt-4">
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
                          <label className="block text-sm font-medium text-slate-700 mb-2">
                            学校名称
                          </label>
                          <Input
                            placeholder="例如：北京大学"
                            value={edu.school}
                            onChange={(e) => updateEducation(index, "school", e.target.value)}
                          />
                        </div>
                        <div className="grid grid-cols-2 gap-4">
                          <div>
                            <label className="block text-sm font-medium text-slate-700 mb-2">
                              专业
                            </label>
                            <Input
                              placeholder="例如：计算机科学"
                              value={edu.major}
                              onChange={(e) => updateEducation(index, "major", e.target.value)}
                            />
                          </div>
                          <div>
                            <label className="block text-sm font-medium text-slate-700 mb-2">
                              学历
                            </label>
                            <select
                              value={edu.degree}
                              onChange={(e) => updateEducation(index, "degree", e.target.value)}
                              className="w-full h-10 px-3 rounded-md border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500"
                            >
                              {DEGREES.map((d) => (
                                <option key={d} value={d}>
                                  {d}
                                </option>
                              ))}
                            </select>
                          </div>
                        </div>
                        <div>
                          <label className="block text-sm font-medium text-slate-700 mb-2">
                            时间段
                          </label>
                          <DateRangePicker
                            value={edu.time}
                            onChange={(value) => updateEducation(index, "time", value)}
                            placeholder="例如：2020.09 - 2024.06"
                          />
                        </div>
                      </div>
                    </Card>
                  ))}
                  <Button
                    type="button"
                    variant="outline"
                    onClick={addEducation}
                    className="w-full"
                  >
                    <Plus className="w-4 h-4 mr-2" />
                    添加教育经历
                  </Button>
                </TabsContent>

                <TabsContent value="experience" className="space-y-4 mt-4">
                  {experiences.map((exp, index) => (
                    <Card key={exp.id} className="p-4 relative">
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
                          <div className="w-1/3">
                            <label className="block text-sm font-medium text-slate-700 mb-2">
                              类型
                            </label>
                            <select
                              value={exp.type}
                              onChange={(e) => updateExperience(index, "type", e.target.value)}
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
                              {exp.type === "实习" ? "公司/组织" : "项目名称"}
                            </label>
                            <Input
                              placeholder={
                                exp.type === "实习" ? "例如：字节跳动" : "例如：校园二手交易平台"
                              }
                              value={exp.company}
                              onChange={(e) => updateExperience(index, "company", e.target.value)}
                            />
                          </div>
                        </div>
                        <div className="grid grid-cols-2 gap-4">
                          <div>
                            <label className="block text-sm font-medium text-slate-700 mb-2">
                              职位/角色
                            </label>
                            <Input
                              placeholder="例如：产品运营实习生"
                              value={exp.role}
                              onChange={(e) => updateExperience(index, "role", e.target.value)}
                            />
                          </div>
                          <div>
                            <label className="block text-sm font-medium text-slate-700 mb-2">
                              时间段
                            </label>
                            <DateRangePicker
                              value={exp.time}
                              onChange={(value) => updateExperience(index, "time", value)}
                              placeholder="例如：2024.06 - 2024.09"
                            />
                          </div>
                        </div>
                        <div>
                          <label className="block text-sm font-medium text-slate-700 mb-2">
                            经历描述
                          </label>
                          <Textarea
                            placeholder="简单描述你做了什么，取得了什么成果..."
                            value={exp.description}
                            onChange={(e) => updateExperience(index, "description", e.target.value)}
                            rows={3}
                          />
                        </div>
                      </div>
                    </Card>
                  ))}
                  <Button
                    type="button"
                    variant="outline"
                    onClick={addExperience}
                    className="w-full"
                  >
                    <Plus className="w-4 h-4 mr-2" />
                    添加经历
                  </Button>
                </TabsContent>

                <TabsContent value="honors" className="space-y-4 mt-4">
                  <div>
                    <label className="block text-sm font-medium text-slate-700 mb-2">
                      荣誉奖项
                    </label>
                    <div className="space-y-2">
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
                  </div>

                  <Separator />

                  <div>
                    <label className="block text-sm font-medium text-slate-700 mb-2">
                      技能标签
                    </label>
                    <div className="space-y-2">
                      {skills.map((skill, index) => (
                        <div key={index} className="flex gap-2">
                          <Input
                            placeholder="例如：Python、数据分析、项目管理..."
                            value={skill}
                            onChange={(e) => updateSkill(index, e.target.value)}
                          />
                          {skills.length > 1 && (
                            <button
                              onClick={() => removeSkill(index)}
                              className="p-2 hover:bg-slate-100 rounded-md"
                            >
                              <X className="w-4 h-4 text-slate-400" />
                            </button>
                          )}
                        </div>
                      ))}
                      <Button
                        type="button"
                        variant="outline"
                        onClick={addSkill}
                        className="w-full"
                      >
                        <Plus className="w-4 h-4 mr-2" />
                        添加技能
                      </Button>
                    </div>
                  </div>
                </TabsContent>
              </Tabs>

              <div className="flex justify-end mt-4 pt-4 border-t">
                <Button
                  onClick={handleSave}
                  disabled={isSaving}
                  className="bg-blue-600 hover:bg-blue-700"
                >
                  {isSaving ? (
                    <>保存中...</>
                  ) : (
                    <>
                      <Save className="w-4 h-4 mr-2" />
                      保存更改
                    </>
                  )}
                </Button>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </Card>
  );
}
