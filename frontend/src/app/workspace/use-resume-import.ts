"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { apiClient } from "@/lib/api-client";
import { notifyCreditsChanged } from "@/lib/credits-events";
import type {
  ExperiencePoint,
  ImportCommitRequest,
  ImportCommitResult,
  ImportExtraction,
  ImportPointCandidate,
  ImportProfileCandidates,
  ImportProjectCandidate,
  ImportProjectDecision,
  ImportSuggestionTask,
  ImportSuggestionTaskCreated,
  ImportUpdateDecision,
  ProjectType,
  ResumeSnapshot,
  ScenarioKey,
} from "@/types";
import {
  SUGGESTION_INTERRUPTED_MESSAGE,
  aiErrorMessage,
  fixedLlmReasonMessage,
  suggestionTaskErrorMessage,
} from "./ai-errors";
import { errorMessage } from "./errors";
import {
  buildProfileSelection,
  countPatchItems,
  countEffectiveItems,
  mergeProfileSelection,
  type ProfileSelection,
} from "./import-profile-merge";
import { profileApplyErrorMessage } from "./profile-errors";

export const IMPORT_FILE_MAX_BYTES = 5 * 1024 * 1024;
export const IMPORT_SOURCE_MAX_CHARS = 100000;
export const IMPORT_TITLE_MAX_CHARS = 100;
export const SUPPORTED_IMPORT_EXTENSIONS = [".md", ".txt", ".pdf", ".docx"];
export const SUGGESTION_POLL_INTERVAL_MS = 2000;

export type SuggestionStage = "idle" | "pending" | "running" | "succeeded" | "failed";

export interface EditablePointRow {
  client_key: string;
  line: string;
  tags: string;
  metric: string;
  decision: "skip" | "import";
  duplicate: ImportPointCandidate["duplicate"];
}

export interface EditableProjectRow {
  client_key: string;
  name: string;
  organization: string;
  role: string;
  time: string;
  type: ProjectType;
  match: ImportProjectCandidate["match"];
  decision: "skip" | "new" | "merge";
  existingProjectId: string;
  points: EditablePointRow[];
}

function parseTags(raw: string): string[] {
  const seen: string[] = [];
  for (const part of raw.split(/[,，]/)) {
    const tag = part.trim();
    if (tag && !seen.includes(tag)) seen.push(tag);
  }
  return seen;
}

function decisionFromExtraction(extraction: ImportExtraction): EditableProjectRow[] {
  return extraction.projects.map((project) => {
    const hasMatch = project.match.kind !== "new" && project.match.candidates.length > 0;
    return {
      client_key: project.client_key,
      name: project.name,
      organization: project.organization,
      role: project.role,
      time: project.time,
      type: project.type,
      match: project.match,
      decision: hasMatch ? "skip" : "new",
      existingProjectId: hasMatch ? project.match.candidates[0].project_id : "",
      points: project.points.map((point) => ({
        client_key: point.client_key,
        line: point.line,
        tags: point.tags.join(", "),
        metric: point.metric ?? "",
        decision: point.duplicate.kind === "none" ? "import" : "skip",
        duplicate: point.duplicate,
      })),
    };
  });
}

export function defaultTitleFromFilename(filename: string): string {
  const base = filename.split(/[\\/]/).pop() ?? "";
  const withoutExt = base.replace(/\.[^.]+$/, "");
  return withoutExt.trim() || "导入的简历";
}

export function validateImportFile(file: File): string | null {
  const lower = file.name.toLowerCase();
  if (!SUPPORTED_IMPORT_EXTENSIONS.some((ext) => lower.endsWith(ext))) {
    return "仅支持 .md、.txt、.pdf、.docx 文件";
  }
  if (file.size > IMPORT_FILE_MAX_BYTES) {
    return "文件不能超过 5 MB";
  }
  if (file.size === 0) {
    return "文件不能为空";
  }
  return null;
}

export interface UseResumeImportOptions {
  aiAvailable: boolean;
  onSnapshotCreated?: (snapshot: ResumeSnapshot) => void | Promise<void>;
  onRefreshLibrary?: () => Promise<void> | void;
  onProfileApplied?: () => Promise<void> | void;
}

