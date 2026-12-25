"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  FileText,
  Lightbulb,
  ListChecks,
  MessageSquare,
  Send,
  Sparkles,
  Target,
  Trash2,
  Wand2,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import type { ExperiencePoint, Project } from "@/types";
import {
  appendMessage,
  clearAiConversation,
  loadAiConversation,
  makeMessage,
  saveAiConversation,
  summarizeInput,
  type AiConversationMessage,
} from "./ai-conversation";
import { DraftReviewPanel } from "./draft-review-panel";
import { GapFillPanel, gapPrefillFromInput, type GapPrefill } from "./gap-fill-panel";
import {
  AI_INPUT_MAX_CHARS,
  AI_IMPORT_PREFILL_MAX_CHARS,
  AI_SECTIONS,
  detectAiIntent,
  sectionLabel,
  type AiSection,
} from "./ai-intent";
import { AiIntentDialog, AiSwitchConflictDialog } from "./ai-intent-dialog";
import { JdMatchPanel, type BringInResult, type JdPrefill } from "./jd-match-panel";
import { ResumeImportPanel } from "./resume-import-panel";
import type { ResumeImportState } from "./use-resume-import";

export type { AiSection } from "./ai-intent";

const SECTION_ICONS: Record<(typeof AI_SECTIONS)[number]["value"], typeof FileText> = {
  jd: Target,
  gap: ListChecks,
  import: FileText,
  draft: Wand2,
};

const SECTION_PLACEHOLDERS: Record<(typeof AI_SECTIONS)[number]["value"], string> = {
  jd: "粘贴 JD 或继续补充项目经历...",
  gap: "描述要补充的经历细节，切换后预填到需求输入框...",
  import: "粘贴简历原文后确认切换，会预填到导入面板...",
  draft: "输入「帮我看下草稿」快速进入 AI 草稿审阅...",
};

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

interface PendingAction {
  section: AiSection;
  text: string;
  nonce: number;
  /** true：来自意图确认弹窗；false：用户点 chip/功能列表直接选 */
  fromIntent: boolean;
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
  const nextNonce = useRef(1);
  /** 当前输入对应的用户消息 id：确认/取消/点选时补齐该消息的 section，不重复记一条 */
  const pendingInputId = useRef<string | null>(null);
  /** 该用户消息对应的原文：用户改动输入后再发送视为新一条，不复用旧消息 */
  const pendingInputRef = useRef<string | null>(null);

  const [messages, setMessages] = useState<AiConversationMessage[]>([]);
  const [hydratedUserId, setHydratedUserId] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const [inputError, setInputError] = useState<string | null>(null);

  const [intentDialog, setIntentDialog] = useState<{ section: AiSection; reason: string } | null>(null);
  const [conflictDialog, setConflictDialog] = useState<{
    currentSection: AiSection | null;
    target: AiSection;
    pending: PendingAction | null;
    text: string;
  } | null>(null);

  const [panelDirty, setPanelDirty] = useState<Record<AiSection, boolean>>({
    jd: false,
    gap: false,
    import: false,
    draft: false,
  });
  const dirtyCallback = useMemo(
    () => ({
      jd: (dirty: boolean) => setPanelDirty((prev) => (prev.jd === dirty ? prev : { ...prev, jd: dirty })),
      gap: (dirty: boolean) => setPanelDirty((prev) => (prev.gap === dirty ? prev : { ...prev, gap: dirty })),
      import: (dirty: boolean) =>
        setPanelDirty((prev) => (prev.import === dirty ? prev : { ...prev, import: dirty })),
    }),
    []
  );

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

