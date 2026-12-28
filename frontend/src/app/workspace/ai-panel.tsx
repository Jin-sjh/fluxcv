"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  Lightbulb,
  Loader2,
  MessageSquare,
  Paperclip,
  Send,
  Sparkles,
  Trash2,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { apiClient } from "@/lib/api-client";
import type { ExperiencePoint, Project } from "@/types";
import { errorMessage } from "./errors";
import {
  appendMessage,
  clearAiConversation,
  loadAiConversation,
  makeMessage,
  saveAiConversation,
  summarizeInput,
  type AiConversationMessage,
} from "./ai-conversation";
import {
  composerMaxChars,
  composerPlaceholder,
  targetMaxChars,
  type GapPhase,
  type ImportMode,
} from "./ai-composer";
import { DraftReviewPanel } from "./draft-review-panel";
import {
  GapFillPanel,
  gapPrefillFromInput,
  type GapAnswerSubmit,
  type GapPrefill,
} from "./gap-fill-panel";
import {
  AI_IMPORT_PREFILL_MAX_CHARS,
  AI_INPUT_MAX_CHARS,
  AI_SECTIONS,
  detectAiIntent,
  sectionLabel,
  type AiSection,
} from "./ai-intent";
import { AiIntentDialog } from "./ai-intent-dialog";
import { JdMatchPanel, type BringInResult, type JdPrefill } from "./jd-match-panel";
import type { ImportSourcePrefill } from "./import-panel";
import { ResumeImportPanel } from "./resume-import-panel";
import {
  defaultTitleFromFilename,
  validateImportFile,
  type ResumeImportState,
} from "./use-resume-import";

export type { AiSection } from "./ai-intent";

/** 快捷 chips（参考图三枚 + 导入简历，补齐四个能力的手动入口）。 */
const QUICK_CHIPS: ReadonlyArray<{ section: (typeof AI_SECTIONS)[number]["value"]; label: string }> = [
  { section: "jd", label: "解析 JD" },
  { section: "gap", label: "补充项目细节" },
  { section: "import", label: "导入简历" },
  { section: "draft", label: "优化项目描述" },
];

interface AiPanelProps {
  userId: string;
  projects: Project[];
  points: ExperiencePoint[];
  libraryLoading: boolean;
  libraryError: string | null;
  onRefreshLibrary: () => Promise<void> | void;
  onSelectTab: (tab: "select") => void;
  onBringInRecommendedPoints: (pointIds: string[]) => Promise<BringInResult>;
  /** null 表示主窗口首页（欢迎态）；外部跳转（去确认/用此要求补点）直接设具体功能。 */
  section: AiSection | null;
  onSectionChange: (section: AiSection | null) => void;
  importState: ResumeImportState;
  onGoSnapshot: () => void;
}