export function useResumeImport(userId: string | null, options: UseResumeImportOptions) {
  const { aiAvailable, onSnapshotCreated, onRefreshLibrary, onProfileApplied } = options;

  const [text, setText] = useState("");
  const [title, setTitle] = useState("");
  const [filename, setFilename] = useState("");
  const [scenario, setScenario] = useState<ScenarioKey | "">("");
  const [defaultScenario, setDefaultScenario] = useState<ScenarioKey | null>(null);
  const [saving, setSaving] = useState(false);
  const [extracting, setExtracting] = useState(false);
  const [committing, setCommitting] = useState(false);
  const [commitFailed, setCommitFailed] = useState(false);
  const [savedSnapshot, setSavedSnapshot] = useState<ResumeSnapshot | null>(null);
  const [extraction, setExtraction] = useState<ImportExtraction | null>(null);
  const [projectRows, setProjectRows] = useState<EditableProjectRow[]>([]);
  const [updateConfirms, setUpdateConfirms] = useState<Record<string, boolean>>({});
  const [commitResult, setCommitResult] = useState<ImportCommitResult | null>(null);
  const [clientKeyToProjectId, setClientKeyToProjectId] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [aiError, setAiError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [profileSelection, setProfileSelection] = useState<ProfileSelection | null>(null);
  const [profileBaselineFailed, setProfileBaselineFailed] = useState(false);
  const [profileApplying, setProfileApplying] = useState(false);
  const [profileApplyError, setProfileApplyError] = useState<string | null>(null);
  const [profileApplyMessage, setProfileApplyMessage] = useState<string | null>(null);
  const [suggestionStatus, setSuggestionStatus] = useState<SuggestionStage>("idle");
  const [suggestionError, setSuggestionError] = useState<string | null>(null);
  const [suggestionStartedAt, setSuggestionStartedAt] = useState<number | null>(null);

  const runGenerationRef = useRef(0);
  const extractGenerationRef = useRef(0);
  const activeTaskIdRef = useRef<string | null>(null);
  const pollTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const activeSuggestionTextRef = useRef<string | null>(null);
  const suggestionStatusRef = useRef<SuggestionStage>("idle");

  const setSuggestionStage = useCallback((next: SuggestionStage) => {
    suggestionStatusRef.current = next;
    setSuggestionStatus(next);
  }, []);

  const invalidateSuggestionRun = useCallback(() => {
    runGenerationRef.current += 1;
    if (pollTimerRef.current !== null) {
      clearTimeout(pollTimerRef.current);
      pollTimerRef.current = null;
    }
    activeTaskIdRef.current = null;
  }, []);

  useEffect(() => {
    let active = true;
    setDefaultScenario(null);
    setScenario("");
    if (!userId) return;
    void (async () => {
      try {
        const profile = await apiClient.getProfile(userId);
        if (active && profile.default_scenario) {
          setDefaultScenario(profile.default_scenario);
          setScenario(profile.default_scenario);
        }
      } catch {
        // 档案 404 或无默认值时保持未选，由用户在界面显式选择
      }
    })();
    return () => {
      active = false;
    };
  }, [userId]);

  useEffect(() => {
    return () => {
      invalidateSuggestionRun();
      extractGenerationRef.current += 1;
      activeSuggestionTextRef.current = null;
      setSuggestionStage("idle");
      setSuggestionError(null);
      setSuggestionStartedAt(null);
    };
  }, [userId, invalidateSuggestionRun, setSuggestionStage]);

  const uploadFile = useCallback(
    async (file: File) => {
      if (!userId) return;
      const problem = validateImportFile(file);
      if (problem) {
        setCommitFailed(false);
        setError(problem);
        return;
      }
      setCommitFailed(false);
      setError(null);
      setMessage(null);
      try {
        const result = await apiClient.extractImportFile(userId, file);
        setText(result.text);
        setFilename(result.filename);
        setTitle(defaultTitleFromFilename(result.filename));
      } catch (err) {
        setError(errorMessage(err));
      }
    },
    [userId]
  );

  const loadProfileBaseline = useCallback(
    async (candidates: ImportProfileCandidates, generation: number): Promise<boolean> => {
      if (!userId) return false;
      try {
        const current = await apiClient.getProfile(userId);
        if (generation !== extractGenerationRef.current) return false;
        setProfileSelection(buildProfileSelection(candidates, current));
        setProfileBaselineFailed(false);
        setProfileApplyError(null);
        return true;
      } catch {
        if (generation !== extractGenerationRef.current) return false;
        // 基线拉取失败时不得用空档案推断「用户未填」：全部默认不勾并提示重试
        setProfileSelection(buildProfileSelection(candidates, null));
        setProfileBaselineFailed(true);
        setProfileApplyError("读取当前档案失败，请重试加载档案后再勾选");
        return false;
      }
    },
    [userId]
  );

  const retryLoadProfileBaseline = useCallback(async () => {
    const candidates = extraction?.profile_candidates;
    if (!userId || !candidates) return;
    setProfileApplyError(null);
    await loadProfileBaseline(candidates, extractGenerationRef.current);
  }, [userId, extraction, loadProfileBaseline]);

  const startSuggestionTask = useCallback(
    async (sourceText: string) => {
      if (!userId) return;
      invalidateSuggestionRun();
      const generation = runGenerationRef.current;
      setSuggestionStage("pending");
      setSuggestionError(null);
      setSuggestionStartedAt(Date.now());

      let created: ImportSuggestionTaskCreated;
      try {
        created = await apiClient.createImportSuggestionTask(userId, { text: sourceText });
      } catch (err) {
        if (generation !== runGenerationRef.current) return;
        setSuggestionStage("failed");
        setSuggestionError(suggestionTaskErrorMessage(err));
        return;
      }
      if (generation !== runGenerationRef.current) return;

      const taskId = created.task_id;
      activeTaskIdRef.current = taskId;

      const poll = async (): Promise<void> => {
        if (generation !== runGenerationRef.current || activeTaskIdRef.current !== taskId) {
          return;
        }
        let result: ImportSuggestionTask;
        try {
          result = await apiClient.getImportSuggestionTask(userId, taskId);
        } catch (err) {
          if (generation !== runGenerationRef.current || activeTaskIdRef.current !== taskId) {
            return;
          }
          pollTimerRef.current = null;
          setSuggestionStage("failed");
          setSuggestionError(suggestionTaskErrorMessage(err));
          return;
        }
        if (generation !== runGenerationRef.current || activeTaskIdRef.current !== taskId) {
          return;
        }
        if (result.status === "pending" || result.status === "running") {
          setSuggestionStage(result.status);
          pollTimerRef.current = setTimeout(() => {
            void poll();
          }, SUGGESTION_POLL_INTERVAL_MS);
          return;
        }
        pollTimerRef.current = null;
        if (result.status === "succeeded") {
          const updates = result.suggested_updates ?? [];
          setSuggestionStage("succeeded");
          setSuggestionError(null);
          setUpdateConfirms({});
          setExtraction((prev) => (prev ? { ...prev, suggested_updates: updates } : prev));
          notifyCreditsChanged();
          return;
        }
        setSuggestionStage("failed");
        setSuggestionError(fixedLlmReasonMessage(result.reason));
        notifyCreditsChanged();
      };

      void poll();
    },
    [userId, invalidateSuggestionRun, setSuggestionStage]
  );

  const runExtract = useCallback(
    async (sourceText: string) => {
      if (!userId) return;
      invalidateSuggestionRun();
      extractGenerationRef.current += 1;
      const baselineGeneration = extractGenerationRef.current;
      const generation = runGenerationRef.current;
      activeSuggestionTextRef.current = null;
      setExtracting(true);
      setAiError(null);
      setExtraction(null);
      setProjectRows([]);
      setUpdateConfirms({});
      setCommitResult(null);
      setProfileSelection(null);
      setProfileBaselineFailed(false);
      setProfileApplyError(null);
      setProfileApplyMessage(null);
      setSuggestionStage("idle");
      setSuggestionError(null);
      setSuggestionStartedAt(null);
      try {
        const result = await apiClient.extractImportExperience(userId, { text: sourceText });
        if (generation !== runGenerationRef.current) return;
        setExtraction(result);
        setProjectRows(decisionFromExtraction(result));
        activeSuggestionTextRef.current = sourceText;
        setExtracting(false);
        void startSuggestionTask(sourceText);
        if (result.profile_candidates) {
          await loadProfileBaseline(result.profile_candidates, baselineGeneration);
        }
      } catch (err) {
        if (generation !== runGenerationRef.current) return;
        setAiError(aiErrorMessage(err));
        setExtracting(false);
      }
    },
    [userId, loadProfileBaseline, invalidateSuggestionRun, startSuggestionTask, setSuggestionStage]
  );

  const retrySuggestions = useCallback(() => {
    const sourceText = activeSuggestionTextRef.current;
    if (!sourceText) return;
    void startSuggestionTask(sourceText);
  }, [startSuggestionTask]);

  const validateBeforeSave = useCallback((): string | null => {
    if (!text.trim()) return "请填写或上传简历原文";
    if (text.length > IMPORT_SOURCE_MAX_CHARS) return `简历原文不能超过 ${IMPORT_SOURCE_MAX_CHARS} 字`;
    if (title.trim().length > IMPORT_TITLE_MAX_CHARS) return `标题不能超过 ${IMPORT_TITLE_MAX_CHARS} 字`;
    if (!scenario) return "请选择简历场景";
    return null;
  }, [text, title, scenario]);

  const saveSource = useCallback(async () => {
    if (!userId || saving) return;
    const problem = validateBeforeSave();
    if (problem) {
      setCommitFailed(false);
      setError(problem);
      return;
    }
    setSaving(true);
    setCommitFailed(false);
    setError(null);
    setAiError(null);
    setMessage(null);
    try {
      const snapshot = await apiClient.saveImportSource(userId, {
        text,
        title: title.trim() || undefined,
        scenario: scenario as ScenarioKey,
      });
      setSavedSnapshot(snapshot);
      await onSnapshotCreated?.(snapshot);
      if (aiAvailable) {
        await runExtract(text);
      } else {
        setText("");
        setTitle("");
      }
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }, [userId, saving, validateBeforeSave, text, title, scenario, onSnapshotCreated, aiAvailable, runExtract]);

  const buildCommitRequest = useCallback(
    (resumeId: string, pendingOnly: boolean): ImportCommitRequest => {
      const failedProjectKeys = new Set<string>();
      const failedPointKeys = new Set<string>();
      const failedPointIds = new Set<string>();
      if (pendingOnly && commitResult) {
        // 后端点级失败只带 client_key（如 "p0-pt2"）；项目级失败的 client_key 是
        // 项目行的 client_key。用「是否命中某行的点」区分，避免误归为项目失败。
        const pointClientKeys = new Set(
          projectRows.flatMap((row) => row.points.map((p) => p.client_key))
        );
        for (const item of commitResult.failed_items) {
          if (item.client_key) {
            if (item.point_id || pointClientKeys.has(item.client_key)) {
              failedPointKeys.add(item.client_key);
            } else {
              failedProjectKeys.add(item.client_key);
            }
          }
          if (item.point_id) failedPointIds.add(item.point_id);
        }
      }
      const projects: ImportProjectDecision[] = [];
      for (const row of projectRows) {
        const resolvedId = clientKeyToProjectId[row.client_key];
        if (pendingOnly) {
          const projectFailed = failedProjectKeys.has(row.client_key);
          const pendingPoints = row.points.filter((p) => failedPointKeys.has(p.client_key));
          if (!projectFailed && pendingPoints.length === 0) continue;
          const existingId = resolvedId || row.existingProjectId;
          const action: ImportProjectDecision["action"] = existingId ? "merge" : "new";
          projects.push({
            client_key: row.client_key,
            action,
            existing_project_id: action === "merge" ? existingId : undefined,
            project:
              action === "new"
                ? {
                    name: row.name,
                    organization: row.organization,
                    role: row.role,
                    time: row.time,
                    type: row.type,
                  }
                : undefined,
            points: row.points
              .filter((p) => projectFailed ? p.decision === "import" : failedPointKeys.has(p.client_key))
              .map((p) => ({
                client_key: p.client_key,
                action: "import" as const,
                line: p.line,
                tags: parseTags(p.tags),
                metric: p.metric.trim() || null,
              })),
          });
          continue;
        }
        if (row.decision === "skip") continue;
        projects.push({
          client_key: row.client_key,
          action: row.decision,
          existing_project_id: row.decision === "merge" ? row.existingProjectId : undefined,
          project:
            row.decision === "new"
              ? {
                  name: row.name,
                  organization: row.organization,
                  role: row.role,
                  time: row.time,
                  type: row.type,
                }
              : undefined,
          points: row.points
            .filter((p) => p.decision === "import")
            .map((p) => ({
              client_key: p.client_key,
              action: "import" as const,
              line: p.line,
              tags: parseTags(p.tags),
              metric: p.metric.trim() || null,
            })),
        });
      }
      const updates: ImportUpdateDecision[] = [];
      if (extraction) {
        for (const upd of extraction.suggested_updates) {
          if (!updateConfirms[upd.point_id]) continue;
          if (pendingOnly && !failedPointIds.has(upd.point_id)) continue;
          updates.push({
            point_id: upd.point_id,
            expected_version: upd.expected_version,
            confirm: true,
            line: upd.new.line ?? null,
            tags: upd.new.tags ?? null,
            metric: upd.new.metric ?? null,
            direction: upd.new.direction ?? null,
          });
        }
      }
      return { resume_id: resumeId, projects, updates };
    },
    [projectRows, clientKeyToProjectId, extraction, updateConfirms, commitResult]
  );

  const doCommit = useCallback(
    async (pendingOnly: boolean) => {
      if (!userId || !savedSnapshot || committing) return;
      setCommitting(true);
      setCommitFailed(false);
      setError(null);
      setMessage(null);
      try {
        const payload = buildCommitRequest(savedSnapshot.id, pendingOnly);
        const result = await apiClient.commitImport(userId, payload);
        invalidateSuggestionRun();
        const wasAnalyzing =
          suggestionStatusRef.current === "pending" || suggestionStatusRef.current === "running";
        if (wasAnalyzing) {
          setSuggestionStage("failed");
          setSuggestionError(SUGGESTION_INTERRUPTED_MESSAGE);
        }
        setCommitResult(result);
        const nextMap = { ...clientKeyToProjectId };
        for (const cp of result.created_projects) {
          if (cp.reused_existing || nextMap[cp.client_key] === undefined) {
            nextMap[cp.client_key] = cp.project_id;
          }
        }
        setClientKeyToProjectId(nextMap);
        await onRefreshLibrary?.();
        const createdCount = result.created_points.length + result.updated_points.length;
        if (result.failed_items.length === 0) {
          setExtraction(null);
          setProjectRows([]);
          setUpdateConfirms({});
          setCommitResult(null);
          setClientKeyToProjectId({});
          setText("");
          setTitle("");
          setSuggestionStage("idle");
          setSuggestionError(null);
          setSuggestionStartedAt(null);
          activeSuggestionTextRef.current = null;
          setMessage(`已保存 ${createdCount} 条草稿点，可在点库或 AI 草稿审阅中确认`);
        } else {
          setCommitFailed(false);
          setMessage(`部分保存完成，${result.failed_items.length} 项失败，可重试保存剩余项`);
        }
      } catch (err) {
        setCommitResult(null);
        setCommitFailed(true);
        setError(errorMessage(err));
      } finally {
        setCommitting(false);
      }
    },
    [userId, savedSnapshot, committing, buildCommitRequest, clientKeyToProjectId, onRefreshLibrary, invalidateSuggestionRun, setSuggestionStage]
  );

  const applyProfile = useCallback(async () => {
    if (!userId || !profileSelection || profileApplying) return;
    const effective = countEffectiveItems(profileSelection);
    if (effective === 0) return;
    setProfileApplying(true);
    setProfileApplyError(null);
    setProfileApplyMessage(null);
    try {
      // 应用前重读当前档案作为合并基线，避免别的标签页已改过档案
      const current = await apiClient.getProfile(userId);
      const patch = mergeProfileSelection(profileSelection, current);
      const actual = countPatchItems(patch, current);
      if (actual === 0) {
        setProfileApplyMessage("没有可应用的档案改动");
        setProfileSelection(null);
        return;
      }
      await apiClient.updateProfile(userId, patch);
      await onProfileApplied?.();
      setProfileApplyMessage(`已应用 ${actual} 项到档案`);
      setProfileSelection(null);
      setProfileBaselineFailed(false);
    } catch (err) {
      setProfileApplyError(profileApplyErrorMessage(err));
    } finally {
      setProfileApplying(false);
    }
  }, [userId, profileSelection, profileApplying, onProfileApplied]);

  return {
    text,
    setText,
    title,
    setTitle,
    filename,
    setFilename,
    scenario,
    setScenario,
    defaultScenario,
    saving,
    extracting,
    committing,
    commitFailed,
    savedSnapshot,
    extraction,
    projectRows,
    setProjectRows,
    updateConfirms,
    setUpdateConfirms,
    commitResult,
    clientKeyToProjectId,
    error,
    aiError,
    message,
    setError,
    setAiError,
    setMessage,
    profileSelection,
    setProfileSelection,
    profileBaselineFailed,
    profileApplying,
    profileApplyError,
    profileApplyMessage,
    suggestionStatus,
    suggestionError,
    suggestionStartedAt,
    applyProfile,
    retryLoadProfileBaseline,
    retrySuggestions,
    uploadFile,
    saveSource,
    retryExtract: () => runExtract(text),
    commit: () => doCommit(false),
    retryCommit: () => doCommit(true),
  };
}

export type ResumeImportState = ReturnType<typeof useResumeImport>;
export type { ExperiencePoint };
