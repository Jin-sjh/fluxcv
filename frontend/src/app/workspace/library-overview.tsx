"use client";

import { Pencil, Plus, User } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { ExperiencePoint, Project, UserProfile } from "@/types";

interface LibraryOverviewProps {
  profile: UserProfile | null;
  profileLoading: boolean;
  profileError: string | null;
  onRetryProfile: () => void;
  projects: Project[];
  points: ExperiencePoint[];
  archivedPoints: ExperiencePoint[];
  libraryLoading: boolean;
  libraryError: string | null;
  onRetryLibrary: () => void;
  aiAvailable: boolean;
  onEditProfile: () => void;
  onGoEntry: () => void;
  onGoDraftReview: () => void;
}

function isProfileEmpty(profile: UserProfile): boolean {
  const basic = profile.basic_info;
  return (
    basic.name.trim() === "" &&
    basic.phone.trim() === "" &&
    basic.email.trim() === "" &&
    profile.education.length === 0 &&
    profile.skills.length === 0 &&
    profile.honors.length === 0 &&
    profile.certificates.length === 0 &&
    profile.job_intention.positions.length === 0 &&
    profile.job_intention.cities.length === 0 &&
    profile.self_evaluation.trim() === "" &&
    profile.experiences.length === 0
  );
}

function SummaryItem({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-md border border-slate-200 bg-slate-50 px-3 py-2">
      <p className="text-xs text-slate-500">{label}</p>
      <p className="break-words text-sm font-medium text-slate-900">{value}</p>
    </div>
  );
}

function StatItem({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-center">
      <p className="text-lg font-semibold text-slate-900">{value}</p>
      <p className="text-xs text-slate-500">{label}</p>
    </div>
  );
}