  /** 应用切换并记下冲突弹窗确认时「从哪个功能离开」，不依赖自动关闭过程中的最新 section。 */
  const applySection = (
    target: AiSection,
    text: string,
    fromIntent: boolean,
    conflictFrom?: AiSection | null
  ) => {
    const trimmed = text.trim();
    let targetDirty = panelDirty[target];
    if (trimmed) {
      if (target === "jd") {
        setJdPrefill({ jdText: trimmed.slice(0, AI_INPUT_MAX_CHARS), nonce: nextNonce.current });
        nextNonce.current += 1;
        targetDirty = true;
      } else if (target === "gap") {
        setGapPrefill(gapPrefillFromInput(trimmed, nextNonce.current));
        nextNonce.current += 1;
        targetDirty = true;
      } else if (target === "import") {
        importState.setText(trimmed.slice(0, AI_IMPORT_PREFILL_MAX_CHARS));
        targetDirty = true;
      }
    }
    onSectionChange(target);
    setPanelDirty((prev) => ({ ...prev, [target]: targetDirty }));
    if (conflictFrom === "import" && target !== "import") {
      // 离开导入功能且用户选择覆盖：清空导入面板里未处理的原文与预览
      importState.setText("");
      pushMessage("assistant", "system", "已覆盖并放弃导入面板中未处理的内容。", target);
    }
    if (fromIntent) {
      pushMessage(
        "assistant",
        "intent",
        trimmed
          ? `已切换到「${sectionLabel(target)}」，输入已预填到对应面板。`
          : `已切换到「${sectionLabel(target)}」。`,
        target
      );
    } else {
      pushMessage("assistant", "intent", `已进入「${sectionLabel(target)}」。`, target);
    }
    clearInput();
    setInputError(null);
  };

  /** 确认切换流程：当前功能有未完成内容且目标功能不同 → 冲突弹窗；否则直接应用。
   *  fromConflict=true 表示冲突弹窗已经确认（用户已看过并选择覆盖），不再二次弹窗。 */
  const requestSection = (
    pending: PendingAction | null,
    target: AiSection,
    text: string,
    fromConflict = false
  ) => {
    const currentDirty =
      section !== null &&
      section !== target &&
      (panelDirty[section] ||
        (section === "import" &&
          (importState.text.trim().length > 0 ||
            importState.extraction !== null ||
            importState.savedSnapshot !== null)));
    if (currentDirty && !fromConflict) {
      setConflictDialog({ currentSection: section, target, pending, text });
      return;
    }
    applySection(target, text, pending?.fromIntent ?? false, fromConflict ? section : undefined);
  };

  const attachSectionToMessage = (id: string | null, target: AiSection) => {
    if (!id) return;
    updateMessages((prev) =>
      prev.map((message) => (message.id === id ? { ...message, section: target } : message))
    );
  };

  const submitText = () => {
    const trimmed = input.trim();
    if (!trimmed) {
      setInputError("请先输入要处理的内容，或点下方按钮选择功能");
      return;
    }
    if (trimmed.length > AI_INPUT_MAX_CHARS) {
      setInputError(`输入不能超过 ${AI_INPUT_MAX_CHARS} 字`);
      return;
    }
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
    setInputError(null);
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
    attachSectionToMessage(pendingInputId.current, target);
    pendingInputId.current = null;
    setIntentDialog(null);
    requestSection({ section: target, text, nonce: nextNonce.current, fromIntent: true }, target, text);
  };

  const handleCancelIntent = () => {
    // 取消后输入仍保留在输入框，下次再发送同一内容视为同一轮确认，不重复记用户消息
    setIntentDialog(null);
  };

  const handlePickSection = (target: AiSection) => {
    const text = input;
    if (text.trim()) {
      if (pendingInputId.current) {
        attachSectionToMessage(pendingInputId.current, target);
      } else {
        // 输入框里已有内容但尚未记入对话：先记一条用户消息再走冲突/切换
        updateMessages((prev) => appendMessage(prev, makeMessage("user", "input", text, target)));
      }
      pendingInputId.current = null;
      requestSection({ section: target, text, nonce: nextNonce.current, fromIntent: false }, target, text);
      return;
    }
    // 空输入直接点选功能：当前功能未完成时同样先确认（冲突弹窗即确认，不二次弹窗）
    const currentDirty =
      section !== null &&
      section !== target &&
      (panelDirty[section] ||
        (section === "import" &&
          (importState.text.trim().length > 0 ||
            importState.extraction !== null ||
            importState.savedSnapshot !== null)));
    if (currentDirty) {
      setConflictDialog({ currentSection: section, target, pending: null, text: "" });
      return;
    }
    applySection(target, "", false);
  };

