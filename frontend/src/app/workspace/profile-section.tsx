"use client";

import { ChevronDown, ChevronRight, Pencil } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { UserProfile, UserProfileUpdate } from "@/types";
import { ProfilePanel } from "./profile-panel";

interface ProfileSectionProps {
  open: boolean;
  onToggle: () => void;
  profile: UserProfile | null;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
  revision: number;
  saving: boolean;
  saveError: string | null;
  saveMessage: string | null;
  onSave: (data: UserProfileUpdate) => void;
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
    profile.self_evaluation.trim() === ""
  );
}

function summaryChips(profile: UserProfile): string[] {
  const chips: string[] = [];
  const basicFilled = [profile.basic_info.name, profile.basic_info.phone, profile.basic_info.email].filter(
    (value) => value.trim() !== ""
  ).length;
  chips.push(`基本信息 ${basicFilled}/3`);
  chips.push(`教育 ${profile.education.length}`);
  chips.push(`技能 ${profile.skills.length}`);
  chips.push(`荣誉 ${profile.honors.length}`);
  chips.push(`证书 ${profile.certificates.length}`);
  const intention =
    profile.job_intention.positions.length + profile.job_intention.cities.length;
  chips.push(`求职意向 ${intention}`);
  chips.push(`自我评价 ${profile.self_evaluation.trim() === "" ? "未填" : "已填"}`);
  return chips;
}

export function ProfileSection({
  open,
  onToggle,
  profile,
  loading,
  error,
  onRetry,
  revision,
  saving,
  saveError,
  saveMessage,
  onSave,
}: ProfileSectionProps) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white">
      <button
        type="button"
        className="flex w-full items-start gap-1.5 px-4 py-3 text-left"
        aria-expanded={open}
        onClick={onToggle}
      >
        {open ? (
          <ChevronDown className="mt-0.5 h-4 w-4 shrink-0 text-slate-500" aria-hidden />
        ) : (
          <ChevronRight className="mt-0.5 h-4 w-4 shrink-0 text-slate-500" aria-hidden />
        )}
        <span className="min-w-0 flex-1 space-y-1">
          <span className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-sm font-medium text-slate-900">
              档案
              <span className="ml-2 break-words text-sm font-normal text-slate-600">
                {profile ? profile.basic_info.name.trim() || "未填写" : ""}
              </span>
            </span>
            {!open && profile && !loading && !error && !isProfileEmpty(profile) && (
              <span className="flex items-center gap-1 text-xs text-slate-500">
                <Pencil className="h-3.5 w-3.5" aria-hidden />
                展开编辑
              </span>
            )}
          </span>
          {!open && !loading && !error && profile && !isProfileEmpty(profile) && (
            <span className="flex flex-wrap gap-1.5 text-xs text-slate-500">
              {summaryChips(profile).map((chip) => (
                <span key={chip} className="rounded bg-slate-100 px-1.5 py-0.5">
                  {chip}
                </span>
              ))}
            </span>
          )}
          {!open && !loading && !error && (!profile || isProfileEmpty(profile)) && (
            <span className="block text-xs text-slate-500">档案还没有内容，展开填写</span>
          )}
        </span>
      </button>
      {open && (
        <div className="space-y-3 border-t border-slate-200 px-4 py-3">
          {error ? (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              <span>{error}</span>
              <Button type="button" variant="outline" size="sm" onClick={onRetry}>
                重试
              </Button>
            </div>
          ) : loading && !profile ? (
            <p className="text-sm text-slate-600">正在加载档案…</p>
          ) : (
            <ProfilePanel
              key={revision}
              profile={profile}
              loading={loading}
              error={null}
              onRetry={onRetry}
              saving={saving}
              saveError={saveError}
              saveMessage={saveMessage}
              onSave={onSave}
            />
          )}
        </div>
      )}
    </div>
  );
}
