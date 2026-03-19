"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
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
  CheckCircle,
  Loader2,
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
  onSave?: () => Promise<void>;
  autoSave?: boolean;
  autoSaveDelay?: number;
}

const DEGREES = ["楂樹腑", "澶т笓", "鏈", "纭曞＋", "鍗氬＋"];
const EXP_TYPES = ["瀹炰範", "椤圭洰", "鍏艰亴", "绀惧洟", "绉戠爺"];

type SaveStatus = "idle" | "saving" | "saved" | "error";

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
  onSave,
  autoSave = true,
  autoSaveDelay = 1000,
}: ProfilePanelProps) {
  const [isExpanded, setIsExpanded] = useState(false);
  
  const [saveStatus, setSaveStatus] = useState<SaveStatus>("idle");
  const saveTimeoutRef = useRef<NodeJS.Timeout | null>(null);

  const performSave = useCallback(async () => {
    if (!onSave) return;
    
    setSaveStatus("saving");
    try {
      await onSave();
      setSaveStatus("saved");
      setTimeout(() => setSaveStatus("idle"), 2000);
    } catch {
      setSaveStatus("error");
      setTimeout(() => setSaveStatus("idle"), 3000);
    }
  }, [onSave]);

  useEffect(() => {
    if (!autoSave || !onSave) return;

    if (saveTimeoutRef.current) {
      clearTimeout(saveTimeoutRef.current);
    }

    saveTimeoutRef.current = setTimeout(() => {
      performSave();
    }, autoSaveDelay);

    return () => {
      if (saveTimeoutRef.current) {
        clearTimeout(saveTimeoutRef.current);
      }
    };
  }, [basicInfo, education, experiences, honors, skills, autoSave, autoSaveDelay, performSave, onSave]);

  const handleManualSave = async () => {
    await performSave();
  };

  const getSaveStatusBadge = () => {
    switch (saveStatus) {
      case "saving":
        return (
          <Badge variant="secondary" className="gap-1">
            <Loader2 className="w-3 h-3 animate-spin" />
            淇濆瓨涓?          </Badge>
        );
      case "saved":
        return (
          <Badge variant="secondary" className="bg-green-100 text-green-700 gap-1">
            <CheckCircle className="w-3 h-3" />
            宸蹭繚瀛?          </Badge>
        );
      case "error":
        return (
          <Badge variant="destructive" className="gap-1">
            淇濆瓨澶辫触
          </Badge>
        );
      default:
        return null;
    }
  };

  const addEducation = () => {
    onUpdateEducation([...education, { school: "", major: "", degree: "鏈", time: "" }]);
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
            <div className="flex items-center gap-2">
              <h3 className="font-semibold text-slate-900">涓汉淇℃伅搴?/h3>
              {getSaveStatusBadge()}
            </div>
            <p className="text-sm text-slate-500">
              {education.length} 娈垫暀鑲?路 {experiences.length} 娈电粡鍘?路 {skills.filter(s => s.trim()).length} 椤规妧鑳?            </p>
          </div>
        </div>
        <Button variant="ghost" size="sm" onClick={(e) => { e.stopPropagation(); setIsExpanded(!isExpanded); }}>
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
                    鍩烘湰淇℃伅
                  </TabsTrigger>
                  <TabsTrigger value="education" className="gap-2">
                    <GraduationCap className="w-4 h-4" />
                    鏁欒偛鑳屾櫙
                  </TabsTrigger>
                  <TabsTrigger value="experience" className="gap-2">
                    <Briefcase className="w-4 h-4" />
                    缁忓巻搴?                  </TabsTrigger>
                  <TabsTrigger value="honors" className="gap-2">
                    <Award className="w-4 h-4" />
                    鑽ｈ獕鎶€鑳?                  </TabsTrigger>
                </TabsList>

                <div className="space-y-4"><div className="flex items-center gap-2 text-lg font-semibold text-slate-900 border-b pb-2"><User className="w-5 h-5" />基本信息</div>
                  <div className="grid gap-4">
                    <div>
                      <label className="block text-sm font-medium text-slate-700 mb-2">
                        濮撳悕 <span className="text-red-500">*</span>
                      </label>
                      <Input
                        placeholder="璇疯緭鍏ュ鍚?
                        value={basicInfo.name}
                        onChange={(e) => onUpdateBasicInfo({ ...basicInfo, name: e.target.value })}
                      />
                    </div>
                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <label className="block text-sm font-medium text-slate-700 mb-2">
                          鐢佃瘽 <span className="text-red-500">*</span>
                        </label>
                        <Input
                          placeholder="璇疯緭鍏ョ數璇?
                          value={basicInfo.phone}
                          onChange={(e) => onUpdateBasicInfo({ ...basicInfo, phone: e.target.value })}
                        />
                      </div>
                      <div>
                        <label className="block text-sm font-medium text-slate-700 mb-2">
                          閭 <span className="text-red-500">*</span>
                        </label>
                        <Input
                          placeholder="璇疯緭鍏ラ偖绠?
                          type="email"
                          value={basicInfo.email}
                          onChange={(e) => onUpdateBasicInfo({ ...basicInfo, email: e.target.value })}
                        />
                      </div>
                    </div>
                  </div>
                </div><div className="space-y-4"><div className="flex items-center gap-2 text-lg font-semibold text-slate-900 border-b pb-2"><GraduationCap className="w-5 h-5" />教育背景</div>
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
                            瀛︽牎鍚嶇О <span className="text-red-500">*</span>
                          </label>
                          <Input
                            placeholder="渚嬪锛氬寳浜ぇ瀛?
                            value={edu.school}
                            onChange={(e) => updateEducation(index, "school", e.target.value)}
                          />
                        </div>
                        <div className="grid grid-cols-2 gap-4">
                          <div>
                            <label className="block text-sm font-medium text-slate-700 mb-2">
                              涓撲笟 <span className="text-red-500">*</span>
                            </label>
                            <Input
                              placeholder="渚嬪锛氳绠楁満绉戝"
                              value={edu.major}
                              onChange={(e) => updateEducation(index, "major", e.target.value)}
                            />
                          </div>
                          <div>
                            <label className="block text-sm font-medium text-slate-700 mb-2">
                              瀛﹀巻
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
                            鏃堕棿娈?<span className="text-red-500">*</span>
                          </label>
                          <DateRangePicker
                            value={edu.time}
                            onChange={(value) => updateEducation(index, "time", value)}
                            placeholder="渚嬪锛?020.09 - 2024.06"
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
                    娣诲姞鏁欒偛缁忓巻
                  </Button>
                </div><div className="space-y-4"><div className="flex items-center gap-2 text-lg font-semibold text-slate-900 border-b pb-2"><Briefcase className="w-5 h-5" />经历库</div>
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
                              绫诲瀷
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
                              {exp.type === "瀹炰範" ? "鍏徃/缁勭粐" : "椤圭洰鍚嶇О"} <span className="text-red-500">*</span>
                            </label>
                            <Input
                              placeholder={
                                exp.type === "瀹炰範" ? "渚嬪锛氬瓧鑺傝烦鍔? : "渚嬪锛氭牎鍥簩鎵嬩氦鏄撳钩鍙?
                              }
                              value={exp.company}
                              onChange={(e) => updateExperience(index, "company", e.target.value)}
                            />
                          </div>
                        </div>
                        <div className="grid grid-cols-2 gap-4">
                          <div>
                            <label className="block text-sm font-medium text-slate-700 mb-2">
                              鑱屼綅/瑙掕壊 <span className="text-red-500">*</span>
                            </label>
                            <Input
                              placeholder="渚嬪锛氫骇鍝佽繍钀ュ疄涔犵敓"
                              value={exp.role}
                              onChange={(e) => updateExperience(index, "role", e.target.value)}
                            />
                          </div>
                          <div>
                            <label className="block text-sm font-medium text-slate-700 mb-2">
                              鏃堕棿娈?<span className="text-red-500">*</span>
                            </label>
                            <DateRangePicker
                              value={exp.time}
                              onChange={(value) => updateExperience(index, "time", value)}
                              placeholder="渚嬪锛?024.06 - 2024.09"
                            />
                          </div>
                        </div>
                        <div>
                          <label className="block text-sm font-medium text-slate-700 mb-2">
                            缁忓巻鎻忚堪
                          </label>
                          <Textarea
                            placeholder="绠€鍗曟弿杩颁綘鍋氫簡浠€涔堬紝鍙栧緱浜嗕粈涔堟垚鏋?.."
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
                    娣诲姞缁忓巻
                  </Button>
                </div><div className="space-y-4"><div className="flex items-center gap-2 text-lg font-semibold text-slate-900 border-b pb-2"><Award className="w-5 h-5" />荣誉技能</div>
                  <div>
                    <label className="block text-sm font-medium text-slate-700 mb-2">
                      鑽ｈ獕濂栭」
                    </label>
                    <div className="space-y-2">
                      {honors.map((honor, index) => (
                        <div key={index} className="flex gap-2">
                          <Input
                            placeholder="渚嬪锛氬浗瀹跺瀛﹂噾銆佹寫鎴樻澂閲戝銆丆FA璇佷功..."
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
                        娣诲姞鑽ｈ獕
                      </Button>
                    </div>
                  </div>

                  <Separator />

                  <div>
                    <label className="block text-sm font-medium text-slate-700 mb-2">
                      鎶€鑳芥爣绛?                    </label>
                    <div className="space-y-2">
                      {skills.map((skill, index) => (
                        <div key={index} className="flex gap-2">
                          <Input
                            placeholder="渚嬪锛歅ython銆佹暟鎹垎鏋愩€侀」鐩鐞?.."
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
                        娣诲姞鎶€鑳?                      </Button>
                    </div>
                  </div>
                </TabsContent>
              </Tabs>

              {onSave && (
                <div className="flex justify-end items-center gap-3 mt-4 pt-4 border-t">
                  {getSaveStatusBadge()}
                  <Button
                    onClick={handleManualSave}
                    disabled={saveStatus === "saving"}
                    variant="outline"
                  >
                    {saveStatus === "saving" ? (
                      <>
                        <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                        淇濆瓨涓?..
                      </>
                    ) : (
                      <>
                        <Save className="w-4 h-4 mr-2" />
                        鎵嬪姩淇濆瓨
                      </>
                    )}
                  </Button>
                </div>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </Card>
  );
}