  const handleChip = (target: AiSection) => {
    const text = input;
    if (text.trim()) {
      if (pendingInputId.current) {
        attachSectionToMessage(pendingInputId.current, target);
      } else {
        updateMessages((prev) => appendMessage(prev, makeMessage("user", "input", text, target)));
      }
      pendingInputId.current = null;
      requestSection({ section: target, text, nonce: nextNonce.current, fromIntent: false }, target, text);
      return;
    }
    const currentDirty =
      section !== null &&
      section !== target &&
      (panelDirty[section] ||
        (section === "import" &&
          (importState.text.trim().length > 0 ||
            importState.extraction !== null ||
            importState.savedSnapshot !== null)));
    if (currentDirty) {
      setConflictDialog({ currentSection: section, target, pending: null, text: "" });
      return;
    }
    applySection(target, "", false);
  };

  const handleConflictKeep = () => {
    setConflictDialog(null);
  };

  const handleConflictOverwrite = () => {
    if (!conflictDialog) return;
    const { target, pending, text } = conflictDialog;
    setConflictDialog(null);
    requestSection(pending, target, text, true);
  };

  const handleClearConversation = () => {
    clearAiConversation(userId);
    setMessages([]);
    setInputError(null);
  };

  const handleUseRequirementForGap = (requirement: string, jdText: string) => {
    setGapPrefill({ requirement, jdText, nonce: nextNonce.current });
    nextNonce.current += 1;
    pushMessage("assistant", "system", "已进入「缺口追问补点」，未覆盖要求已带入需求输入框。", "gap");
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

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-slate-900">AI 增强</h2>
          <p className="text-sm text-muted-foreground">
            粘贴岗位 JD，AI 自动拆解要求并生成简历优化建议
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

      <div className="grid gap-3 lg:grid-cols-[minmax(0,1fr)_260px]">
        {/* 左侧对话区 */}
        <section
          aria-label="AI 对话"
          className="flex min-h-[320px] max-h-[360px] flex-col overflow-hidden rounded-lg border bg-white"
        >
          <div className="flex items-center gap-2 border-b px-3 py-2 text-sm font-medium text-slate-700">
            <MessageSquare className="h-4 w-4" aria-hidden />
            对话
          </div>
          <div className="flex-1 space-y-3 overflow-y-auto px-3 py-3">
            <div className="flex gap-2">
              <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-slate-900 text-white">
                <Sparkles className="h-3.5 w-3.5" aria-hidden />
              </span>
              <div className="rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-700">
                我是 AI 增强助手。告诉我你想做什么——粘贴一段 JD、补充项目经历细节、导入简历或审阅草稿，
                我判断要用的功能并请你确认。也可以直接点下方按钮或右侧功能入口。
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
                  <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-blue-600 text-white">
                    <Lightbulb className="h-3.5 w-3.5" aria-hidden />
                  </span>
                  <div className="space-y-1">
                    <div className="rounded-md border border-blue-100 bg-blue-50/60 px-3 py-2 text-sm text-slate-800">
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

          {/* 未识别时的四功能点选：输入已记入对话且还没确定功能时，不论当前停留在哪个功能面板都让用户点选（点选走冲突语义） */}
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

          <div className="space-y-2 border-t px-3 py-2">
            <div className="flex flex-wrap gap-1.5">
              {QUICK_CHIPS.map((chip) => (
                <Button
                  key={chip.section}
                  type="button"
                  variant="outline"
                  size="sm"
                  className="h-7 rounded-full px-3 text-xs"
                  onClick={() => handleChip(chip.section)}
                >
                  {chip.label}
                </Button>
              ))}
            </div>
            <Textarea
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={
                section ? SECTION_PLACEHOLDERS[section] : "粘贴 JD 或继续补充项目经历..."
              }
              rows={2}
              aria-label="AI 增强输入"
            />
            {inputError && (
              <p role="alert" className="text-xs text-red-700">
                {inputError}
              </p>
            )}
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs text-muted-foreground">
                {input.trim().length}/{AI_INPUT_MAX_CHARS}
              </span>
              <Button type="button" size="sm" onClick={submitText} className="gap-1">
                <Send className="h-4 w-4" aria-hidden />
                发送
              </Button>
            </div>
          </div>
        </section>

        {/* 右侧结果/功能面板 */}
        <aside aria-label="AI 结果面板" className="space-y-3 rounded-lg border bg-white p-3">
          <div className="text-sm font-medium text-slate-700">结果与功能</div>
          <div className="space-y-1.5 text-xs text-muted-foreground">
            {currentLabel ? (
              <p>
                当前功能：<span className="font-medium text-slate-900">{currentLabel}</span>
              </p>
            ) : (
              <p>尚未进入处理功能。输入内容或点选下方功能开始。</p>
            )}
            {section === "jd" && <p>JD 匹配选点为只读预览，结果出来后可在面板中带入选点。</p>}
            {section === "gap" && (
              <p>
                点库共 {projects.length} 个项目；追问建议点会写入点库并在草稿审阅中确认。
              </p>
            )}
            {section === "import" && (
              <p>
                {importState.savedSnapshot
                  ? `已保存草稿快照「${importState.savedSnapshot.title}」。`
                  : importState.extraction
                    ? "已完成抽取，可在面板中核对候选与档案建议。"
                    : "粘贴或上传简历原文，保存为草稿快照并抽取经历候选。"}
              </p>
            )}
            {section === "draft" && (
              <p>
                当前有 {reviewableCount} 个待确认的草稿点或建议点。
              </p>
            )}
          </div>
          <div className="space-y-2">
            {AI_SECTIONS.map((option) => {
              const Icon = SECTION_ICONS[option.value];
              const active = section === option.value;
              return (
                <button
                  key={option.value}
                  type="button"
                  aria-pressed={active}
                  onClick={() => handleChip(option.value)}
                  className={
                    active
                      ? "flex w-full items-start gap-2 rounded-md border border-slate-900 bg-slate-50 px-2.5 py-2 text-left"
                      : "flex w-full items-start gap-2 rounded-md border border-slate-200 px-2.5 py-2 text-left hover:bg-slate-50"
                  }
                >
                  <Icon className="mt-0.5 h-4 w-4 shrink-0 text-slate-600" aria-hidden />
                  <span className="space-y-0.5">
                    <span className="block text-sm font-medium">{option.label}</span>
                    <span className="block text-xs text-muted-foreground">{option.description}</span>
                  </span>
                </button>
              );
            })}
          </div>
        </aside>
      </div>

      {/* 处理区：四个面板常驻挂载，用 hidden 切换（保留各自状态，等价原 Tabs forceMount） */}
      <div className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="text-sm font-medium text-slate-700">
            {currentLabel ? `当前处理：${currentLabel}` : "处理区"}
          </div>
          {section && (
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => onSectionChange(null)}
            >
              返回主窗口
            </Button>
          )}
        </div>