export function AiPanel({
  userId,
  projects,
  points,
  libraryLoading,
  libraryError,
  onRefreshLibrary,
  onSelectTab,
  onBringInRecommendedPoints,
  section,
  onSectionChange,
  importState,
  onGoSnapshot,
}: AiPanelProps) {
  const [gapPrefill, setGapPrefill] = useState<GapPrefill | null>(null);
  const [jdPrefill, setJdPrefill] = useState<JdPrefill | null>(null);
  const [singleImportPrefill, setSingleImportPrefill] = useState<ImportSourcePrefill | null>(null);
  const [gapPhase, setGapPhase] = useState<GapPhase>("requirement");
  const [importMode, setImportMode] = useState<ImportMode>("full");
  const [gapAnswerSubmit, setGapAnswerSubmit] = useState<GapAnswerSubmit | null>(null);
  const nextNonce = useRef(1);
  /** 当前输入对应的用户消息 id：确认/取消/点选时补齐该消息的 section，不重复记一条 */
  const pendingInputId = useRef<string | null>(null);
  /** 该用户消息对应的原文：用户改动输入后再发送视为新一条，不复用旧消息 */
  const pendingInputRef = useRef<string | null>(null);

  const [messages, setMessages] = useState<AiConversationMessage[]>([]);
  const [hydratedUserId, setHydratedUserId] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const [inputError, setInputError] = useState<string | null>(null);
  const attachmentInputRef = useRef<HTMLInputElement>(null);
  const [attachmentBusy, setAttachmentBusy] = useState(false);
  const [attachmentError, setAttachmentError] = useState<string | null>(null);

  const [intentDialog, setIntentDialog] = useState<{ section: AiSection; reason: string } | null>(null);

  // 按 userId 读取持久化的对话记录；切换用户时重新加载并写回新用户的记录。
  useEffect(() => {
    setMessages(loadAiConversation(userId));
    setHydratedUserId(userId);
  }, [userId]);

  const updateMessages = useCallback(
    (updater: (prev: AiConversationMessage[]) => AiConversationMessage[]) => {
      setMessages((prev) => {
        const next = updater(prev);
        if (hydratedUserId) saveAiConversation(hydratedUserId, next);
        return next;
      });
    },
    [hydratedUserId]
  );

  const pushMessage = useCallback(
    (role: AiConversationMessage["role"], kind: AiConversationMessage["kind"], text: string, target: AiSection | null) => {
      updateMessages((prev) => appendMessage(prev, makeMessage(role, kind, text, target)));
    },
    [updateMessages]
  );

  // 外部入口（信息库「去确认」、JD「用此要求补点」）切到具体功能时记一条系统消息，方便在对话区看到。
  const lastSectionRef = useRef<AiSection | null>(section);
  const lastSectionRefInitialized = useRef(false);
  useEffect(() => {
    const previous = lastSectionRef.current;
    lastSectionRef.current = section;
    if (!section || section === previous) return;
    if (!lastSectionRefInitialized.current) {
      // 首次挂载不记（例如直接打开 /workspace?tab=ai 或已有 aiSection 的深链）
      lastSectionRefInitialized.current = true;
      return;
    }
    if (section === "draft" || section === "gap") {
      pushMessage("assistant", "system", `已进入「${sectionLabel(section)}」。`, section);
    }
  }, [section, pushMessage]);

  const clearInput = () => setInput("");

  /** 应用切换并带入输入：只更新目标功能，其他面板保持原样（窗口状态冻结保留）。 */
  const applySection = (target: AiSection, text: string, fromIntent: boolean) => {
    const trimmed = text.trim();
    let note = "";
    if (trimmed) {
      if (target === "jd") {
        setJdPrefill({
          jdText: trimmed.slice(0, AI_INPUT_MAX_CHARS),
          nonce: nextNonce.current,
          autoMatch: true,
        });
        nextNonce.current += 1;
        note = "，正在匹配选点";
      } else if (target === "gap") {
        setGapPrefill(gapPrefillFromInput(trimmed, nextNonce.current));
        nextNonce.current += 1;
        note = "，需求已带入";
      } else if (target === "import") {
        if (importMode === "single") {
          setSingleImportPrefill({
            text: trimmed.slice(0, AI_INPUT_MAX_CHARS),
            nonce: nextNonce.current,
          });
          nextNonce.current += 1;
          note = "，经历原文已带入";
        } else {
          importState.setText(trimmed.slice(0, AI_IMPORT_PREFILL_MAX_CHARS));
          note = "，简历原文已带入";
        }
      }
    }
    onSectionChange(target);
    pushMessage(
      "assistant",
      "intent",
      `${fromIntent ? "已切换" : "已进入"}到「${sectionLabel(target)}」${note}。`,
      target
    );
    clearInput();
    setInputError(null);
  };

  const attachSectionToMessage = (id: string | null, target: AiSection) => {
    if (!id) return;
    updateMessages((prev) =>
      prev.map((message) => (message.id === id ? { ...message, section: target } : message))
    );
  };

  const handleAttachmentFile = async (file: File) => {
    if (!userId || attachmentBusy) return;
    setInputError(null);
    const problem = validateImportFile(file);
    if (problem) {
      setAttachmentError(problem);
      return;
    }
    setAttachmentError(null);
    setAttachmentBusy(true);
    try {
      const result = await apiClient.extractImportFile(userId, file);
      importState.setText(result.text);
      importState.setFilename(result.filename);
      importState.setTitle(defaultTitleFromFilename(result.filename));
      setImportMode("full");
      onSectionChange("import");
      updateMessages((prev) =>
        appendMessage(prev, makeMessage("user", "input", `上传简历附件：${result.filename}`, "import"))
      );
      pushMessage(
        "assistant",
        "system",
        `已载入简历原文（${result.filename}），点击「保存原文并抽取经历」继续。`,
        "import"
      );
    } catch (err) {
      setAttachmentError(errorMessage(err));
    } finally {
      setAttachmentBusy(false);
    }
  };

  const submitText = () => {
    setAttachmentError(null);
    const trimmed = input.trim();
    if (!trimmed) {
      setInputError("请先输入要处理的内容，或点上方按钮选择功能");
      return;
    }
    const limit = composerMaxChars(section, importMode, gapPhase);
    if (trimmed.length > limit) {
      setInputError(`输入不能超过 ${limit} 字`);
      return;
    }
    setInputError(null);

    if (section === "jd") {
      updateMessages((prev) => appendMessage(prev, makeMessage("user", "input", trimmed, "jd")));
      setJdPrefill({ jdText: trimmed, nonce: nextNonce.current, autoMatch: true });
      nextNonce.current += 1;
      pushMessage("assistant", "system", "已载入新的 JD，正在重新匹配选点。", "jd");
      clearInput();
      return;
    }

    if (section === "gap") {
      if (gapPhase === "answer") {
        updateMessages((prev) => appendMessage(prev, makeMessage("user", "input", trimmed, "gap")));
        setGapAnswerSubmit({ text: trimmed, nonce: nextNonce.current });
        nextNonce.current += 1;
        clearInput();
        return;
      }
      updateMessages((prev) => appendMessage(prev, makeMessage("user", "input", trimmed, "gap")));
      setGapPrefill(gapPrefillFromInput(trimmed, nextNonce.current));
      nextNonce.current += 1;
      pushMessage("assistant", "system", "已带入需求，选择目标项目后点击「获取追问」。", "gap");
      clearInput();
      return;
    }

    if (section === "import") {
      updateMessages((prev) => appendMessage(prev, makeMessage("user", "input", trimmed, "import")));
      if (importMode === "single") {
        setSingleImportPrefill({ text: trimmed, nonce: nextNonce.current });
        nextNonce.current += 1;
        pushMessage("assistant", "system", "已载入经历原文，点击「抽取草稿」继续。", "import");
      } else {
        importState.setText(trimmed.slice(0, AI_IMPORT_PREFILL_MAX_CHARS));
        pushMessage("assistant", "system", "已载入简历原文，点击「保存原文并抽取经历」继续。", "import");
      }
      clearInput();
      return;
    }

    // 首页或草稿审阅：按规则判断功能并请用户确认
    const intent = detectAiIntent(trimmed);
    const alreadyHandled =
      pendingInputId.current !== null &&
      messages.some((message) => message.id === pendingInputId.current);
    if (alreadyHandled && input === pendingInputRef.current) {
      // 上一轮输入已记在对话里且未改动（未识别或取消确认后再次发送）：只重新弹出确认/点选，不重复记用户消息
      if (intent) {
        setIntentDialog({ section: intent.section, reason: intent.reason });
      } else if (messages[messages.length - 1]?.kind !== "system" || messages[messages.length - 1]?.role !== "assistant") {
        // 上一轮未识别后用户又发了别的、仍未识别：补一条系统提示并让四功能点选区重新出现
        pushMessage("assistant", "system", "仍没能确定这段输入该用哪个功能，请直接点选：", null);
      }
      return;
    }
    const userMessage = makeMessage("user", "input", trimmed, intent?.section ?? null);
    updateMessages((prev) => appendMessage(prev, userMessage));
    pendingInputId.current = userMessage.id;
    pendingInputRef.current = trimmed;
    if (intent) {
      setIntentDialog({ section: intent.section, reason: intent.reason });
      return;
    }
    pushMessage(
      "assistant",
      "system",
      "没能确定这段输入该用哪个功能，请直接点选：",
      null
    );
  };

  const handleConfirmIntent = (target: AiSection) => {
    const text = input;
    const trimmed = text.trim();
    const limit = targetMaxChars(target, importMode);
    if (trimmed.length > limit) {
      setIntentDialog(null);
      setInputError(`输入不能超过 ${limit} 字`);
      return;
    }
    attachSectionToMessage(pendingInputId.current, target);
    pendingInputId.current = null;
    setIntentDialog(null);
    applySection(target, text, true);
  };

  const handleCancelIntent = () => {
    // 取消后输入仍保留在输入框，下次再发送同一内容视为同一轮确认，不重复记用户消息
    setIntentDialog(null);
  };

  const handlePickSection = (target: AiSection) => {
    const text = input;
    const trimmed = text.trim();
    if (!trimmed) {
      if (section === target) return;
      applySection(target, "", false);
      return;
    }
    const limit = targetMaxChars(target, importMode);
    if (trimmed.length > limit) {
      setInputError(`输入不能超过 ${limit} 字`);
      return;
    }
    if (pendingInputId.current) {
      attachSectionToMessage(pendingInputId.current, target);
    } else {
      // 输入框里已有内容但尚未记入对话：先记一条用户消息再切换
      updateMessages((prev) => appendMessage(prev, makeMessage("user", "input", text, target)));
    }
    pendingInputId.current = null;
    applySection(target, text, false);
  };

  const handleAnswerFailed = useCallback((text: string) => {
    setInputError(null);
    setInput((prev) => (prev.trim() ? prev : text));
  }, []);

  const handleClearConversation = () => {
    clearAiConversation(userId);
    setMessages([]);
    setInputError(null);
  };

  const handleUseRequirementForGap = (requirement: string, jdText: string) => {
    setGapPrefill({ requirement, jdText, nonce: nextNonce.current });
    nextNonce.current += 1;
    pushMessage("assistant", "system", "已进入「缺口追问补点」，未覆盖要求已带入。", "gap");
    onSectionChange("gap");
  };

  const handleBringInRecommendedPoints = async (
    pointIds: string[]
  ): Promise<BringInResult> => {
    const result = await onBringInRecommendedPoints(pointIds);
    if (result.availableCount > 0) onSelectTab("select");
    pushMessage(
      "assistant",
      "result",
      result.availableCount > 0
        ? `已带入 ${result.availableCount} 个推荐点到信息库面板${result.excludedCount > 0 ? `，排除 ${result.excludedCount} 个不可选或不存在的推荐点` : ""}。`
        : "推荐点当前都不可选或已不存在，当前选择未改变。",
      "jd"
    );
    return result;
  };

  const reviewableCount = points.filter(
    (point) => point.status === "draft" || point.status === "suggested"
  ).length;
  const currentLabel = section ? sectionLabel(section) : null;
  const composerLimit = composerMaxChars(section, importMode, gapPhase);
  const placeholder = composerPlaceholder(section, importMode, gapPhase);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-slate-900">AI 增强</h2>
          <p className="text-sm text-muted-foreground">
            粘贴 JD、简历原文或描述你想做什么，我来判断功能并带你完成处理。
          </p>
        </div>
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={handleClearConversation}
          disabled={messages.length === 0}
          className="gap-1"
        >
          <Trash2 className="h-4 w-4" aria-hidden />
          清空对话
        </Button>
      </div>

      <div className="grid gap-4 lg:grid-cols-[minmax(320px,400px)_minmax(0,1fr)] lg:items-start">
        {/* 左侧：对话与唯一统一输入 */}
        <section
          aria-label="AI 对话"
          className="flex min-h-[360px] flex-col overflow-hidden rounded-lg border bg-white lg:sticky lg:top-0 lg:max-h-[calc(94vh-150px)] lg:self-start"
        >
          <div className="flex items-center justify-between gap-2 border-b px-3 py-2 text-sm font-medium text-slate-700">
            <span className="flex items-center gap-2">
              <MessageSquare className="h-4 w-4" aria-hidden />
              对话
            </span>
            {currentLabel && <Badge variant="secondary">{currentLabel}</Badge>}
          </div>
          <div className="min-h-[96px] flex-1 space-y-3 overflow-y-auto px-3 py-3">
            <div className="flex gap-2">
              <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-slate-900 text-white">
                <Sparkles className="h-3.5 w-3.5" aria-hidden />
              </span>
              <div className="rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-700">
                告诉我你想做什么：粘贴一段 JD、补充经历细节、导入简历或审阅草稿，我会判断要用的功能并请你确认。也可以直接点下方按钮。
              </div>
            </div>
            {messages.map((message) =>
              message.role === "user" ? (
                <div key={message.id} className="flex justify-end">
                  <div className="max-w-[85%] rounded-md bg-slate-900 px-3 py-2 text-sm text-white">
                    {summarizeInput(message.text)}
                  </div>
                </div>
              ) : (
                <div key={message.id} className="flex gap-2">
                  <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-ink text-white">
                    <Lightbulb className="h-3.5 w-3.5" aria-hidden />
                  </span>
                  <div className="space-y-1">
                    <div className="rounded-md border border-hairline bg-hairline-soft px-3 py-2 text-sm text-body">
                      {message.text}
                    </div>
                    {message.section && (
                      <Badge variant="secondary">{sectionLabel(message.section)}</Badge>
                    )}
                  </div>
                </div>
              )
            )}
          </div>

          {/* 未识别时的四功能点选：输入已记入对话且还没确定功能时，不论当前停留在哪个功能面板都让用户点选 */}
          {messages.length > 0 &&
            messages[messages.length - 1].kind === "system" &&
            messages[messages.length - 1].role === "assistant" &&
            pendingInputId.current !== null && (
              <div className="space-y-2 border-t px-3 py-2" aria-label="选择功能">
                <p className="text-xs text-muted-foreground">请点选要使用的功能：</p>
                <div className="grid gap-2 sm:grid-cols-2">
                  {AI_SECTIONS.map((option) => (
                    <Button
                      key={option.value}
                      type="button"
                      variant="outline"
                      size="sm"
                      className="h-auto justify-start whitespace-normal py-2 text-left"
                      onClick={() => handlePickSection(option.value)}
                    >
                      {option.label}
                    </Button>
                  ))}
                </div>
              </div>
            )}

          <div className="space-y-2 border-t px-3 py-3">
            <div className="flex flex-wrap gap-1.5">
              {QUICK_CHIPS.map((chip) => (
                <Button
                  key={chip.section}
                  type="button"
                  variant={section === chip.section ? "secondary" : "outline"}
                  size="sm"
                  className="h-7 rounded-full px-3 text-xs"
                  onClick={() => handlePickSection(chip.section)}
                >
                  {chip.label}
                </Button>
              ))}
            </div>
            <Textarea
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={placeholder}
              rows={3}
              aria-label="AI 增强输入"
            />
            {attachmentError && (
              <p role="alert" className="text-xs text-red-700">
                {attachmentError}
              </p>
            )}
            {inputError && (
              <p role="alert" className="text-xs text-red-700">
                {inputError}
              </p>
            )}
            <div className="flex items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <input
                  ref={attachmentInputRef}
                  type="file"
                  accept=".md,.txt,.pdf,.docx"
                  className="hidden"
                  aria-label="添加简历附件"
                  onChange={(e) => {
                    const file = e.target.files?.[0];
                    e.target.value = "";
                    if (file) void handleAttachmentFile(file);
                  }}
                />
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => attachmentInputRef.current?.click()}
                  disabled={attachmentBusy}
                  aria-label="添加附件"
                  className="gap-1"
                >
                  {attachmentBusy ? (
                    <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
                  ) : (
                    <Paperclip className="h-4 w-4" aria-hidden />
                  )}
                  {attachmentBusy ? "读取中…" : "添加附件"}
                </Button>
                <span className="text-xs text-muted-foreground">
                  {input.trim().length}/{composerLimit}
                </span>
              </div>
              <Button type="button" size="sm" onClick={submitText} className="gap-1">
                <Send className="h-4 w-4" aria-hidden />
                发送
              </Button>
            </div>
          </div>
        </section>

        {/* 右侧：当前功能处理结果（四面板常驻挂载，用 hidden 切换，状态冻结保留） */}
        <aside aria-label="AI 处理区" className="min-w-0 rounded-lg border bg-white p-3">
          {section === null ? (
            <div className="flex min-h-[240px] flex-col items-center justify-center gap-2 rounded-md border border-dashed border-slate-200 bg-slate-50/60 px-4 py-8 text-center text-sm text-slate-500">
              <Sparkles className="h-5 w-5 text-slate-400" aria-hidden />
              <p>在左侧输入内容，或点选快捷按钮开始。</p>
              <p className="text-xs">进入功能后，这里只展示结果与操作。</p>
            </div>
          ) : (
            <div className="mb-2 flex items-center justify-between gap-2">
              <span className="text-xs text-muted-foreground">
                当前功能：<span className="font-medium text-slate-900">{currentLabel}</span>
                {section === "draft" && `（${reviewableCount} 个待确认点）`}
              </span>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => onSectionChange(null)}
              >
                返回主窗口
              </Button>
            </div>
          )}

          <div hidden={section !== "jd"} data-ai-panel="jd">
            <JdMatchPanel
              userId={userId}
              onBringInRecommendedPoints={handleBringInRecommendedPoints}
              onUseRequirementForGap={handleUseRequirementForGap}
              prefill={jdPrefill}
            />
          </div>

          <div hidden={section !== "gap"} data-ai-panel="gap">
            <GapFillPanel
              userId={userId}
              projects={projects}
              onRefreshLibrary={onRefreshLibrary}
              prefill={gapPrefill}
              answerSubmit={gapAnswerSubmit}
              onPhaseChange={setGapPhase}
              onAnswerFailed={handleAnswerFailed}
            />
          </div>

          <div hidden={section !== "import"} data-ai-panel="import">
            <ResumeImportPanel
              userId={userId}
              state={importState}
              aiAvailable
              projects={projects}
              points={points}
              onRefreshLibrary={onRefreshLibrary}
              onGoSnapshot={onGoSnapshot}
              sourceFromComposer
              singlePrefill={singleImportPrefill}
              mode={importMode}
              onModeChange={setImportMode}
            />
          </div>

          <div hidden={section !== "draft"} data-ai-panel="draft">
            <DraftReviewPanel
              userId={userId}
              projects={projects}
              points={points}
              libraryLoading={libraryLoading}
              libraryError={libraryError}
              onRefreshLibrary={onRefreshLibrary}
            />
          </div>
        </aside>
      </div>

      <AiIntentDialog
        open={intentDialog !== null}
        initialSection={intentDialog?.section ?? "jd"}
        reason={intentDialog?.reason ?? ""}
        onConfirm={handleConfirmIntent}
        onCancel={handleCancelIntent}
      />
    </div>
  );
}
