"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { APIError, apiClient } from "@/lib/api-client";
import type { ResumeSelectionResponse, ScenarioKey, SelectedAlternative } from "@/types";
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
  /** true：来自统一输入框的主动提交，带入后立即按当前场景开始匹配。 */
  autoMatch?: boolean;
}

interface JdMatchPanelProps {
  userId: string;
  onBringInRecommendedPoints: (pointIds: string[]) => Promise<BringInResult>;
  onUseRequirementForGap: (requirement: string, jdText: string) => void;
  /** 来自 AI 增强主窗口统一输入框的预填；可选。 */
  prefill?: JdPrefill | null;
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

interface ExpressionSwitcherProps {
  point: NonNullable<ResumeSelectionResponse["modules"]>[number]["projects"][number]["points"][number];
  onSwitch: (pointId: string, expressionId: string | null, alternativeId: string) => void;
}

/** D10：建议卡上的表达切换器——切换即时反映预览，只改本次选择，不落点库。 */
function ExpressionSwitcher({ point, onSwitch }: ExpressionSwitcherProps) {
  const alternatives = point.alternatives ?? [];
  if (alternatives.length === 0) return null;
  return (
    <div className="mt-1 flex flex-wrap items-center gap-1.5">
      <span className="text-xs text-slate-500">表达切换：</span>
      <button
        type="button"
        className={`rounded px-1.5 py-0.5 text-xs ring-1 ${
          point.expression_id == null || point.expression_id === undefined
            ? "bg-blue-600 text-white ring-blue-600"
            : "bg-white text-slate-600 ring-slate-300 hover:bg-slate-50"
        }`}
        onClick={() => onSwitch(point.id, null, alternatives[0].id)}
      >
        {point.line.slice(0, 18)}
      </button>
      {alternatives.map((alt) => (
        <button
          key={alt.id}
          type="button"
          className={`rounded px-1.5 py-0.5 text-xs ring-1 ${
            point.expression_id === alt.id
              ? "bg-blue-600 text-white ring-blue-600"
              : "bg-white text-slate-600 ring-slate-300 hover:bg-slate-50"
          }`}
          onClick={() => onSwitch(point.id, alt.id, alternatives[0].id)}
        >
          {alt.line.slice(0, 18)}
          {alt.direction ? `［${alt.direction}］` : ""}
          {alt.is_default ? "（默认）" : ""}
        </button>
      ))}
    </div>
  );
}

export function JdMatchPanel({
  userId,
  onBringInRecommendedPoints,
  onUseRequirementForGap,
  prefill,
}: JdMatchPanelProps) {
  const [jdText, setJdText] = useState("");
  const [scenario, setScenario] = useState(SCENARIO_UNSPECIFIED);
  const [matching, setMatching] = useState(false);
  const [result, setResult] = useState<ResumeSelectionResponse | null>(null);
  const [matchedJd, setMatchedJd] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [bringMessage, setBringMessage] = useState<string | null>(null);
  const [bringingIn, setBringingIn] = useState(false);
  const lastPrefillNonce = useRef<number | null>(null);

  // D10：表达切换只改本次匹配结果对象（本地预览），不落点库不动已有简历
  const handleExpressionSwitch = (pointId: string, expressionId: string | null) => {
    setResult((prev) => {
      if (!prev) return prev;
      const next = structuredClone(prev);
      for (const group of next.modules) {
        for (const entry of group.projects) {
          for (const point of entry.points) {
            if (point.id !== pointId) continue;
            const current: SelectedAlternative = {
              id: point.expression_id ?? "",
              line: point.line,
              tags: point.tags,
              metric: point.metric ?? null,
              direction: point.direction ?? null,
              is_default: false,
            };
            const target =
              expressionId === null
                ? (point.alternatives ?? []).find((alt) => alt.is_default) ?? null
                : (point.alternatives ?? []).find((alt) => alt.id === expressionId) ?? null;
            if (!target) return next;
            point.line = target.line;
            point.tags = target.tags ?? [];
            point.metric = target.metric ?? null;
            point.direction = target.direction ?? null;
            point.expression_id = target.is_default ? null : target.id;
            const remaining = (point.alternatives ?? []).filter((alt) => alt.id !== target.id);
            // 当前所选（若非默认切回）回进 alternatives，保持"正文之外的表达都在 alternatives"
            const currentIsDefault =
              expressionId === null || current.id === "";
            if (!currentIsDefault && current.id) {
              remaining.push(current);
            }
            point.alternatives = remaining;
          }
        }
      }
      return next;
    });
  };

  const runMatch = useCallback(
    async (text: string, scenarioValue: string) => {
      const trimmed = text.trim();
      if (!trimmed) {
        setError("请填写 JD 文本，请在下方统一输入框输入后再试");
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
          scenarioValue === SCENARIO_UNSPECIFIED
            ? { jd_text: trimmed }
            : { jd_text: trimmed, scenario: scenarioValue as ScenarioKey };
        const response = await apiClient.selectPointsByJd(userId, data);
        setResult(response);
        setMatchedJd(trimmed);
      } catch (e) {
        setError(jdMatchErrorMessage(e));
      } finally {
        setMatching(false);
      }
    },
    [userId]
  );

  useEffect(() => {
    if (!prefill || lastPrefillNonce.current === prefill.nonce) return;
    lastPrefillNonce.current = prefill.nonce;
    setJdText(prefill.jdText);
    setResult(null);
    setMatchedJd("");
    setError(null);
    setBringMessage(null);
    if (prefill.autoMatch && prefill.jdText.trim()) {
      void runMatch(prefill.jdText, scenario);
    }
  }, [prefill, runMatch, scenario]);

  const handleMatch = () => {
    if (matching) return;
    void runMatch(jdText, scenario);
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
          在下方统一输入框粘贴 JD 并发送，确认后自动匹配；也可在下方选场景后点「匹配选点」重试。只读预览后可带入信息库面板勾选。
        </p>
      </div>

      <div className="space-y-2">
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
          <Button type="button" onClick={handleMatch} disabled={matching || !jdText.trim()}>
            {matching ? "匹配中…" : "匹配选点"}
          </Button>
          <span className="text-xs text-muted-foreground">
            {jdText.trim() ? `JD 已载入 ${jdText.trim().length} 字` : "尚未载入 JD，请在下方统一输入框输入"}
          </span>
        </div>
        {jdText.trim() && (
          <details className="rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-600">
            <summary className="cursor-pointer select-none">查看已载入的 JD</summary>
            <p className="mt-2 max-h-40 overflow-y-auto whitespace-pre-wrap break-words">{jdText}</p>
          </details>
        )}
      </div>

      {error && (
        <div role="alert" className="rounded-md border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </div>
      )}
      {bringMessage && (
        <div className="rounded-md border border-hairline bg-hairline-soft px-3 py-2 text-sm text-body">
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
                            <div>
                              {point.line}
                              {point.direction && (
                                <span className="ml-2 rounded bg-blue-50 px-1.5 py-0.5 text-xs text-blue-700">
                                  方向：{point.direction}
                                </span>
                              )}
                            </div>
                            <ExpressionSwitcher point={point} onSwitch={handleExpressionSwitch} />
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