        {section === null && (
          <div className="rounded-md border border-dashed border-slate-300 bg-slate-50 px-3 py-4 text-sm text-slate-600">
            在上方输入框描述需求，或点选一个功能进入对应的处理面板。
          </div>
        )}

        <div hidden={section !== "jd"} data-ai-panel="jd">
          <JdMatchPanel
            userId={userId}
            onBringInRecommendedPoints={handleBringInRecommendedPoints}
            onUseRequirementForGap={handleUseRequirementForGap}
            prefill={jdPrefill}
            onStateChange={dirtyCallback.jd}
          />
        </div>

        <div hidden={section !== "gap"} data-ai-panel="gap">
          <GapFillPanel
            userId={userId}
            projects={projects}
            onRefreshLibrary={onRefreshLibrary}
            prefill={gapPrefill}
            onStateChange={dirtyCallback.gap}
          />
        </div>

        <div hidden={section !== "import"} data-ai-panel="import">
          <ResumeImportPanel
            userId={userId}
            state={importState}
            aiAvailable
            onRefreshLibrary={onRefreshLibrary}
            onGoSnapshot={onGoSnapshot}
            onStateChange={dirtyCallback.import}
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
      </div>

      <AiIntentDialog
        open={intentDialog !== null}
        initialSection={intentDialog?.section ?? "jd"}
        reason={intentDialog?.reason ?? ""}
        onConfirm={handleConfirmIntent}
        onCancel={handleCancelIntent}
      />

      <AiSwitchConflictDialog
        open={conflictDialog !== null}
        currentSection={conflictDialog?.currentSection ?? section}
        targetSection={conflictDialog?.target ?? "jd"}
        pendingText={conflictDialog?.text.trim() ? conflictDialog.text : ""}
        onKeep={handleConflictKeep}
        onOverwrite={handleConflictOverwrite}
      />
    </div>
  );
}
