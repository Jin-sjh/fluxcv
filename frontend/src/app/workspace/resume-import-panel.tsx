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
import { EXPERIENCE_TYPE_OPTIONS } from "@/lib/experience-type";
import { SCENARIO_LABELS } from "@/lib/resume-meta";
import type { ExperiencePoint, Project, ProjectType, ScenarioKey } from "@/types";
import { ImportPanel, type ImportSourcePrefill } from "./import-panel";
import {
  IMPORT_SOURCE_MAX_CHARS,
  IMPORT_TITLE_MAX_CHARS,
  type EditableProjectRow,
  type ResumeImportState,
} from "./use-resume-import";
import { countEffectiveItems, type ProfileSelection } from "./import-profile-merge";
import { ProjectTargetPicker, REASON_LABELS } from "./project-target-picker";

interface ResumeImportPanelProps {
  userId: string;
  state: ResumeImportState;
  aiAvailable: boolean;
  projects: Project[];
  points: ExperiencePoint[];
  onRefreshLibrary: () => Promise<void> | void;
  onGoSnapshot: () => void;
  /** AI 增强入口：原文与标题由统一输入框/默认标题提供，隐藏本面板的原文文本域与标题输入框。 */
  sourceFromComposer?: boolean;
  /** 来自 AI 增强统一输入框的单条经历导入原文（仅 AI 增强入口）。 */
  singlePrefill?: ImportSourcePrefill | null;
  /** 受控模式（AI 增强入口由主窗口控制，便于附件成功时切回完整模式）；未传时使用内部状态。 */
  mode?: "full" | "single";
  /** 模式切换回调，供 AI 增强主窗口按模式路由统一输入。 */
  onModeChange?: (mode: "full" | "single") => void;
}

const SCENARIO_KEYS: ScenarioKey[] = ["internship", "campus_recruit", "social_recruit"];

const MATCH_LABELS: Record<string, string> = {
  existing: "已存在",
  possible_duplicate: "可能重复",
  new: "新建",
};

const DUPLICATE_LABELS: Record<string, string> = {
  existing: "已存在",
  possible_duplicate: "可能重复",
  none: "",
};

function updateRow(state: ResumeImportState, clientKey: string, patch: Partial<EditableProjectRow>) {
  state.setProjectRows((prev) =>
    prev.map((row) => (row.client_key === clientKey ? { ...row, ...patch } : row))
  );
}

function updatePoint(
  state: ResumeImportState,
  projectKey: string,
  pointKey: string,
  patch: { line?: string; tags?: string; metric?: string; decision?: "skip" | "import" }
) {
  state.setProjectRows((prev) =>
    prev.map((row) =>
      row.client_key === projectKey
        ? {
            ...row,
            points: row.points.map((pt) =>
              pt.client_key === pointKey ? { ...pt, ...patch } : pt
            ),
          }
        : row
    )
  );
}

function updateProfileSelection(
  state: ResumeImportState,
  updater: (prev: ProfileSelection) => ProfileSelection
) {
  state.setProfileSelection((prev) => (prev ? updater(prev) : prev));
}

function MergeTargetSummary({
  targetId,
  projects,
  points,
  candidates,
  row,
}: {
  targetId: string;
  projects: Project[];
  points: ExperiencePoint[];
  candidates: EditableProjectRow["match"]["candidates"];
  row: EditableProjectRow;
}) {
  const targetProject = projects.find((project) => project.id === targetId);
  const targetCandidate = candidates.find((candidate) => candidate.project_id === targetId);
  const targetName = targetProject?.name ?? targetCandidate?.name;
  if (!targetName) return null;
  const targetPointCount = targetProject
    ? points.filter((point) => point.project_id === targetProject.id).length
    : null;
  const sourceMeta = [row.organization, row.role, row.time].filter(Boolean).join(" · ");
  return (
    <div className="space-y-1 rounded-md border border-hairline bg-hairline-soft p-2 text-xs text-mute">
      <div>
        将并入：<span className="font-medium text-ink">{targetName}</span>
        {targetPointCount !== null && `（已有 ${targetPointCount} 条经历点）`}
      </div>
      <div className="truncate">
        抽取项目：{row.name}
        {sourceMeta && ` · ${sourceMeta}`}
      </div>
    </div>
  );
}

