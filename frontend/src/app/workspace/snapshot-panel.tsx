"use client";

import { useState } from "react";
import Link from "next/link";
import { ArrowRight, FileText } from "lucide-react";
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
import { apiClient } from "@/lib/api-client";
import { STATUS_LABELS, defaultSnapshotTitle } from "@/lib/resume-meta";
import type {
  ExperiencePoint,
  ResumeSummary,
  ScenarioKey,
  SelectionItem,
} from "@/types";
import { errorMessage } from "./errors";

const SCENARIO_OPTIONS: ReadonlyArray<{ value: ScenarioKey; label: string }> = [
  { value: "campus_recruit", label: "校招" },
  { value: "internship", label: "实习" },
  { value: "social_recruit", label: "社招" },
];

interface SnapshotPanelProps {
  userId: string;
  selection: SelectionItem[];
  selectedPoints: ExperiencePoint[];
  snapshots: ResumeSummary[];
  onRefreshSnapshots: () => Promise<void>;
  onGoSelect: () => void;
  /** 返回 false 时不跳转，用来在有未保存修改时先向用户确认 */
  onBeforeManage?: () => boolean;
}

export function SnapshotPanel({
  userId,
  selection,
  selectedPoints,
  snapshots,
  onRefreshSnapshots,
  onGoSelect,
  onBeforeManage,
}: SnapshotPanelProps) {
  const [title, setTitle] = useState("");
  const [scenario, setScenario] = useState<ScenarioKey>("campus_recruit");
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);
  const [createMessage, setCreateMessage] = useState<string | null>(null);

  const generatedTitle = defaultSnapshotTitle(snapshots);

  const handleCreate = async () => {
    if (selection.length === 0) {
      setCreateError("请先在“手动选点”勾选至少一个点");
      return;
    }
    setCreating(true);
    setCreateError(null);
    setCreateMessage(null);
    try {
      const created = await apiClient.createResumeSnapshot(userId, {
        title: title.trim() || generatedTitle,
        scenario,
        selection,
      });
      setTitle("");
      await onRefreshSnapshots();
      setCreateMessage(`已创建快照“${created.title}”（${STATUS_LABELS[created.status]}）`);
    } catch (error) {
      setCreateError(errorMessage(error));
    } finally {
      setCreating(false);
    }
  };

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>创建快照</CardTitle>
          <CardDescription>
            用“手动选点”的结果创建草稿快照，不需要填写 JD。标题留空时自动生成当天日期加序号。
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {selectedPoints.length === 0 ? (
            <div className="space-y-3 rounded-md border border-dashed border-slate-300 p-4">
              <p className="text-sm text-slate-600">当前还没有选择任何点。</p>
              <Button type="button" variant="outline" onClick={onGoSelect}>
                去手动选点
              </Button>
            </div>
          ) : (
            <div className="space-y-2 rounded-md border border-slate-200 bg-slate-50 p-3">
              <p className="text-sm font-medium text-slate-700">
                当前选择：{selectedPoints.length} 个点（{selection.length} 个项目）
              </p>
              <ul className="list-disc space-y-1 pl-5 text-sm text-slate-600">
                {selectedPoints.map((point) => (
                  <li key={point.id}>{point.line}</li>
                ))}
              </ul>
            </div>
          )}

          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1.5">
              <label htmlFor="snapshot-title" className="text-sm font-medium text-slate-700">
                快照标题
              </label>
              <Input
                id="snapshot-title"
                value={title}
                onChange={(event) => setTitle(event.target.value)}
                placeholder={generatedTitle}
                maxLength={100}
              />
              <p className="text-xs text-slate-500">留空将使用“{generatedTitle}”，可自行修改。</p>
            </div>
            <div className="space-y-1.5">
              <label htmlFor="snapshot-scenario" className="text-sm font-medium text-slate-700">
                简历场景
              </label>
              <Select
                value={scenario}
                onValueChange={(value) => setScenario(value as ScenarioKey)}
              >
                <SelectTrigger id="snapshot-scenario">
                  <SelectValue placeholder="选择场景" />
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
          </div>

          {createError && (
            <div
              role="alert"
              className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
            >
              {createError}
            </div>
          )}
          {createMessage && (
            <p role="status" className="text-sm text-emerald-700">
              {createMessage}
            </p>
          )}

          <Button
            type="button"
            onClick={handleCreate}
            disabled={creating || selection.length === 0}
            className="gap-2"
          >
            <FileText className="w-4 h-4" />
            {creating ? "创建中…" : "创建快照"}
          </Button>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>管理全部简历</CardTitle>
          <CardDescription>
            在「我的简历」管理页查看全部简历，重命名、标记投递或淘汰、复制与删除。
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Link
            href="/resumes"
            onClick={(event) => {
              if (onBeforeManage && !onBeforeManage()) event.preventDefault();
            }}
          >
            <Button type="button" variant="outline" className="gap-2">
              前往简历管理
              <ArrowRight className="h-4 w-4" aria-hidden />
            </Button>
          </Link>
        </CardContent>
      </Card>
    </div>
  );
}