export function LibraryOverview({
  profile,
  profileLoading,
  profileError,
  onRetryProfile,
  projects,
  points,
  archivedPoints,
  libraryLoading,
  libraryError,
  onRetryLibrary,
  aiAvailable,
  onEditProfile,
  onGoEntry,
  onGoDraftReview,
}: LibraryOverviewProps) {
  const pendingCount = points.filter(
    (point) => point.status === "draft" || point.status === "suggested"
  ).length;
  const selectableCount = points.filter(
    (point) => point.status === "confirmed" || point.status === "locked"
  ).length;
  const archivedCount = archivedPoints.length;
  const allPoints = [...points, ...archivedPoints];
  const libraryEmpty = projects.length === 0 && allPoints.length === 0;

  const basicFilled = profile
    ? [profile.basic_info.name, profile.basic_info.phone, profile.basic_info.email].filter(
        (value) => value.trim() !== ""
      ).length
    : 0;
  const intentionFilled = profile
    ? profile.job_intention.positions.length + profile.job_intention.cities.length
    : 0;

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="space-y-1">
              <CardTitle className="flex items-center gap-2">
                <User className="h-5 w-5" aria-hidden />
                档案摘要
              </CardTitle>
              <CardDescription>基本信息、教育、技能与求职意向的填写情况。</CardDescription>
            </div>
            <Button type="button" variant="outline" size="sm" onClick={onEditProfile} className="gap-1.5">
              <Pencil className="h-4 w-4" aria-hidden />
              编辑档案
            </Button>
          </div>
        </CardHeader>
        <CardContent className="space-y-3">
          {profileError ? (
            <div
              role="alert"
              className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
            >
              <span>{profileError}</span>
              <Button type="button" variant="outline" size="sm" onClick={onRetryProfile}>
                重试
              </Button>
            </div>
          ) : profileLoading && !profile ? (
            <p className="text-sm text-slate-600">正在加载档案…</p>
          ) : !profile || isProfileEmpty(profile) ? (
            <div className="space-y-3 rounded-md border border-dashed border-slate-300 p-6 text-center">
              <p className="text-sm text-slate-600">档案还没有内容</p>
              <Button type="button" variant="outline" onClick={onEditProfile} className="gap-1.5">
                <Pencil className="h-4 w-4" aria-hidden />
                编辑档案
              </Button>
            </div>
          ) : (
            <div className="space-y-3">
              <p className="text-sm text-slate-700">
                姓名：
                <span className="break-words font-medium text-slate-900">
                  {profile.basic_info.name.trim() || "未填写"}
                </span>
              </p>
              <div className="grid gap-2 sm:grid-cols-2">
                <SummaryItem label="基本信息" value={`已填 ${basicFilled}/3 项`} />
                <SummaryItem label="教育经历" value={`${profile.education.length} 条`} />
                <SummaryItem label="技能" value={`${profile.skills.length} 项`} />
                <SummaryItem label="荣誉" value={`${profile.honors.length} 项`} />
                <SummaryItem label="证书与语言" value={`${profile.certificates.length} 项`} />
                <SummaryItem
                  label="求职意向"
                  value={
                    intentionFilled === 0
                      ? "未填写"
                      : `岗位 ${profile.job_intention.positions.length} 个 · 城市 ${profile.job_intention.cities.length} 个`
                  }
                />
                <SummaryItem
                  label="自我评价"
                  value={profile.self_evaluation.trim() === "" ? "未填写" : "已填写"}
                />
                <SummaryItem label="旧经历" value={`${profile.experiences.length} 条`} />
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="space-y-1">
              <CardTitle>点库摘要</CardTitle>
              <CardDescription>项目、经历点数量与各状态的分布。</CardDescription>
            </div>
            <Button type="button" variant="outline" size="sm" onClick={onGoEntry} className="gap-1.5">
              <Plus className="h-4 w-4" aria-hidden />
              去录入
            </Button>
          </div>
        </CardHeader>
        <CardContent className="space-y-3">
          {libraryError ? (
            <div
              role="alert"
              className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
            >
              <span>{libraryError}</span>
              <Button type="button" variant="outline" size="sm" onClick={onRetryLibrary}>
                重试
              </Button>
            </div>
          ) : libraryLoading && projects.length === 0 && allPoints.length === 0 ? (
            <p className="text-sm text-slate-600">正在加载点库…</p>
          ) : libraryEmpty ? (
            <div className="space-y-3 rounded-md border border-dashed border-slate-300 p-6 text-center">
              <p className="text-sm text-slate-600">点库还没有经历点</p>
              <Button type="button" variant="outline" onClick={onGoEntry} className="gap-1.5">
                <Plus className="h-4 w-4" aria-hidden />
                去录入
              </Button>
            </div>
          ) : (
            <>
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-5">
                <StatItem label="项目数" value={projects.length} />
                <StatItem label="经历点总数" value={allPoints.length} />
                <StatItem label="待确认" value={pendingCount} />
                <StatItem label="可选用" value={selectableCount} />
                <StatItem label="已归档" value={archivedCount} />
              </div>

              {pendingCount > 0 && (
                <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-700">
                  <span>还有 {pendingCount} 个经历点待确认</span>
                  {aiAvailable && (
                    <Button type="button" variant="outline" size="sm" onClick={onGoDraftReview}>
                      去确认
                    </Button>
                  )}
                </div>
              )}

              {projects.length > 0 && (
                <div className="space-y-2">
                  <h3 className="text-sm font-semibold text-slate-900">按项目统计</h3>
                  <ul className="space-y-2">
                    {projects.map((project) => {
                      const count = allPoints.filter(
                        (point) => point.project_id === project.id
                      ).length;
                      return (
                        <li
                          key={project.id}
                          className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-slate-200 px-3 py-2"
                        >
                          <span className="break-words text-sm text-slate-900">{project.name}</span>
                          <Badge variant="secondary">{count} 个点</Badge>
                        </li>
                      );
                    })}
                  </ul>
                </div>
              )}

              {allPoints.length === 0 && (
                <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-dashed border-slate-300 px-3 py-2 text-sm text-slate-600">
                  <span>点库还没有经历点</span>
                  <Button type="button" variant="outline" size="sm" onClick={onGoEntry}>
                    去录入
                  </Button>
                </div>
              )}
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