export function ResumeImportPanel({
  userId,
  state,
  aiAvailable,
  projects,
  points,
  onRefreshLibrary,
  onGoSnapshot,
  sourceFromComposer = false,
  singlePrefill,
  mode,
  onModeChange,
}: ResumeImportPanelProps) {
  const [localMode, setLocalMode] = useState<"full" | "single">("full");
  const activeMode = mode ?? localMode;
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [extractElapsed, setExtractElapsed] = useState(0);
  const [suggestionElapsed, setSuggestionElapsed] = useState(0);
  const suggestionActive =
    state.suggestionStatus === "pending" || state.suggestionStatus === "running";

  const changeMode = (next: "full" | "single") => {
    if (next === activeMode) return;
    if (mode === undefined) setLocalMode(next);
    onModeChange?.(next);
  };

  useEffect(() => {
    if (!state.extracting) {
      setExtractElapsed(0);
      return;
    }
    const startedAt = Date.now();
    setExtractElapsed(0);
    const timer = setInterval(() => {
      setExtractElapsed(Math.floor((Date.now() - startedAt) / 1000));
    }, 1000);
    return () => clearInterval(timer);
  }, [state.extracting]);

  useEffect(() => {
    if (!suggestionActive) {
      setSuggestionElapsed(0);
      return;
    }
    const startedAt = state.suggestionStartedAt ?? Date.now();
    setSuggestionElapsed(Math.max(0, Math.floor((Date.now() - startedAt) / 1000)));
    const timer = setInterval(() => {
      setSuggestionElapsed(Math.max(0, Math.floor((Date.now() - startedAt) / 1000)));
    }, 1000);
    return () => clearInterval(timer);
  }, [suggestionActive, state.suggestionStartedAt]);

  const busy = state.saving || state.extracting || state.committing || state.profileApplying;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        <Button
          type="button"
          variant={activeMode === "full" ? "default" : "outline"}
          size="sm"
          onClick={() => changeMode("full")}
          aria-pressed={activeMode === "full"}
          className="rounded-pill px-4"
        >
          完整简历导入
        </Button>
        <Button
          type="button"
          variant={activeMode === "single" ? "default" : "outline"}
          size="sm"
          onClick={() => changeMode("single")}
          aria-pressed={activeMode === "single"}
          className="rounded-pill px-4"
        >
          单条经历导入
        </Button>
      </div>

      {/* 两个模式都常驻挂载，用 hidden 切换，切换模式或附件切入完整模式时保留单条导入原文与预览。 */}
      <div hidden={activeMode !== "single"}>
        <ImportPanel
          userId={userId}
          onRefreshLibrary={onRefreshLibrary}
          externalSource={sourceFromComposer}
          prefill={sourceFromComposer ? singlePrefill : null}
        />
      </div>
      <div hidden={activeMode !== "full"} className="space-y-4 rounded-md border p-3">
          <div>
            <h3 className="text-base font-semibold">完整简历导入</h3>
            <p className="text-sm text-muted-foreground">
              {sourceFromComposer
                ? "在下方统一输入框粘贴简历原文并发送，或点击回形针「添加附件」上传 .md/.txt/.pdf/.docx（最大 5 MB）；原文逐字保存为草稿快照，配置模型后可抽取经历候选。"
                : "粘贴简历原文，或上传 .md/.txt/.pdf/.docx（最大 5 MB）；原文逐字保存为草稿快照，配置模型后可抽取经历候选。"}
            </p>
          </div>

          <div className="space-y-2">
            {sourceFromComposer ? (
              <div className="rounded-md border border-dashed border-slate-300 bg-slate-50 px-3 py-2 text-sm text-slate-600">
                {state.text.trim()
                  ? `已载入原文 ${state.text.length}/${IMPORT_SOURCE_MAX_CHARS} 字${state.filename ? `（${state.filename}）` : ""}，点击「${aiAvailable ? "保存原文并抽取经历" : "保存原文为快照"}」继续。`
                  : "在下方统一输入框粘贴简历原文并发送，或点击回形针「添加附件」上传。"}
              </div>
            ) : (
              <Textarea
                value={state.text}
                onChange={(e) => state.setText(e.target.value)}
                placeholder="粘贴简历原文，或上传 .md/.txt/.pdf/.docx，最大 5 MB"
                rows={6}
                disabled={busy}
              />
            )}
            <div className="flex flex-wrap items-center gap-2">
              {!sourceFromComposer && (
                <>
                  <input
                    ref={fileInputRef}
                    type="file"
                    accept=".md,.txt,.pdf,.docx"
                    className="hidden"
                    onChange={(e) => {
                      const file = e.target.files?.[0];
                      if (file) void state.uploadFile(file);
                      e.target.value = "";
                    }}
                  />
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => fileInputRef.current?.click()}
                    disabled={busy}
                  >
                    选择文件
                  </Button>
                </>
              )}
              <span className="text-xs text-muted-foreground">
                {state.text.length}/{IMPORT_SOURCE_MAX_CHARS}
              </span>
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1">
              <label className="text-sm font-medium" htmlFor={sourceFromComposer ? undefined : "import-title"}>
                快照标题
              </label>
              {sourceFromComposer ? (
                <p className="rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-700">
                  {state.title.trim() || "默认取文件名或「导入的简历」"}
                </p>
              ) : (
                <Input
                  id="import-title"
                  value={state.title}
                  onChange={(e) => state.setTitle(e.target.value)}
                  placeholder="默认取文件名或「导入的简历」"
                  disabled={busy}
                />
              )}
              {state.title.trim().length > IMPORT_TITLE_MAX_CHARS && (
                <p className="text-xs text-red-700">标题不能超过 {IMPORT_TITLE_MAX_CHARS} 字</p>
              )}
            </div>
            <div className="space-y-1">
              <label className="text-sm font-medium" htmlFor="import-scenario">
                简历场景
              </label>
              <Select
                value={state.scenario}
                onValueChange={(value) => state.setScenario(value as ScenarioKey)}
                disabled={busy}
              >
                <SelectTrigger id="import-scenario">
                  <SelectValue placeholder="请选择简历场景" />
                </SelectTrigger>
                <SelectContent>
                  {SCENARIO_KEYS.map((key) => (
                    <SelectItem key={key} value={key}>
                      {SCENARIO_LABELS[key]}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              {state.defaultScenario && (
                <p className="text-xs text-muted-foreground">
                  档案默认场景：{SCENARIO_LABELS[state.defaultScenario]}（可改选）
                </p>
              )}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button type="button" onClick={() => void state.saveSource()} disabled={busy}>
              {state.saving
                ? "保存中…"
                : aiAvailable
                  ? "保存原文并抽取经历"
                  : "保存原文为快照"}
            </Button>
            {state.savedSnapshot && (
              <Button type="button" variant="outline" size="sm" onClick={onGoSnapshot}>
                打开简历编辑器
              </Button>
            )}
          </div>

          {!aiAvailable && (
            <div className="rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-700">
              AI 抽取需要配置模型（FLUXCV_API_KEY）；不依赖 AI 也可直接保存原文快照。
            </div>
          )}

          {state.savedSnapshot && (
            <div className="rounded-md border border-green-300 bg-green-50 px-3 py-2 text-sm text-green-800">
              原文已保存为草稿快照「{state.savedSnapshot.title}」，可在简历编辑器查看/编辑/导出。
            </div>
          )}

          {state.error && (
            <div role="alert" className="rounded-md border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700">
              <div>{state.error}</div>
              {state.commitFailed && (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="mt-2"
                  onClick={() => void state.commit()}
                  disabled={busy}
                >
                  重试保存
                </Button>
              )}
            </div>
          )}
          {state.aiError && (
            <div className="space-y-2 rounded-md border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700">
              <span>抽取失败：{state.aiError}（原文快照已保存）</span>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void state.retryExtract()}
                disabled={busy}
              >
                重新抽取
              </Button>
            </div>
          )}
          {state.message && (
            <div className="rounded-md border border-green-300 bg-green-50 px-3 py-2 text-sm text-green-800">
              {state.message}
            </div>
          )}

          {state.saving && !state.extracting && (
            <p className="text-sm text-muted-foreground" role="status">
              正在保存原文…
            </p>
          )}
          {state.extracting && (
            <p className="text-sm text-muted-foreground" role="status">
              AI 正在抽取经历… 已耗时 {extractElapsed} 秒（通常需要几十秒到几分钟）
            </p>
          )}

          {state.profileApplyError && !state.profileSelection && (
            <div
              role="alert"
              className="rounded border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700"
            >
              {state.profileApplyError}
            </div>
          )}
          {state.profileApplyMessage && (
            <div className="rounded border border-green-300 bg-green-50 px-3 py-2 text-sm text-green-800">
              {state.profileApplyMessage}
            </div>
          )}

          {state.extraction && (
            <div className="space-y-4">
              {state.profileSelection && (
                <div className="space-y-3 rounded-md border border-hairline bg-hairline-soft p-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-sm font-semibold">档案建议</span>
                    <span className="text-xs text-muted-foreground">
                      逐项勾选后应用到档案；未勾选项不会写入
                    </span>
                  </div>

                  {state.profileBaselineFailed && (
                    <div
                      role="alert"
                      className="flex flex-wrap items-center gap-2 rounded border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700"
                    >
                      <span>读取当前档案失败，已取消全部默认勾选</span>
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        onClick={() => void state.retryLoadProfileBaseline()}
                        disabled={busy}
                      >
                        重试加载档案
                      </Button>
                    </div>
                  )}

                  {state.profileApplyError && state.profileSelection && (
                    <div
                      role="alert"
                      className="rounded border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700"
                    >
                      {state.profileApplyError}
                    </div>
                  )}

                  <div className="space-y-1">
                    <div className="text-xs font-medium text-slate-700">基本信息</div>
                    {state.profileSelection.basics.map((row) =>
                      row.value ? (
                        <div key={row.key} className="flex flex-wrap items-center gap-2 text-sm">
                          <input
                            id={`profile-basic-${row.key}`}
                            type="checkbox"
                            checked={row.checked}
                            disabled={busy || row.exists || !row.value}
                            onChange={(e) =>
                              updateProfileSelection(state, (prev) => ({
                                ...prev,
                                basics: prev.basics.map((item) =>
                                  item.key === row.key ? { ...item, checked: e.target.checked } : item
                                ),
                              }))
                            }
                          />
                          <label htmlFor={`profile-basic-${row.key}`}>
                            {row.label}：{row.value}
                          </label>
                          {row.exists && <Badge variant="secondary">已存在</Badge>}
                        </div>
                      ) : null
                    )}
                  </div>

                  {state.profileSelection.education.length > 0 && (
                    <div className="space-y-1">
                      <div className="text-xs font-medium text-slate-700">教育经历</div>
                      {state.profileSelection.education.map((row, idx) => (
                        <div key={`edu-${idx}`} className="flex flex-wrap items-center gap-2 text-sm">
                          <input
                            id={`profile-edu-${idx}`}
                            type="checkbox"
                            checked={row.checked}
                            disabled={busy || row.exists}
                            onChange={(e) =>
                              updateProfileSelection(state, (prev) => ({
                                ...prev,
                                education: prev.education.map((item, i) =>
                                  i === idx ? { ...item, checked: e.target.checked } : item
                                ),
                              }))
                            }
                          />
                          <label htmlFor={`profile-edu-${idx}`}>
                            {[
                              row.candidate.school,
                              row.candidate.major,
                              row.candidate.degree,
                              row.candidate.time,
                              row.candidate.gpa && `GPA ${row.candidate.gpa}`,
                              row.candidate.ranking && `排名 ${row.candidate.ranking}`,
                            ]
                              .filter(Boolean)
                              .join(" · ")}
                          </label>
                          {row.exists && <Badge variant="secondary">已存在</Badge>}
                        </div>
                      ))}
                    </div>
                  )}

                  {state.profileSelection.skills.length > 0 && (
                    <div className="space-y-1">
                      <div className="text-xs font-medium text-slate-700">技能</div>
                      {state.profileSelection.skills.map((row, idx) => (
                        <div key={`skill-${idx}`} className="flex flex-wrap items-center gap-2 text-sm">
                          <input
                            id={`profile-skill-${idx}`}
                            type="checkbox"
                            checked={row.checked}
                            disabled={busy || row.exists}
                            onChange={(e) =>
                              updateProfileSelection(state, (prev) => ({
                                ...prev,
                                skills: prev.skills.map((item, i) =>
                                  i === idx ? { ...item, checked: e.target.checked } : item
                                ),
                              }))
                            }
                          />
                          <label htmlFor={`profile-skill-${idx}`}>{row.value}</label>
                          {row.exists && <Badge variant="secondary">已存在</Badge>}
                        </div>
                      ))}
                    </div>
                  )}

                  {state.profileSelection.honors.length > 0 && (
                    <div className="space-y-1">
                      <div className="text-xs font-medium text-slate-700">荣誉</div>
                      {state.profileSelection.honors.map((row, idx) => (
                        <div key={`honor-${idx}`} className="flex flex-wrap items-center gap-2 text-sm">
                          <input
                            id={`profile-honor-${idx}`}
                            type="checkbox"
                            checked={row.checked}
                            disabled={busy || row.exists}
                            onChange={(e) =>
                              updateProfileSelection(state, (prev) => ({
                                ...prev,
                                honors: prev.honors.map((item, i) =>
                                  i === idx ? { ...item, checked: e.target.checked } : item
                                ),
                              }))
                            }
                          />
                          <label htmlFor={`profile-honor-${idx}`}>{row.value}</label>
                          {row.exists && <Badge variant="secondary">已存在</Badge>}
                        </div>
                      ))}
                    </div>
                  )}

                  {state.profileSelection.certificates.length > 0 && (
                    <div className="space-y-1">
                      <div className="text-xs font-medium text-slate-700">证书</div>
                      {state.profileSelection.certificates.map((row, idx) => (
                        <div key={`cert-${idx}`} className="flex flex-wrap items-center gap-2 text-sm">
                          <input
                            id={`profile-cert-${idx}`}
                            type="checkbox"
                            checked={row.checked}
                            disabled={busy || row.exists}
                            onChange={(e) =>
                              updateProfileSelection(state, (prev) => ({
                                ...prev,
                                certificates: prev.certificates.map((item, i) =>
                                  i === idx ? { ...item, checked: e.target.checked } : item
                                ),
                              }))
                            }
                          />
                          <label htmlFor={`profile-cert-${idx}`}>
                            {row.candidate.name}
                            {row.candidate.detail && `（${row.candidate.detail}）`}
                          </label>
                          {row.exists && (
                            <Badge variant="secondary">
                              {row.detailDiffers ? "已存在（内容不同）" : "已存在"}
                            </Badge>
                          )}
                        </div>
                      ))}
                    </div>
                  )}

                  {state.profileSelection.selfEvaluation.value && (
                    <div className="space-y-1">
                      <div className="text-xs font-medium text-slate-700">自我评价</div>
                      <div className="flex flex-wrap items-center gap-2 text-sm">
                        <input
                          id="profile-self-evaluation"
                          type="checkbox"
                          checked={state.profileSelection.selfEvaluation.checked}
                          disabled={busy || state.profileSelection.selfEvaluation.exists}
                          onChange={(e) =>
                            updateProfileSelection(state, (prev) => ({
                              ...prev,
                              selfEvaluation: { ...prev.selfEvaluation, checked: e.target.checked },
                            }))
                          }
                        />
                        <label htmlFor="profile-self-evaluation">
                          {state.profileSelection.selfEvaluation.value}
                        </label>
                        {state.profileSelection.selfEvaluation.exists && (
                          <Badge variant="secondary">已存在</Badge>
                        )}
                      </div>
                    </div>
                  )}

                  <Button
                    type="button"
                    size="sm"
                    onClick={() => void state.applyProfile()}
                    disabled={
                      busy ||
                      state.profileBaselineFailed ||
                      countEffectiveItems(state.profileSelection) === 0
                    }
                  >
                    {state.profileApplying ? "应用中…" : "应用到档案"}
                  </Button>
                </div>
              )}

              {state.extraction.projects.length === 0 ? (
                <p className="text-sm text-muted-foreground">未识别到经历类段落</p>
              ) : (
                <>
                  {state.projectRows.map((row) => (
                    <div key={row.client_key} className="space-y-3 rounded-md border p-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-sm font-medium">项目</span>
                        {row.match.kind !== "new" && (
                          <Badge variant="secondary">
                            {MATCH_LABELS[row.match.kind] ?? row.match.kind}
                          </Badge>
                        )}
                      </div>
                      {row.match.candidates.length > 0 && (
                        <div className="text-xs text-muted-foreground">
                          {row.match.candidates.map((c) => (
                            <div key={c.project_id}>
                              候选：{c.name}
                              {c.reasons.length > 0 &&
                                `（${c.reasons.map((r) => REASON_LABELS[r] ?? r).join("、")}）`}
                            </div>
                          ))}
                        </div>
                      )}
                      <div className="grid gap-2 sm:grid-cols-2">
                        <Input
                          value={row.name}
                          onChange={(e) => updateRow(state, row.client_key, { name: e.target.value })}
                          placeholder="项目名称"
                          disabled={busy}
                        />
                        <Input
                          value={row.organization}
                          onChange={(e) => updateRow(state, row.client_key, { organization: e.target.value })}
                          placeholder="组织/公司"
                          disabled={busy}
                        />
                        <Input
                          value={row.role}
                          onChange={(e) => updateRow(state, row.client_key, { role: e.target.value })}
                          placeholder="角色"
                          disabled={busy}
                        />
                        <Input
                          value={row.time}
                          onChange={(e) => updateRow(state, row.client_key, { time: e.target.value })}
                          placeholder="时间"
                          disabled={busy}
                        />
                      </div>
                      <Select
                        value={row.type}
                        onValueChange={(value) =>
                          updateRow(state, row.client_key, { type: value as ProjectType })
                        }
                        disabled={busy}
                      >
                        <SelectTrigger>
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          {EXPERIENCE_TYPE_OPTIONS.map((opt) => (
                            <SelectItem key={opt.value} value={opt.value}>
                              {opt.label}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                      <Select
                        value={row.decision}
                        onValueChange={(value) =>
                          updateRow(state, row.client_key, {
                            decision: value as EditableProjectRow["decision"],
                          })
                        }
                        disabled={busy}
                      >
                        <SelectTrigger>
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="skip">跳过</SelectItem>
                          <SelectItem value="new">新建</SelectItem>
                          <SelectItem value="merge">并入已有项目</SelectItem>
                        </SelectContent>
                      </Select>
                      {row.decision === "merge" && (
                        <>
                          <ProjectTargetPicker
                            value={row.existingProjectId}
                            onChange={(value) =>
                              updateRow(state, row.client_key, { existingProjectId: value })
                            }
                            projects={projects}
                            points={points}
                            candidates={row.match.candidates}
                            disabled={busy}
                          />
                          <MergeTargetSummary
                            targetId={row.existingProjectId}
                            projects={projects}
                            points={points}
                            candidates={row.match.candidates}
                            row={row}
                          />
                        </>
                      )}

                      <div className="space-y-2">
                        {row.points.map((pt) => (
                          <div key={pt.client_key} className="space-y-1 rounded border p-2">
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="text-xs text-muted-foreground">经历点</span>
                              <div className="flex items-center gap-2">
                                {pt.duplicate.kind !== "none" && (
                                  <Badge variant="secondary">
                                    {DUPLICATE_LABELS[pt.duplicate.kind]}
                                  </Badge>
                                )}
                                <Select
                                  value={pt.decision}
                                  onValueChange={(value) =>
                                    updatePoint(state, row.client_key, pt.client_key, {
                                      decision: value as "skip" | "import",
                                    })
                                  }
                                  disabled={busy}
                                >
                                  <SelectTrigger className="w-24">
                                    <SelectValue />
                                  </SelectTrigger>
                                  <SelectContent>
                                    <SelectItem value="skip">跳过</SelectItem>
                                    <SelectItem value="import">导入</SelectItem>
                                  </SelectContent>
                                </Select>
                              </div>
                            </div>
                            <Textarea
                              value={pt.line}
                              onChange={(e) =>
                                updatePoint(state, row.client_key, pt.client_key, { line: e.target.value })
                              }
                              rows={2}
                              disabled={busy}
                            />
                            <div className="grid gap-2 sm:grid-cols-2">
                              <Input
                                value={pt.tags}
                                onChange={(e) =>
                                  updatePoint(state, row.client_key, pt.client_key, { tags: e.target.value })
                                }
                                placeholder="标签，逗号分隔"
                                disabled={busy}
                              />
                              <Input
                                value={pt.metric}
                                onChange={(e) =>
                                  updatePoint(state, row.client_key, pt.client_key, { metric: e.target.value })
                                }
                                placeholder="量化结果（可选）"
                                disabled={busy}
                              />
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  ))}
                </>
              )}

              <div className="space-y-2 rounded-md border p-3">
                <span className="text-sm font-medium">建议更新</span>
                {suggestionActive && (
                  <p className="text-sm text-muted-foreground" role="status">
                    正在分析现有点更新建议… 已耗时 {suggestionElapsed} 秒（通常需要几十秒到几分钟）
                  </p>
                )}
                {state.suggestionStatus === "succeeded" &&
                  state.extraction.suggested_updates.length > 0 &&
                  state.extraction.suggested_updates.map((upd) => (
                    <div key={upd.point_id} className="space-y-1 rounded border p-2 text-sm">
                      <div className="flex items-center gap-2">
                        <input
                          id={`upd-${upd.point_id}`}
                          type="checkbox"
                          checked={state.updateConfirms[upd.point_id] === true}
                          onChange={(e) =>
                            state.setUpdateConfirms((prev) => ({
                              ...prev,
                              [upd.point_id]: e.target.checked,
                            }))
                          }
                          disabled={busy}
                        />
                        <label htmlFor={`upd-${upd.point_id}`}>确认更新（{upd.project_name}）</label>
                      </div>
                      <p className="text-xs text-muted-foreground">原：{upd.old.line}</p>
                      <p className="text-xs text-green-800">
                        新：{upd.new.line ?? upd.old.line}
                        {upd.new.tags != null && `；标签：${upd.new.tags.join(", ")}`}
                        {upd.new.metric !== undefined && `；量化：${upd.new.metric ?? "清空"}`}
                        {upd.new.direction && `；方向：${upd.new.direction}`}
                      </p>
                      <p className="text-xs text-muted-foreground">确认后将作为一条新表达并存，不覆盖原描述</p>
                    </div>
                  ))}
                {state.suggestionStatus === "succeeded" &&
                  state.extraction.suggested_updates.length === 0 && (
                    <p className="text-sm text-muted-foreground">未发现需要更新的现有点建议</p>
                  )}
                {state.suggestionStatus === "failed" && (
                  <div
                    role="alert"
                    className="flex flex-wrap items-center gap-2 rounded border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700"
                  >
                    <span>{state.suggestionError ?? "建议分析失败，请稍后重试"}</span>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => state.retrySuggestions()}
                      disabled={busy}
                    >
                      重试分析建议
                    </Button>
                  </div>
                )}
              </div>

              {(state.projectRows.length > 0 || state.extraction.suggested_updates.length > 0) && (
                <Button
                  type="button"
                  onClick={() => void state.commit()}
                  disabled={busy || !state.savedSnapshot}
                >
                  {state.committing ? "保存中…" : "确认保存"}
                </Button>
              )}
            </div>
          )}

          {state.commitResult && state.commitResult.failed_items.length > 0 && (
            <div className="space-y-2 rounded-md border border-amber-300 bg-amber-50 p-3 text-sm">
              <div>失败项：</div>
              {state.commitResult.failed_items.map((item, idx) => (
                <div key={`${item.client_key ?? item.point_id ?? idx}`} className="text-xs text-amber-900">
                  {item.message}（{item.reason}）
                </div>
              ))}
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => void state.retryCommit()}
                disabled={busy}
              >
                重试保存剩余项
              </Button>
            </div>
          )}
        </div>
    </div>
  );
}
