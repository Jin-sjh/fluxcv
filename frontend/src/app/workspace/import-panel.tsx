"use client";

import { useEffect, useRef, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { apiClient } from "@/lib/api-client";
import { EXPERIENCE_TYPE_OPTIONS, normalizeExperienceType } from "@/lib/experience-type";
import type { ProjectType } from "@/types";
import { aiErrorMessage } from "./ai-errors";

const MAX_RAW_INPUT = 10000;
const MAX_LINE = 2000;
const MAX_METRIC = 100;

export interface ImportSourcePrefill {
  text: string;
  nonce: number;
}

interface ImportPanelProps {
  userId: string;
  onRefreshLibrary: () => Promise<void> | void;
  /** AI 增强入口：原文来自统一输入框，不显示本面板的原文文本域。 */
  externalSource?: boolean;
  prefill?: ImportSourcePrefill | null;
}

interface DraftPointRow {
  key: number;
  line: string;
  tags: string;
  metric: string;
  saved: boolean;
}

interface DraftProject {
  name: string;
  organization: string;
  role: string;
  time: string;
  type: ProjectType;
}

interface DraftPreview {
  project: DraftProject;
  points: DraftPointRow[];
}

function parseTags(raw: string): string[] {
  const seen: string[] = [];
  for (const part of raw.split(/[,，]/)) {
    const tag = part.trim();
    if (tag && !seen.includes(tag)) seen.push(tag);
  }
  return seen;
}

function lineKey(line: string): string {
  return line.trim().replace(/\s+/g, " ").toLowerCase();
}

function validateDraft(preview: DraftPreview): string | null {
  if (!preview.project.name.trim()) return "请填写项目名称";
  if (preview.points.length === 0) return "至少保留一条点";
  for (let i = 0; i < preview.points.length; i += 1) {
    const row = preview.points[i];
    const line = row.line.trim();
    if (!line) return `第 ${i + 1} 条点的描述不能为空`;
    if (line.length > MAX_LINE) return `第 ${i + 1} 条点的描述不能超过 ${MAX_LINE} 字`;
    if (row.metric.trim().length > MAX_METRIC) {
      return `第 ${i + 1} 条点的量化结果不能超过 ${MAX_METRIC} 字`;
    }
  }
  return null;
}

export function ImportPanel({
  userId,
  onRefreshLibrary,
  externalSource = false,
  prefill,
}: ImportPanelProps) {
  const [rawInput, setRawInput] = useState("");
  const [extracting, setExtracting] = useState(false);
  const [preview, setPreview] = useState<DraftPreview | null>(null);
  const [savedProjectId, setSavedProjectId] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const nextKey = useRef(1);
  const lastPrefillNonce = useRef<number | null>(null);

  const busy = extracting || saving;
  const projectLocked = savedProjectId !== null;

  useEffect(() => {
    if (!prefill || lastPrefillNonce.current === prefill.nonce) return;
    lastPrefillNonce.current = prefill.nonce;
    if (preview) {
      setError("已有抽取预览，请先保存或放弃预览后再输入新的经历原文");
      return;
    }
    setRawInput(prefill.text);
    setError(null);
    setMessage(null);
  }, [prefill, preview]);

  const refreshLibrary = async () => {
    try {
      await onRefreshLibrary();
    } catch {
      // 父级负责展示点库刷新错误，不打断当前保存流程
    }
  };

  const handleExtract = async () => {
    if (busy) return;
    const trimmed = rawInput.trim();
    if (!trimmed) {
      setError("请粘贴经历原文");
      return;
    }
    if (trimmed.length > MAX_RAW_INPUT) {
      setError(`经历原文不能超过 ${MAX_RAW_INPUT} 字`);
      return;
    }
    setExtracting(true);
    setError(null);
    setMessage(null);
    try {
      const result = await apiClient.structureExperience({ raw_input: trimmed });
      setPreview({
        project: {
          name: result.project.name,
          organization: result.project.organization,
          role: result.project.role,
          time: result.project.time,
          type: normalizeExperienceType(result.project.type),
        },
        points: result.points.map((point) => {
          const key = nextKey.current;
          nextKey.current += 1;
          return {
            key,
            line: point.line,
            tags: point.tags.join(", "),
            metric: point.metric ?? "",
            saved: false,
          };
        }),
      });
      setSavedProjectId(null);
    } catch (e) {
      setError(aiErrorMessage(e));
    } finally {
      setExtracting(false);
    }
  };

  const updateProject = (patch: Partial<DraftProject>) => {
    setPreview((prev) => (prev ? { ...prev, project: { ...prev.project, ...patch } } : prev));
  };

  const updatePoint = (key: number, patch: Partial<DraftPointRow>) => {
    setPreview((prev) =>
      prev
        ? {
            ...prev,
            points: prev.points.map((row) => (row.key === key ? { ...row, ...patch } : row)),
          }
        : prev
    );
  };

  const addPoint = () => {
    const key = nextKey.current;
    nextKey.current += 1;
    setPreview((prev) =>
      prev
        ? {
            ...prev,
            points: [
              ...prev.points,
              { key, line: "", tags: "", metric: "", saved: false },
            ],
          }
        : prev
    );
  };

  const removePoint = (key: number) => {
    setPreview((prev) =>
      prev ? { ...prev, points: prev.points.filter((row) => row.key !== key) } : prev
    );
  };

  const abandonPreview = () => {
    if (busy) return;
    if (!preview) return;
    const savedCount = preview.points.filter((row) => row.saved).length;
    setPreview(null);
    setSavedProjectId(null);
    setError(null);
    if (savedProjectId) {
      setMessage(
        savedCount > 0
          ? `已放弃预览：已创建的项目和 ${savedCount} 条草稿点会保留在点库，不会被删除，仅丢弃未保存内容。`
          : "已放弃预览：已创建的项目会保留在点库，不会被删除，未保存的点已丢弃。"
      );
    } else {
      setMessage("已放弃预览，未写入点库。");
    }
  };

  const handleSave = async () => {
    if (busy || !preview) return;
    const validation = validateDraft(preview);
    if (validation) {
      setError(validation);
      return;
    }

    const wasRetry = savedProjectId !== null;
    let rows = preview.points;
    let projectId = savedProjectId;
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      if (!projectId) {
        const project = preview.project;
        try {
          const created = await apiClient.createProject(userId, {
            name: project.name.trim(),
            organization: project.organization.trim(),
            role: project.role.trim(),
            time: project.time.trim(),
            type: project.type,
          });
          projectId = created.id;
          setSavedProjectId(created.id);
        } catch (e) {
          setError(aiErrorMessage(e));
          await refreshLibrary();
          return;
        }
        await refreshLibrary();
      }

      if (wasRetry && projectId) {
        try {
          const existing = await apiClient.listPoints(userId);
          const existingKeys = new Set(
            existing
              .filter((point) => point.project_id === projectId)
              .map((point) => lineKey(point.line))
          );
          rows = rows.map((row) =>
            row.saved || existingKeys.has(lineKey(row.line))
              ? { ...row, saved: true }
              : row
          );
          setPreview((prev) => (prev ? { ...prev, points: rows } : prev));
        } catch (e) {
          setError(`无法核对已保存的点：${aiErrorMessage(e)}`);
          return;
        }
      }

      for (let i = 0; i < rows.length; i += 1) {
        const row = rows[i];
        if (row.saved || !projectId) continue;
        try {
          await apiClient.createPoint(userId, {
            project_id: projectId,
            line: row.line.trim(),
            tags: parseTags(row.tags),
            metric: row.metric.trim() || null,
            status: "draft",
          });
          rows = rows.map((item, index) => (index === i ? { ...item, saved: true } : item));
          setPreview((prev) => (prev ? { ...prev, points: rows } : prev));
        } catch (e) {
          const savedCount = rows.filter((item) => item.saved).length;
          const unsavedCount = rows.length - savedCount;
          if (savedCount > 0) {
            setError(
              `已保存 ${savedCount} 条，${unsavedCount} 条点尚未保存：${aiErrorMessage(e)}。可重试补存或到点库处理。`
            );
          } else {
            setError(
              `项目已创建，${unsavedCount} 条点尚未保存：${aiErrorMessage(e)}。可重试补存或到点库处理。`
            );
          }
          await refreshLibrary();
          return;
        }
        await refreshLibrary();
      }

      setPreview(null);
      setSavedProjectId(null);
      setRawInput("");
      setMessage(`已保存 ${rows.length} 条草稿点，可在 AI 草稿审阅中确认。`);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-4">
      <div>
        <h3 className="text-base font-semibold">单条经历导入</h3>
        <p className="text-sm text-muted-foreground">
          {externalSource
            ? "在下方统一输入框发一段经历原文，抽取项目信息与多条点草稿，预览编辑后以草稿状态保存到点库。"
            : "粘贴一段经历原文，抽取项目信息与多条点草稿，预览编辑后以草稿状态保存到点库。"}
        </p>
      </div>

      <div className="space-y-2">
        {externalSource ? (
          <div className="rounded-md border border-dashed border-slate-300 bg-slate-50 px-3 py-2 text-sm text-slate-600">
            {rawInput.trim()
              ? `已载入经历原文 ${rawInput.trim().length}/10000 字，点击「抽取草稿」继续。`
              : "在下方统一输入框粘贴一段经历原文并发送。"}
          </div>
        ) : (
          <Textarea
            value={rawInput}
            onChange={(e) => setRawInput(e.target.value)}
            placeholder="粘贴经历原文（最多 10000 字）"
            rows={5}
            disabled={busy || preview !== null}
          />
        )}
        <div className="flex items-center gap-2">
          <Button type="button" onClick={handleExtract} disabled={busy || preview !== null}>
            {extracting ? "抽取中…" : "抽取草稿"}
          </Button>
          <span className="text-xs text-muted-foreground">{rawInput.trim().length}/10000</span>
        </div>
      </div>

      {error && (
        <div role="alert" className="rounded-md border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </div>
      )}
      {message && (
        <div className="rounded-md border border-green-300 bg-green-50 px-3 py-2 text-sm text-green-800">
          {message}
        </div>
      )}

      {preview && (
        <div className="space-y-4 rounded-md border p-3">
          <div className="flex items-center justify-between gap-2">
            <span className="text-sm font-medium">抽取预览</span>
            {projectLocked && <Badge variant="secondary">项目已创建，字段只读</Badge>}
          </div>

          <div className="grid gap-3 md:grid-cols-2">
            <label className="space-y-1 text-sm">
              <span>项目名称</span>
              <Input
                value={preview.project.name}
                onChange={(e) => updateProject({ name: e.target.value })}
                disabled={busy || projectLocked}
                placeholder="项目名称"
              />
            </label>
            <label className="space-y-1 text-sm">
              <span>组织</span>
              <Input
                value={preview.project.organization}
                onChange={(e) => updateProject({ organization: e.target.value })}
                disabled={busy || projectLocked}
                placeholder="公司 / 学校 / 组织"
              />
            </label>
            <label className="space-y-1 text-sm">
              <span>角色</span>
              <Input
                value={preview.project.role}
                onChange={(e) => updateProject({ role: e.target.value })}
                disabled={busy || projectLocked}
                placeholder="担任角色"
              />
            </label>
            <label className="space-y-1 text-sm">
              <span>时间</span>
              <Input
                value={preview.project.time}
                onChange={(e) => updateProject({ time: e.target.value })}
                disabled={busy || projectLocked}
                placeholder="起止时间"
              />
            </label>
            <label className="space-y-1 text-sm">
              <span>类型</span>
              <Select
                value={preview.project.type}
                onValueChange={(value) => updateProject({ type: normalizeExperienceType(value) })}
                disabled={busy || projectLocked}
              >
                <SelectTrigger>
                  <SelectValue placeholder="选择类型" />
                </SelectTrigger>
                <SelectContent>
                  {EXPERIENCE_TYPE_OPTIONS.map((option) => (
                    <SelectItem key={option.value} value={option.value}>
                      {option.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </label>
          </div>

          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-sm font-medium">点草稿（{preview.points.length}）</span>
              <Button type="button" variant="outline" size="sm" onClick={addPoint} disabled={busy}>
                添加一条点
              </Button>
            </div>
            {preview.points.map((row, index) => (
              <div key={row.key} className="space-y-2 rounded-md border p-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="flex items-center gap-2 text-sm text-muted-foreground">
                    第 {index + 1} 条
                    {row.saved && <Badge variant="secondary">已保存</Badge>}
                  </span>
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => removePoint(row.key)}
                    disabled={busy || row.saved}
                  >
                    删除
                  </Button>
                </div>
                <Textarea
                  value={row.line}
                  onChange={(e) => updatePoint(row.key, { line: e.target.value })}
                  placeholder="经历描述（最多 2000 字）"
                  rows={2}
                  disabled={busy || row.saved}
                />
                <div className="grid gap-2 md:grid-cols-2">
                  <Input
                    value={row.tags}
                    onChange={(e) => updatePoint(row.key, { tags: e.target.value })}
                    placeholder="标签，用逗号分隔"
                    disabled={busy || row.saved}
                  />
                  <Input
                    value={row.metric}
                    onChange={(e) => updatePoint(row.key, { metric: e.target.value })}
                    placeholder="量化结果（可选，最多 100 字）"
                    disabled={busy || row.saved}
                  />
                </div>
              </div>
            ))}
          </div>

          <div className="flex flex-wrap gap-2">
            <Button type="button" onClick={handleSave} disabled={busy}>
              {saving ? "保存中…" : projectLocked ? "重试保存剩余点" : "保存到点库"}
            </Button>
            <Button type="button" variant="outline" onClick={abandonPreview} disabled={busy}>
              放弃预览
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
