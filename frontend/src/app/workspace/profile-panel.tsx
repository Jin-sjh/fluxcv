"use client";

import { useState } from "react";
import { Plus, Save, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import type { ScenarioKey, UserProfile, UserProfileUpdate } from "@/types";

const NONE_SCENARIO = "none";

const SCENARIO_OPTIONS: ReadonlyArray<{ value: string; label: string }> = [
  { value: NONE_SCENARIO, label: "不指定" },
  { value: "campus_recruit", label: "校招" },
  { value: "internship", label: "实习" },
  { value: "social_recruit", label: "社招" },
];

interface EducationRow {
  school: string;
  major: string;
  degree: string;
  time: string;
  gpa: string;
  ranking: string;
  courses: string;
}

interface CertificateRow {
  name: string;
  detail: string;
}

interface ProfilePanelProps {
  profile: UserProfile | null;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
  saving: boolean;
  saveError: string | null;
  saveMessage: string | null;
  onSave: (data: UserProfileUpdate) => void;
}

function parseList(raw: string): string[] {
  const seen: string[] = [];
  for (const part of raw.split(/[,，]/)) {
    const item = part.trim();
    if (item && !seen.includes(item)) seen.push(item);
  }
  return seen;
}

function educationRowsFrom(profile: UserProfile | null): EducationRow[] {
  return (profile?.education ?? []).map((item) => ({
    school: item.school ?? "",
    major: item.major ?? "",
    degree: item.degree ?? "",
    time: item.time ?? "",
    gpa: item.gpa ?? "",
    ranking: item.ranking ?? "",
    courses: (item.courses ?? []).join(", "),
  }));
}

function certificateRowsFrom(profile: UserProfile | null): CertificateRow[] {
  return (profile?.certificates ?? []).map((item) => ({
    name: item.name ?? "",
    detail: item.detail ?? "",
  }));
}

function emptyEducationRow(): EducationRow {
  return { school: "", major: "", degree: "", time: "", gpa: "", ranking: "", courses: "" };
}

function emptyCertificateRow(): CertificateRow {
  return { name: "", detail: "" };
}

function isBlankEducation(row: EducationRow): boolean {
  return [
    row.school,
    row.major,
    row.degree,
    row.time,
    row.gpa,
    row.ranking,
    row.courses,
  ].every((value) => value.trim() === "");
}

export function ProfilePanel({
  profile,
  loading,
  error,
  onRetry,
  saving,
  saveError,
  saveMessage,
  onSave,
}: ProfilePanelProps) {
  const [name, setName] = useState(profile?.basic_info?.name ?? "");
  const [phone, setPhone] = useState(profile?.basic_info?.phone ?? "");
  const [email, setEmail] = useState(profile?.basic_info?.email ?? "");
  const [education, setEducation] = useState<EducationRow[]>(() => educationRowsFrom(profile));
  const [skills, setSkills] = useState((profile?.skills ?? []).join(", "));
  const [honors, setHonors] = useState((profile?.honors ?? []).join(", "));
  const [certificates, setCertificates] = useState<CertificateRow[]>(() =>
    certificateRowsFrom(profile)
  );
  const [positions, setPositions] = useState((profile?.job_intention?.positions ?? []).join(", "));
  const [cities, setCities] = useState((profile?.job_intention?.cities ?? []).join(", "));
  const [selfEvaluation, setSelfEvaluation] = useState(profile?.self_evaluation ?? "");
  const [defaultScenario, setDefaultScenario] = useState<string>(
    profile?.default_scenario ?? NONE_SCENARIO
  );

  const updateEducation = (index: number, patch: Partial<EducationRow>) => {
    setEducation((prev) => prev.map((row, i) => (i === index ? { ...row, ...patch } : row)));
  };

  const updateCertificate = (index: number, patch: Partial<CertificateRow>) => {
    setCertificates((prev) => prev.map((row, i) => (i === index ? { ...row, ...patch } : row)));
  };

  const handleSave = () => {
    const payload: UserProfileUpdate = {
      user_id: profile?.user_id ?? "",
      basic_info: {
        name: name.trim(),
        phone: phone.trim(),
        email: email.trim(),
      },
      education: education
        .filter((row) => !isBlankEducation(row))
        .map((row) => ({
          school: row.school.trim(),
          major: row.major.trim(),
          degree: row.degree.trim(),
          time: row.time.trim(),
          gpa: row.gpa.trim() || null,
          courses: parseList(row.courses),
          ranking: row.ranking.trim(),
        })),
      skills: parseList(skills),
      honors: parseList(honors),
      job_intention: {
        positions: parseList(positions),
        cities: parseList(cities),
      },
      certificates: certificates
        .map((row) => ({ name: row.name.trim(), detail: row.detail.trim() }))
        .filter((row) => row.name !== ""),
      self_evaluation: selfEvaluation.trim(),
      default_scenario:
        defaultScenario === NONE_SCENARIO ? null : (defaultScenario as ScenarioKey),
    };
    onSave(payload);
  };

  if (loading) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>档案</CardTitle>
          <CardDescription>
            维护基本信息、教育、技能与求职意向，创建快照时会使用这里的内容。
          </CardDescription>
        </CardHeader>
        <CardContent>
          <p className="text-sm text-slate-600">正在加载档案…</p>
        </CardContent>
      </Card>
    );
  }

  if (error) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>档案</CardTitle>
          <CardDescription>
            维护基本信息、教育、技能与求职意向，创建快照时会使用这里的内容。
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
          >
            <span>{error}</span>
            <Button type="button" variant="outline" size="sm" onClick={onRetry}>
              重试
            </Button>
          </div>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>档案</CardTitle>
        <CardDescription>
          维护基本信息、教育、技能与求职意向，创建快照时会使用这里的内容。
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form
          className="space-y-5"
          onSubmit={(event) => {
            event.preventDefault();
            handleSave();
          }}
        >
          <section className="space-y-3">
            <h3 className="text-sm font-semibold text-slate-900">基本信息</h3>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label htmlFor="profile-name" className="text-sm font-medium text-slate-700">
                  姓名
                </label>
                <Input
                  id="profile-name"
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                  disabled={saving}
                  placeholder="例如：张三"
                  maxLength={100}
                />
              </div>
              <div className="space-y-1.5">
                <label htmlFor="profile-phone" className="text-sm font-medium text-slate-700">
                  电话
                </label>
                <Input
                  id="profile-phone"
                  value={phone}
                  onChange={(event) => setPhone(event.target.value)}
                  disabled={saving}
                  placeholder="可选"
                  maxLength={50}
                />
              </div>
              <div className="space-y-1.5 sm:col-span-2">
                <label htmlFor="profile-email" className="text-sm font-medium text-slate-700">
                  邮箱
                </label>
                <Input
                  id="profile-email"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  disabled={saving}
                  placeholder="可选"
                  maxLength={100}
                />
              </div>
            </div>
          </section>

          <section className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-sm font-semibold text-slate-900">教育经历</h3>
              <Button
                type="button"
                variant="outline"
                size="sm"
                className="gap-1.5"
                onClick={() => setEducation((prev) => [...prev, emptyEducationRow()])}
                disabled={saving}
              >
                <Plus className="h-4 w-4" aria-hidden />
                添加教育经历
              </Button>
            </div>
            {education.length === 0 ? (
              <p className="text-sm text-slate-600">还没有教育经历，点击「添加教育经历」填写。</p>
            ) : (
              <div className="space-y-3">
                {education.map((row, index) => (
                  <div key={index} className="rounded-lg border border-slate-200 p-3 space-y-3">
                    <div className="flex items-center justify-between gap-2">
                      <p className="text-sm font-medium text-slate-700">教育经历 {index + 1}</p>
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        className="gap-1 text-red-600 hover:text-red-700"
                        onClick={() =>
                          setEducation((prev) => prev.filter((_, i) => i !== index))
                        }
                        disabled={saving}
                        aria-label={`删除教育经历 ${index + 1}`}
                      >
                        <Trash2 className="h-4 w-4" aria-hidden />
                        删除
                      </Button>
                    </div>
                    <div className="grid gap-3 sm:grid-cols-2">
                      <div className="space-y-1.5">
                        <label
                          htmlFor={`education-${index}-school`}
                          className="text-sm font-medium text-slate-700"
                        >
                          学校
                        </label>
                        <Input
                          id={`education-${index}-school`}
                          value={row.school}
                          onChange={(event) =>
                            updateEducation(index, { school: event.target.value })
                          }
                          disabled={saving}
                          placeholder="例如：某某大学"
                          maxLength={100}
                        />
                      </div>
                      <div className="space-y-1.5">
                        <label
                          htmlFor={`education-${index}-major`}
                          className="text-sm font-medium text-slate-700"
                        >
                          专业
                        </label>
                        <Input
                          id={`education-${index}-major`}
                          value={row.major}
                          onChange={(event) =>
                            updateEducation(index, { major: event.target.value })
                          }
                          disabled={saving}
                          placeholder="例如：统计学"
                          maxLength={100}
                        />
                      </div>
                      <div className="space-y-1.5">
                        <label
                          htmlFor={`education-${index}-degree`}
                          className="text-sm font-medium text-slate-700"
                        >
                          学位
                        </label>
                        <Input
                          id={`education-${index}-degree`}
                          value={row.degree}
                          onChange={(event) =>
                            updateEducation(index, { degree: event.target.value })
                          }
                          disabled={saving}
                          placeholder="例如：本科"
                          maxLength={50}
                        />
                      </div>
                      <div className="space-y-1.5">
                        <label
                          htmlFor={`education-${index}-time`}
                          className="text-sm font-medium text-slate-700"
                        >
                          时间
                        </label>
                        <Input
                          id={`education-${index}-time`}
                          value={row.time}
                          onChange={(event) =>
                            updateEducation(index, { time: event.target.value })
                          }
                          disabled={saving}
                          placeholder="例如：2021.09-2025.06"
                          maxLength={100}
                        />
                      </div>
                      <div className="space-y-1.5">
                        <label
                          htmlFor={`education-${index}-gpa`}
                          className="text-sm font-medium text-slate-700"
                        >
                          GPA
                        </label>
                        <Input
                          id={`education-${index}-gpa`}
                          value={row.gpa}
                          onChange={(event) =>
                            updateEducation(index, { gpa: event.target.value })
                          }
                          disabled={saving}
                          placeholder="可选，例如：3.8/4.0"
                          maxLength={50}
                        />
                      </div>
                      <div className="space-y-1.5">
                        <label
                          htmlFor={`education-${index}-ranking`}
                          className="text-sm font-medium text-slate-700"
                        >
                          排名
                        </label>
                        <Input
                          id={`education-${index}-ranking`}
                          value={row.ranking}
                          onChange={(event) =>
                            updateEducation(index, { ranking: event.target.value })
                          }
                          disabled={saving}
                          placeholder="可选，例如：前 10%"
                          maxLength={50}
                        />
                      </div>
                      <div className="space-y-1.5 sm:col-span-2">
                        <label
                          htmlFor={`education-${index}-courses`}
                          className="text-sm font-medium text-slate-700"
                        >
                          主修课程
                        </label>
                        <Input
                          id={`education-${index}-courses`}
                          value={row.courses}
                          onChange={(event) =>
                            updateEducation(index, { courses: event.target.value })
                          }
                          disabled={saving}
                          placeholder="用逗号分隔，例如：数学, 统计"
                        />
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className="space-y-3">
            <h3 className="text-sm font-semibold text-slate-900">技能与荣誉</h3>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label htmlFor="profile-skills" className="text-sm font-medium text-slate-700">
                  技能
                </label>
                <Input
                  id="profile-skills"
                  value={skills}
                  onChange={(event) => setSkills(event.target.value)}
                  disabled={saving}
                  placeholder="用逗号分隔，例如：Python, SQL"
                />
              </div>
              <div className="space-y-1.5">
                <label htmlFor="profile-honors" className="text-sm font-medium text-slate-700">
                  荣誉
                </label>
                <Input
                  id="profile-honors"
                  value={honors}
                  onChange={(event) => setHonors(event.target.value)}
                  disabled={saving}
                  placeholder="用逗号分隔，例如：国家奖学金"
                />
              </div>
            </div>
          </section>

          <section className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-sm font-semibold text-slate-900">证书与语言</h3>
              <Button
                type="button"
                variant="outline"
                size="sm"
                className="gap-1.5"
                onClick={() => setCertificates((prev) => [...prev, emptyCertificateRow()])}
                disabled={saving}
              >
                <Plus className="h-4 w-4" aria-hidden />
                添加证书
              </Button>
            </div>
            {certificates.length === 0 ? (
              <p className="text-sm text-slate-600">还没有证书与语言，点击「添加证书」填写。</p>
            ) : (
              <div className="space-y-3">
                {certificates.map((row, index) => (
                  <div key={index} className="rounded-lg border border-slate-200 p-3 space-y-3">
                    <div className="flex items-center justify-between gap-2">
                      <p className="text-sm font-medium text-slate-700">证书 {index + 1}</p>
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        className="gap-1 text-red-600 hover:text-red-700"
                        onClick={() =>
                          setCertificates((prev) => prev.filter((_, i) => i !== index))
                        }
                        disabled={saving}
                        aria-label={`删除证书 ${index + 1}`}
                      >
                        <Trash2 className="h-4 w-4" aria-hidden />
                        删除
                      </Button>
                    </div>
                    <div className="grid gap-3 sm:grid-cols-2">
                      <div className="space-y-1.5">
                        <label
                          htmlFor={`certificate-${index}-name`}
                          className="text-sm font-medium text-slate-700"
                        >
                          名称
                        </label>
                        <Input
                          id={`certificate-${index}-name`}
                          value={row.name}
                          onChange={(event) =>
                            updateCertificate(index, { name: event.target.value })
                          }
                          disabled={saving}
                          placeholder="例如：英语六级"
                          maxLength={100}
                        />
                      </div>
                      <div className="space-y-1.5">
                        <label
                          htmlFor={`certificate-${index}-detail`}
                          className="text-sm font-medium text-slate-700"
                        >
                          成绩 / 等级
                        </label>
                        <Input
                          id={`certificate-${index}-detail`}
                          value={row.detail}
                          onChange={(event) =>
                            updateCertificate(index, { detail: event.target.value })
                          }
                          disabled={saving}
                          placeholder="可选，例如：580"
                          maxLength={100}
                        />
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className="space-y-3">
            <h3 className="text-sm font-semibold text-slate-900">求职意向</h3>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label htmlFor="profile-positions" className="text-sm font-medium text-slate-700">
                  意向岗位
                </label>
                <Input
                  id="profile-positions"
                  value={positions}
                  onChange={(event) => setPositions(event.target.value)}
                  disabled={saving}
                  placeholder="用逗号分隔，例如：数据分析师"
                />
              </div>
              <div className="space-y-1.5">
                <label htmlFor="profile-cities" className="text-sm font-medium text-slate-700">
                  意向城市
                </label>
                <Input
                  id="profile-cities"
                  value={cities}
                  onChange={(event) => setCities(event.target.value)}
                  disabled={saving}
                  placeholder="用逗号分隔，例如：上海, 北京"
                />
              </div>
            </div>
          </section>

          <section className="space-y-3">
            <h3 className="text-sm font-semibold text-slate-900">自我评价</h3>
            <div className="space-y-1.5">
              <label
                htmlFor="profile-self-evaluation"
                className="text-sm font-medium text-slate-700"
              >
                自我评价
              </label>
              <Textarea
                id="profile-self-evaluation"
                value={selfEvaluation}
                onChange={(event) => setSelfEvaluation(event.target.value)}
                disabled={saving}
                placeholder="可选，概述你的优势与求职方向"
                maxLength={2000}
              />
            </div>
          </section>

          <section className="space-y-3">
            <h3 className="text-sm font-semibold text-slate-900">默认场景</h3>
            <div className="space-y-1.5">
              <label htmlFor="profile-default-scenario" className="text-sm font-medium text-slate-700">
                默认场景
              </label>
              <Select
                value={defaultScenario}
                onValueChange={setDefaultScenario}
                disabled={saving}
              >
                <SelectTrigger id="profile-default-scenario">
                  <SelectValue placeholder="选择默认场景" />
                </SelectTrigger>
                <SelectContent>
                  {SCENARIO_OPTIONS.map((option) => (
                    <SelectItem key={option.value} value={option.value}>
                      {option.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </section>

          {saveError && (
            <div
              role="alert"
              className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
            >
              {saveError}
            </div>
          )}
          {saveMessage && (
            <p role="status" className="text-sm text-emerald-700">
              {saveMessage}
            </p>
          )}

          <div className="flex flex-wrap gap-2">
            <Button type="submit" disabled={saving} className="gap-2">
              <Save className="h-4 w-4" aria-hidden />
              {saving ? "保存中…" : "保存档案"}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}
