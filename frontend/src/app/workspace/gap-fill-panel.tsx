"use client";

import { useEffect, useState } from "react";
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
import type { ExperiencePoint, GapTurn, GapWarning, Project } from "@/types";
import { aiErrorMessage } from "./ai-errors";
import { gapPrefillFromInput } from "./gap-prefill-helper";

export { gapPrefillFromInput };

const MAX_REQUIREMENT = 200;
const MAX_JD = 10000;
const MAX_ANSWER = 2000;
const MAX_HISTORY_TURNS = 6;
const MAX_HISTORY_QUESTION = 500;

/** 来自 AI 增强主窗口统一输入框的缺口预填：requirement 超过 200 字时截断到上限（逻辑在 gap-prefill-helper，便于单测）。 */

export interface GapPrefill {
  requirement: string;
  jdText: string;
  nonce: number;
}

interface GapFillPanelProps {
  userId: string;
  projects: Project[];
  onRefreshLibrary: () => Promise<void> | void;
  prefill?: GapPrefill | null;
  /** 只读上报：当前面板是否有输入、追问或结果。 */
  onStateChange?: (dirty: boolean) => void;
}

export function GapFillPanel({
  userId,
  projects,
  onRefreshLibrary,
  prefill,
  onStateChange,
}: GapFillPanelProps) {
  const [projectId, setProjectId] = useState("");
  const [requirement, setRequirement] = useState("");
  const [jdText, setJdText] = useState("");
  const [questions, setQuestions] = useState<string[]>([]);
  const [activeQuestion, setActiveQuestion] = useState("");
  const [followUp, setFollowUp] = useState<string | null>(null);
  const [answer, setAnswer] = useState("");
  const [history, setHistory] = useState<GapTurn[]>([]);
  const [warnings, setWarnings] = useState<GapWarning[]>([]);
  const [proposedPoints, setProposedPoints] = useState<ExperiencePoint[] | null>(null);
  const [asking, setAsking] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const busy = asking || submitting;
  const finished = proposedPoints !== null;

  useEffect(() => {
    if (!prefill) return;
    setRequirement(prefill.requirement);
    setJdText(prefill.jdText);
    setQuestions([]);
    setActiveQuestion("");
    setFollowUp(null);
    setAnswer("");
    setHistory([]);
    setWarnings([]);
    setProposedPoints(null);
    setError(null);
  }, [prefill]);

  const dirty =
    projectId.length > 0 ||
    requirement.trim().length > 0 ||
    jdText.trim().length > 0 ||
    questions.length > 0 ||
    history.length > 0 ||
    answer.trim().length > 0 ||
    proposedPoints !== null ||
    busy ||
    error !== null;

  useEffect(() => {
    onStateChange?.(dirty);
  }, [dirty, onStateChange]);

  const resetSession = () => {
    setQuestions([]);
    setActiveQuestion("");
    setFollowUp(null);
    setAnswer("");
    setHistory([]);
    setWarnings([]);
    setProposedPoints(null);
    setError(null);
  };

  const refreshLibrary = async () => {
    try {
      await onRefreshLibrary();
    } catch {
      // 父级负责展示点库刷新错误
    }
  };

  const buildPayloadBase = () => {
    const base: { requirement: string; project_id: string; jd_text?: string } = {
      requirement: requirement.trim(),
      project_id: projectId,
    };
    const trimmedJd = jdText.trim();
    if (trimmedJd) base.jd_text = trimmedJd;
    return base;
  };

  const validateInputs = (): string | null => {
    if (!projectId) {
      return projects.length === 0
        ? "点库还没有项目，请先在录入页创建项目"
        : "请选择目标项目";
    }
    const trimmedRequirement = requirement.trim();
    if (!trimmedRequirement) return "请填写需要补充的需求";
    if (trimmedRequirement.length > MAX_REQUIREMENT) {
      return `需求不能超过 ${MAX_REQUIREMENT} 字`;
    }
    if (jdText.trim().length > MAX_JD) return `JD 文本不能超过 ${MAX_JD} 字`;
    return null;
  };

  const handleAsk = async () => {
    if (busy) return;
    const validation = validateInputs();
    if (validation) {
      setError(validation);
      return;
    }
    setAsking(true);
    setError(null);
    try {
      const response = await apiClient.askGapQuestions(userId, buildPayloadBase());
      const joined = response.questions.join("\n");
      setQuestions(response.questions);
      setActiveQuestion(joined);
      setFollowUp(null);
      setAnswer("");
      setHistory([]);
      setWarnings([]);
      setProposedPoints(null);
    } catch (e) {
      setError(aiErrorMessage(e));
    } finally {
      setAsking(false);
    }
  };

  const handleSubmitAnswer = async () => {
    if (busy || finished || questions.length === 0) return;
    const trimmedAnswer = answer.trim();
    if (!trimmedAnswer) {
      setError("请填写回答");
      return;
    }
    if (trimmedAnswer.length > MAX_ANSWER) {
      setError(`回答不能超过 ${MAX_ANSWER} 字`);
      return;
    }
    const validation = validateInputs();
    if (validation) {
      setError(validation);
      return;
    }
    const questionForTurn = (activeQuestion.trim() || requirement.trim()).slice(
      0,
      MAX_HISTORY_QUESTION
    );
    const recentHistory = history.slice(-MAX_HISTORY_TURNS);
    if (!questionForTurn) {
      setError("当前没有可回答的问题，请重新获取追问");
      return;
    }

    setSubmitting(true);
    setError(null);
    try {
      const response = await apiClient.submitGapAnswer(userId, {
        ...buildPayloadBase(),
        answer: trimmedAnswer,
        history: recentHistory,
      });
      const nextHistory: GapTurn[] = [
        ...recentHistory,
        { question: questionForTurn, answer: trimmedAnswer },
      ].slice(-MAX_HISTORY_TURNS);
      setHistory(nextHistory);
      setAnswer("");
      setWarnings(response.warnings);
      if (response.status === "need_more") {
        const nextQuestion =
          (response.follow_up ?? "").trim() || "请继续补充更多信息";
        setFollowUp(nextQuestion);
        setActiveQuestion(nextQuestion);
        setProposedPoints(null);
      } else {
        setFollowUp(null);
        setProposedPoints(response.points);
        await refreshLibrary();
      }
    } catch (e) {
      setError(aiErrorMessage(e));
    } finally {
      setSubmitting(false);
    }
  };

  const handleChangeProject = (value: string) => {
    if (busy) return;
    setProjectId(value);
    resetSession();
  };

  return (
    <div className="space-y-4">
      <div>
        <h3 className="text-base font-semibold">缺口追问补点</h3>
        <p className="text-sm text-muted-foreground">
          针对未覆盖的要求，通过多轮追问补充细节，由 AI 生成建议点写入点库。
        </p>
      </div>

      <div className="grid gap-3 md:grid-cols-2">
        <label className="space-y-1 text-sm">
          <span>目标项目</span>
          <Select value={projectId} onValueChange={handleChangeProject} disabled={busy}>
            <SelectTrigger>
              <SelectValue placeholder="选择目标项目" />
            </SelectTrigger>
            <SelectContent>
              {projects.map((project) => (
                <SelectItem key={project.id} value={project.id}>
                  {project.name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </label>
        <label className="space-y-1 text-sm">
          <span>需求（最多 200 字）</span>
          <Input
            value={requirement}
            onChange={(e) => setRequirement(e.target.value)}
            placeholder="需要补充的经历要求"
            disabled={busy}
          />
        </label>
      </div>
      {projects.length === 0 && (
        <p className="text-sm text-muted-foreground">点库还没有项目，请先在录入页创建项目。</p>
      )}

      <div className="space-y-1">
        <label className="space-y-1 text-sm">
          <span>JD 文本（可选，最多 10000 字）</span>
          <Textarea
            value={jdText}
            onChange={(e) => setJdText(e.target.value)}
            placeholder="可选：粘贴完整 JD，留空则不发送 JD"
            rows={3}
            disabled={busy}
          />
        </label>
      </div>

      <div className="flex flex-wrap gap-2">
        <Button type="button" onClick={handleAsk} disabled={busy}>
          {asking ? "获取追问中…" : "获取追问"}
        </Button>
        <Button
          type="button"
          variant="outline"
          onClick={resetSession}
          disabled={busy}
        >
          开始新追问
        </Button>
      </div>

      {error && (
        <div role="alert" className="rounded-md border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </div>
      )}

      {questions.length > 0 && (
        <div className="space-y-3 rounded-md border p-3">
          <div>
            <h4 className="text-sm font-medium">追问问题</h4>
            <ol className="mt-1 list-decimal space-y-1 pl-5 text-sm">
              {questions.map((question, index) => (
                <li key={`${index}-${question}`}>{question}</li>
              ))}
            </ol>
          </div>

          {followUp && (
            <div className="rounded-md border border-blue-200 bg-blue-50 px-3 py-2 text-sm text-blue-900">
              <span className="font-medium">下一步追问：</span>
              {followUp}
            </div>
          )}

          {warnings.length > 0 && (
            <div className="rounded-md border border-amber-300 bg-amber-50 px-3 py-2 text-sm text-amber-800">
              <div className="font-medium">警告</div>
              <ul className="mt-1 list-disc space-y-1 pl-5">
                {warnings.map((warning, index) => (
                  <li key={`${warning.code}-${index}`}>
                    <span className="font-mono text-xs">{warning.code}</span> {warning.message}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {history.length > 0 && (
            <div className="text-xs text-muted-foreground">
              已提交 {history.length} 轮回答（最多携带最近 {MAX_HISTORY_TURNS} 轮）。
            </div>
          )}

          {!finished && (
            <div className="space-y-2">
              <label className="space-y-1 text-sm">
                <span>你的回答（最多 2000 字）</span>
                <Textarea
                  value={answer}
                  onChange={(e) => setAnswer(e.target.value)}
                  placeholder="补充具体细节、数字或成果"
                  rows={3}
                  disabled={busy}
                />
              </label>
              <div className="flex items-center gap-2">
                <Button type="button" onClick={handleSubmitAnswer} disabled={busy}>
                  {submitting ? "提交中…" : followUp ? "继续回答" : "提交回答"}
                </Button>
                <span className="text-xs text-muted-foreground">
                  {answer.trim().length}/{MAX_ANSWER}
                </span>
              </div>
            </div>
          )}

          {finished && proposedPoints && (
            <div className="space-y-2">
              <div className="text-sm font-medium">已生成建议点（可在 AI 草稿审阅中确认）</div>
              {proposedPoints.length === 0 ? (
                <p className="text-sm text-muted-foreground">本次未生成新的建议点。</p>
              ) : (
                <ul className="space-y-2">
                  {proposedPoints.map((point) => (
                    <li key={point.id} className="rounded border p-2 text-sm">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge variant="secondary">{point.status}</Badge>
                        <span>{point.line}</span>
                      </div>
                      <div className="mt-1 flex flex-wrap items-center gap-1">
                        {point.tags.map((tag) => (
                          <Badge key={tag} variant="outline">
                            {tag}
                          </Badge>
                        ))}
                        {point.metric && <Badge variant="secondary">量化：{point.metric}</Badge>}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
