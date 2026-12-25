"use client";

import { useEffect, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { APIError, apiClient } from "@/lib/api-client";
import type { ResumeSelectionResponse, ScenarioKey } from "@/types";
import { aiErrorMessage } from "./ai-errors";
import { errorMessage } from "./errors";

const MAX_JD_LENGTH = 10000;
const SCENARIO_UNSPECIFIED = "unspecified";

const SCENARIO_OPTIONS: ReadonlyArray<{ value: string; label: string }> = [
  { value: SCENARIO_UNSPECIFIED, label: "不指定（由服务端默认）" },
  { value: "campus_recruit", label: "校招" },
  { value: "internship", label: "实习" },
  { value: "social_recruit", label: "社招" },
];

const SCENARIO_LABELS: Record<ScenarioKey, string> = {
  campus_recruit: "校招",
  internship: "实习",
  social_recruit: "社招",
};

const HINT_LABELS: Record<string, string> = {
  LOW_POINT_COVERAGE: "点库中点数量较少，部分要求可能无法覆盖",
  NOTHING_SELECTED: "当前点库没有合适的推荐点",
};

export interface BringInResult {
  availableCount: number;
  excludedCount: number;
}

export interface JdPrefill {
  jdText: string;
  nonce: number;
}

interface JdMatchPanelProps {
  userId: string;
  onBringInRecommendedPoints: (pointIds: string[]) => Promise<BringInResult>;
  onUseRequirementForGap: (requirement: string, jdText: string) => void;
  /** 来自 AI 增强主窗口统一输入框的预填（变更 ai-enhancement-single-window）；可选。 */
  prefill?: JdPrefill | null;
  /** 只读上报：当前面板是否有输入、进行中请求或结果。 */
  onStateChange?: (dirty: boolean) => void;
}

function jdMatchErrorMessage(error: unknown): string {
  if (error instanceof APIError && error.status === 400) {
    if (error.code === "SCENARIO_REQUIRED") {
      return "当前条件无法确定场景，请明确选择校招、实习或社招后重试";
    }
    if (error.code === "NO_CANDIDATE_POINTS") {
      return "点库中没有可选的点，请先录入或确认点后再匹配";
    }
  }
  return aiErrorMessage(error);
}

function collectRecommendedPointIds(result: ResumeSelectionResponse): string[] {
  const ids: string[] = [];
  for (const group of result.modules) {
    for (const entry of group.projects) {
      for (const point of entry.points) {
        if (!ids.includes(point.id)) ids.push(point.id);
      }
    }
  }
  return ids;
}

export function JdMatchPanel({
  userId,
  onBringInRecommendedPoints,
  onUseRequirementForGap,
  prefill,
  onStateChange,
}: JdMatchPanelProps) {
  const [jdText, setJdText] = useState("");
  const [scenario, setScenario] = useState(SCENARIO_UNSPECIFIED);
  const [matching, setMatching] = useState(false);
  const [result, setResult] = useState<ResumeSelectionResponse | null>(null);
  const [matchedJd, setMatchedJd] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [bringMessage, setBringMessage] = useState<string | null>(null);
  const [bringingIn, setBringingIn] = useState(false);

  useEffect(() => {
    if (!prefill) return;
    setJdText(prefill.jdText);
    setResult(null);
    setMatchedJd("");
    setError(null);
    setBringMessage(null);
  }, [prefill]);

  const dirty =
    jdText.trim().length > 0 ||
    matching ||
    bringingIn ||
    result !== null ||
    error !== null;

  useEffect(() => {
    onStateChange?.(dirty);
  }, [dirty, onStateChange]);

  const handleMatch = async () => {
    if (matching) return;
    const trimmed = jdText.trim();
    if (!trimmed) {
      setError("请填写 JD 文本");
      return;
    }
    if (trimmed.length > MAX_JD_LENGTH) {
      setError(`JD 文本不能超过 ${MAX_JD_LENGTH} 字`);
      return;
    }
    setMatching(true);
    setError(null);
    setBringMessage(null);
    try {
      const data =
        scenario === SCENARIO_UNSPECIFIED
          ? { jd_text: trimmed }
          : { jd_text: trimmed, scenario: scenario as ScenarioKey };
      const response = await apiClient.selectPointsByJd(userId, data);
      setResult(response);
      setMatchedJd(trimmed);
    } catch (e) {
      setError(jdMatchErrorMessage(e));
    } finally {
      setMatching(false);
    }
  };

  const handleBringIn = async () => {
    if (!result || bringingIn) return;
    setError(null);
    setBringMessage(null);
    const ids = collectRecommendedPointIds(result);
    if (ids.length === 0) {
      setBringMessage("没有可带入的推荐点，当前选择未改变。");
      return;
    }
    setBringingIn(true);
    try {
      const outcome = await onBringInRecommendedPoints(ids);
      if (outcome.availableCount === 0) {
        setBringMessage("推荐点当前都不可选或已不存在，当前选择未改变。");
      } else if (outcome.excludedCount > 0) {
        setBringMessage(
          `已带入 ${outcome.availableCount} 个点到信息库面板，已排除 ${outcome.excludedCount} 个不可选或不存在的推荐点。`
        );
      } else {
        setBringMessage(`已带入 ${outcome.availableCount} 个点到信息库面板。`);
      }
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBringingIn(false);
    }
  };

  return (
    <div className="space-y-4">
      <div>
        <h3 className="text-base font-semibold">JD 匹配选点</h3>
        <p className="text-sm text-muted-foreground">
          粘贴 JD 获取要求拆解与推荐点，只读预览后可将可用推荐点带入信息库面板勾选。
        </p>
      </div>

      <div className="space-y-2">
        <Textarea
          value={jdText}
          onChange={(e) => setJdText(e.target.value)}
          placeholder="粘贴 JD 文本（最多 10000 字）"
          rows={4}
          disabled={matching}
        />
        <div className="flex flex-wrap items-center gap-2">
          <div className="w-56">
            <Select value={scenario} onValueChange={setScenario} disabled={matching}>
              <SelectTrigger>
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
          <Button type="button" onClick={handleMatch} disabled={matching}>
            {matching ? "匹配中…" : "匹配选点"}
          </Button>
          <span className="text-xs text-muted-foreground">{jdText.trim().length}/10000</span>
        </div>
      </div>

      {error && (
        <div role="alert" className="rounded-md border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </div>
      )}
      {bringMessage && (
        <div className="rounded-md border border-blue-300 bg-blue-50 px-3 py-2 text-sm text-blue-800">
          {bringMessage}
        </div>
      )}

      {result && (() => {
        const uncoveredIds = new Set(result.uncovered_requirements.map((req) => req.id));
        const coveredRequirements = result.jd_requirements.filter((req) => !uncoveredIds.has(req.id));
        const recommendedPointIds = collectRecommendedPointIds(result);
        const coverageRate = result.jd_requirements.length > 0
          ? Math.round((coveredRequirements.length / result.jd_requirements.length) * 100)
          : 0;
        const pointRequirementText = new Map<string, string[]>();
        for (const group of result.modules) {
          for (const entry of group.projects) {
            for (const point of entry.points) {
              for (const rid of point.matched_requirements) {
                const list = pointRequirementText.get(rid) ?? [];
                if (!list.includes(point.line)) list.push(point.line);
                pointRequirementText.set(rid, list);
              }
            }
          }
        }

        return (
        <div className="space-y-4 rounded-md border p-3">
          <div className="space-y-2 rounded-md border border-slate-200 bg-slate-50 p-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-sm font-semibold text-slate-900">JD 诊断概览</span>
                <Badge variant="secondary">场景：{SCENARIO_LABELS[result.scenario] ?? result.scenario}</Badge>
              </div>
              <Button type="button" size="sm" onClick={handleBringIn} disabled={bringingIn}>
                {bringingIn ? "带入中…" : "带入选点"}
              </Button>
            </div>
            <div className="flex flex-wrap items-center gap-4 text-sm">
              <span className="text-emerald-700">已覆盖 {coveredRequirements.length}</span>
              <span className="text-red-700">未覆盖 {result.uncovered_requirements.length}</span>
              <span className="text-slate-700">推荐点 {recommendedPointIds.length}</span>
              <span className="text-xs text-muted-foreground">
                覆盖率 {coverageRate}%（{coveredRequirements.length}/{result.jd_requirements.length}）
              </span>
            </div>
            <div className="h-1.5 w-full overflow-hidden rounded-full bg-red-100">
              <div
                className="h-full rounded-full bg-emerald-500"
                style={{ width: `${coverageRate}%` }}
              />
            </div>
          </div>

          <div className="space-y-3">
            <h4 className="text-sm font-medium">要求诊断</h4>
            {result.jd_requirements.length === 0 ? (
              <p className="text-sm text-muted-foreground">未拆解出明确要求。</p>
            ) : (
              <>
                <div className="space-y-1.5 rounded-md border border-emerald-200 bg-emerald-50/60 p-2.5">
                  <p className="text-xs font-medium text-emerald-800">
                    已覆盖要求（{coveredRequirements.length}）
                  </p>
                  {coveredRequirements.length === 0 ? (
                    <p className="text-xs text-emerald-800/80">暂未覆盖任何要求。</p>
                  ) : (
                    <ul className="space-y-1.5 text-sm">
                      {coveredRequirements.map((req) => (
                        <li key={req.id} className="text-slate-800">
                          <span className="mr-1 text-xs text-emerald-700">{req.id}</span>
                          {req.text}
                          {(pointRequirementText.get(req.id)?.length ?? 0) > 0 && (
                            <p className="mt-0.5 text-xs text-muted-foreground">
                              覆盖点：{pointRequirementText.get(req.id)?.join("；")}
                            </p>
                          )}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
                <div className="space-y-1.5 rounded-md border border-red-200 bg-red-50/60 p-2.5">
                  <p className="text-xs font-medium text-red-800">
                    未覆盖要求（{result.uncovered_requirements.length}）
                  </p>
                  {result.uncovered_requirements.length === 0 ? (
                    <p className="text-xs text-red-800/80">所有要求均有推荐点覆盖。</p>
                  ) : (
                    <ul className="space-y-2">
                      {result.uncovered_requirements.map((req) => (
                        <li
                          key={req.id}
                          className="flex flex-wrap items-center justify-between gap-2 rounded border border-red-200 bg-white p-2 text-sm"
                        >
                          <span>
                            <span className="mr-1 text-xs text-red-700">{req.id}</span>
                            {req.text}
                          </span>
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() => onUseRequirementForGap(req.text, matchedJd)}
                          >
                            用此要求补点
                          </Button>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </>
            )}
          </div>

          <div className="space-y-3">
            <h4 className="text-sm font-medium">推荐建议卡</h4>
            {result.modules.every((group) => group.projects.length === 0) ? (
              <p className="text-sm text-muted-foreground">没有推荐的项目与点。</p>
            ) : (
              result.modules.map((group) => (
                <div key={group.key} className="space-y-2">
                  <div className="text-sm font-medium">{group.title}</div>
                  {group.projects.map((entry) => (
                    <div key={entry.project.id} className="space-y-2 rounded-md border bg-white p-2.5">
                      <div>
                        <div className="text-sm font-medium">
                          {entry.project.name}
                          <span className="ml-2 text-xs font-normal text-muted-foreground">
                            {[entry.project.organization, entry.project.role, entry.project.time]
                              .filter(Boolean)
                              .join(" · ")}
                          </span>
                        </div>
                        {entry.reason && (
                          <p className="text-xs text-muted-foreground">项目理由：{entry.reason}</p>
                        )}
                      </div>
                      <ul className="space-y-2">
                        {entry.points.map((point) => (
                          <li key={point.id} className="rounded border border-slate-200 bg-slate-50/50 p-2 text-sm">
                            <div>{point.line}</div>
                            <div className="mt-1 flex flex-wrap items-center gap-1">
                              {point.tags.map((tag) => (
                                <Badge key={tag} variant="outline">
                                  {tag}
                                </Badge>
                              ))}
                              {point.metric && (
                                <Badge variant="secondary">量化：{point.metric}</Badge>
                              )}
                              {point.matched_requirements.map((rid) => (
                                <Badge key={rid} variant="secondary" className="bg-emerald-50 text-emerald-700">
                                  命中 {rid}
                                </Badge>
                              ))}
                            </div>
                            {point.reason && (
                              <p className="mt-1 text-xs text-muted-foreground">理由：{point.reason}</p>
                            )}
                            {point.matched_requirements.length > 0 && (
                              <p className="mt-1 text-xs text-muted-foreground">
                                对应要求：{point.matched_requirements.join("、")}
                              </p>
                            )}
                          </li>
                        ))}
                      </ul>
                    </div>
                  ))}
                </div>
              ))
            )}
          </div>

          {result.hints.length > 0 && (
            <div>
              <h4 className="text-sm font-medium">提示</h4>
              <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-muted-foreground">
                {result.hints.map((hint, index) => (
                  <li key={`${hint}-${index}`}>{HINT_LABELS[hint] ?? hint}</li>
                ))}
              </ul>
            </div>
          )}

          {result.warnings.length > 0 && (
            <div>
              <h4 className="text-sm font-medium">警告</h4>
              <ul className="mt-1 list-disc space-y-1 pl-5 text-sm text-amber-700">
                {result.warnings.map((warning, index) => (
                  <li key={`${warning.code}-${index}`}>{warning.message}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
        );
      })()}
    </div>
  );
}
