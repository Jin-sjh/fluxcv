"use client";

import {
  Suspense,
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type UIEvent,
} from "react";
import { useSearchParams } from "next/navigation";
import * as DialogPrimitive from "@radix-ui/react-dialog";
import {
  Download,
  FileText,
  LayoutDashboard,
  PanelRight,
  Sparkles,
  X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogClose, DialogPortal, DialogTitle } from "@/components/ui/dialog";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { apiClient } from "@/lib/api-client";
import { SESSION_EXPIRED_EVENT, getSession, getUser } from "@/lib/session";
import { defaultScenario, defaultSnapshotTitle } from "@/lib/resume-meta";
import { DEFAULT_RESUME_STYLE, ResumePreview } from "@/components/resume-preview";
import type { ResumeDocument } from "@/lib/resume-source";
import { LogoutButton, SessionGate } from "@/components/session-gate";
import { ChangePasswordButton } from "@/components/change-password";
import type {
  ExperiencePoint,
  Project,
  ResumeSummary,
  SelectionItem,
  UserProfile,
  UserProfileUpdate,
} from "@/types";
import { AiPanel, type AiSection } from "./ai-panel";
import { errorMessage } from "./errors";
import { ExportPanel } from "./export-panel";
import { LibraryPanel, type LibraryAnchor } from "./library-panel";
import { isSelectablePoint } from "./library-shared";
import { ResumeEditor } from "./resume-editor";
import { SnapshotPanel } from "./snapshot-panel";
import { useResumeImport } from "./use-resume-import";
import type { BringInResult } from "./jd-match-panel";

type TabKey = "overview" | "profile" | "entry" | "ai" | "select" | "snapshot" | "export";
type LegacyTabKey = "snapshot" | "export";

const LEGACY_TABS: ReadonlyArray<{ value: LegacyTabKey; label: string; icon: typeof FileText }> = [
  { value: "snapshot", label: "快照", icon: FileText },
  { value: "export", label: "导出", icon: Download },
];

const TAB_KEYS: ReadonlyArray<TabKey> = [
  "overview",
  "profile",
  "entry",
  "ai",
  "select",
  "snapshot",
  "export",
];

function isTabKey(value: string | null): value is TabKey {
  return value !== null && (TAB_KEYS as ReadonlyArray<string>).includes(value);
}

function isLibraryTab(value: TabKey): boolean {
  return value === "overview" || value === "profile" || value === "entry" || value === "select";
}

function anchorFor(value: TabKey): LibraryAnchor {
  if (value === "profile") return "profile";
  if (value === "entry" || value === "select") return "points";
  if (value === "overview") return "overview";
  return null;
}

function buildSelection(points: ExperiencePoint[]): SelectionItem[] {
  const grouped = new Map<string, string[]>();
  for (const point of points) {
    const existing = grouped.get(point.project_id);
    if (existing) {
      existing.push(point.id);
    } else {
      grouped.set(point.project_id, [point.id]);
    }
  }
  return Array.from(grouped, ([project_id, point_ids]) => ({ project_id, point_ids }));
}

// 同一个用户同时只允许一个「打开或创建草稿」的解析，避免 StrictMode 双挂载或连点重试时建出两份空白草稿。
const resolveInFlight = new Map<string, Promise<string>>();

function resolveResumeId(userId: string): Promise<string> {
  const existing = resolveInFlight.get(userId);
  if (existing) return existing;
  const pending = (async () => {
    const list = await apiClient.listResumeSnapshots(userId);
    const latestDraft = list.find((item) => item.status === "draft");
    if (latestDraft) return latestDraft.id;
    const created = await apiClient.createResumeSnapshot(userId, {
      title: defaultSnapshotTitle(list),
      scenario: await defaultScenario(userId),
      selection: [],
    });
    return created.id;
  })().finally(() => resolveInFlight.delete(userId));
  resolveInFlight.set(userId, pending);
  return pending;
}

function WorkspaceContent() {
  const searchParams = useSearchParams();
  const resumeIdParam = searchParams.get("resume_id")?.trim() ?? "";
  const tabParam = searchParams.get("tab");

  const [userId, setUserId] = useState<string | null>(null);
  const [resumeId, setResumeId] = useState<string | null>(null);
  const [resolveError, setResolveError] = useState<string | null>(null);
  const [resolveToken, setResolveToken] = useState(0);
  const [editorDirty, setEditorDirty] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [modalMounted, setModalMounted] = useState(false);
  const functionButtonRef = useRef<HTMLButtonElement>(null);
  const overlayPointerStart = useRef<{ x: number; y: number } | null>(null);
  const modalContentRef = useRef<HTMLDivElement | null>(null);
  /** 每个一级入口各自的滚动位置，切换入口或收起再展开时恢复（状态冻结保留）。 */
  const tabScrollRef = useRef<Partial<Record<TabKey, number>>>({});
  const [activeTab, setActiveTab] = useState<TabKey>("overview");
  const activeTabRef = useRef(activeTab);
  activeTabRef.current = activeTab;
  const modalOpenRef = useRef(modalOpen);
  modalOpenRef.current = modalOpen;
  const [anchorNonce, setAnchorNonce] = useState(0);
  const [aiSection, setAiSection] = useState<AiSection | null>(null);
  const [printDoc, setPrintDoc] = useState<ResumeDocument | null>(null);
  const [printTitle, setPrintTitle] = useState("");
  const [projects, setProjects] = useState<Project[]>([]);
  const [points, setPoints] = useState<ExperiencePoint[]>([]);
  const [archivedPoints, setArchivedPoints] = useState<ExperiencePoint[]>([]);
  const [libraryLoading, setLibraryLoading] = useState(true);
  const [libraryError, setLibraryError] = useState<string | null>(null);
  const [selectedPointIds, setSelectedPointIds] = useState<string[]>([]);
  const [snapshots, setSnapshots] = useState<ResumeSummary[]>([]);
  const [snapshotsLoading, setSnapshotsLoading] = useState(true);
  const [snapshotsError, setSnapshotsError] = useState<string | null>(null);
  const [aiAvailable, setAiAvailable] = useState(false);
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [profileLoading, setProfileLoading] = useState(true);
  const [profileError, setProfileError] = useState<string | null>(null);
  const [profileRevision, setProfileRevision] = useState(0);
  const [profileSaving, setProfileSaving] = useState(false);
  const [profileSaveError, setProfileSaveError] = useState<string | null>(null);
  const [profileSaveMessage, setProfileSaveMessage] = useState<string | null>(null);

  const snapshotsSeq = useRef(0);
  const profileSeq = useRef(0);
  const librarySeq = useRef(0);

  const refreshLibrary = useCallback(async (uid: string) => {
    const seq = ++librarySeq.current;
    setLibraryLoading(true);
    setLibraryError(null);
    try {
      const [nextProjects, nextPoints, nextArchivedPoints] = await Promise.all([
        apiClient.listProjects(uid),
        apiClient.listPoints(uid),
        apiClient.listPoints(uid, "archived"),
      ]);
      if (seq === librarySeq.current) {
        setProjects(nextProjects);
        setPoints(nextPoints);
        setArchivedPoints(nextArchivedPoints);
      }
    } catch (error) {
      if (seq === librarySeq.current) setLibraryError(errorMessage(error));
    } finally {
      if (seq === librarySeq.current) setLibraryLoading(false);
    }
  }, []);

  const refreshSnapshots = useCallback(async (uid: string) => {
    const seq = ++snapshotsSeq.current;
    setSnapshotsLoading(true);
    setSnapshotsError(null);
    try {
      const nextSnapshots = await apiClient.listResumeSnapshots(uid);
      if (seq === snapshotsSeq.current) setSnapshots(nextSnapshots);
    } catch (error) {
      if (seq === snapshotsSeq.current) setSnapshotsError(errorMessage(error));
    } finally {
      if (seq === snapshotsSeq.current) setSnapshotsLoading(false);
    }
  }, []);

  const refreshProfile = useCallback(async (uid: string) => {
    const seq = ++profileSeq.current;
    setProfileLoading(true);
    setProfileError(null);
    try {
      const nextProfile = await apiClient.getProfile(uid);
      if (seq === profileSeq.current) {
        setProfile(nextProfile);
        setProfileRevision((value) => value + 1);
      }
    } catch (error) {
      if (seq === profileSeq.current) setProfileError(errorMessage(error));
    } finally {
      if (seq === profileSeq.current) setProfileLoading(false);
    }
  }, []);

  useEffect(() => {
    const uid = getUser()?.userId ?? null;
    setUserId(uid);
    if (!uid) return; // SessionGate 会在无会话时跳登录，这里不发起请求
    void refreshLibrary(uid);
    void refreshSnapshots(uid);
    void refreshProfile(uid);
  }, [refreshLibrary, refreshSnapshots, refreshProfile]);

  useEffect(() => {
    let active = true;
    let probeSeq = 0;

    // AI 入口只取决于登录会话与服务端 LLM 可用性（业务面 GET /api/ai/status）：
    // 未登录不发起探测；探测失败静默为不可用，不显示 AI 报错。
    const probeAiAvailability = async () => {
      const seq = ++probeSeq;
      if (getSession() === null) {
        setAiAvailable(false);
        return;
      }
      try {
        const status = await apiClient.getAiStatus();
        if (active && seq === probeSeq) {
          setAiAvailable(status.llm_available === true);
        }
      } catch {
        if (active && seq === probeSeq) setAiAvailable(false);
      }
    };

    void probeAiAvailability();
    // 会话过期时收起 AI 入口（SessionGate 同时跳登录页）。
    const onSessionExpired = () => setAiAvailable(false);
    window.addEventListener(SESSION_EXPIRED_EVENT, onSessionExpired);
    return () => {
      active = false;
      window.removeEventListener(SESSION_EXPIRED_EVENT, onSessionExpired);
    };
  }, []);

  // 带 resume_id 就打开它；不带时打开最近一份草稿，一份草稿都没有才创建空白草稿。
  useEffect(() => {
    if (!userId) return;
    if (resumeIdParam) {
      setResumeId(resumeIdParam);
      setResolveError(null);
      return;
    }
    let active = true;
    const resolve = async () => {
      setResolveError(null);
      try {
        const id = await resolveResumeId(userId);
        if (!active) return;
        setResumeId(id);
        const url = new URL(window.location.href);
        url.searchParams.set("resume_id", id);
        window.history.replaceState(null, "", url.toString());
        void refreshSnapshots(userId);
      } catch (error) {
        if (active) setResolveError(errorMessage(error));
      }
    };
    void resolve();
    return () => {
      active = false;
    };
  }, [userId, resumeIdParam, resolveToken, refreshSnapshots]);

  useEffect(() => {
    if (isTabKey(tabParam)) {
      // selectTab 自身写回 URL 后 useSearchParams 可能同步更新 tabParam；
      // 此时入口已经显示，只有真正的深链打开/切换才递增 anchorNonce 做区段定位。
      const alreadyShowing = modalOpenRef.current && activeTabRef.current === tabParam;
      setActiveTab(tabParam);
      setModalMounted(true);
      setModalOpen(true);
      if (isLibraryTab(tabParam) && !alreadyShowing) {
        setAnchorNonce((nonce) => nonce + 1);
      }
    } else {
      setModalOpen(false);
    }
  }, [tabParam]);

  const writeUrl = useCallback((mutate: (params: URLSearchParams) => void) => {
    // tabParam 的 effect 会随 URL 中的 tab 变化重跑并重新打开「工作区功能」弹窗；
    // 「带入选点」等主动调 selectTab 后的行为由 QA 验证（弹窗保持打开且切到信息库）。
    const url = new URL(window.location.href);
    mutate(url.searchParams);
    window.history.replaceState(null, "", url.toString());
  }, []);

  const selectTab = useCallback(
    (value: string, options?: { jump?: boolean }) => {
      if (!isTabKey(value)) return;
      if (value === "profile") {
        setProfileSaveError(null);
        setProfileSaveMessage(null);
      }
      setActiveTab(value);
      setModalMounted(true);
      setModalOpen(true);
      // 普通点击一级入口只恢复该入口上次滚动位置，不强制锚点定位；显式跳转（深链/去选择/带入选点）才定位。
      if (isLibraryTab(value) && options?.jump !== false) {
        setAnchorNonce((nonce) => nonce + 1);
      }
      writeUrl((params) => params.set("tab", value));
    },
    [writeUrl]
  );

  const handleCheckedChange = useCallback((pointId: string, checked: boolean) => {
    setSelectedPointIds((prev) => {
      if (checked) return prev.includes(pointId) ? prev : [...prev, pointId];
      return prev.filter((id) => id !== pointId);
    });
  }, []);

  const pruneSelected = useCallback((existingIds: Set<string>) => {
    setSelectedPointIds((prev) =>
      prev.every((id) => existingIds.has(id)) ? prev : prev.filter((id) => existingIds.has(id))
    );
  }, []);

  const handleSaveProfile = useCallback(
    async (data: UserProfileUpdate) => {
      if (!userId) return;
      setProfileSaving(true);
      setProfileSaveError(null);
      setProfileSaveMessage(null);
      try {
        await apiClient.updateProfile(userId, data);
        const nextProfile = await apiClient.getProfile(userId);
        setProfile(nextProfile);
        setProfileRevision((value) => value + 1);
        setProfileSaveMessage("档案已保存");
      } catch (error) {
        setProfileSaveError(errorMessage(error));
      } finally {
        setProfileSaving(false);
      }
    },
    [userId]
  );

  const closeModal = useCallback(() => {
    setModalOpen((open) => {
      if (open) writeUrl((params) => params.delete("tab"));
      return false;
    });
  }, [writeUrl]);

  const handleDirtyChange = useCallback((dirty: boolean) => {
    setEditorDirty(dirty);
  }, []);

  const selectedPoints = points.filter(
    (point) => selectedPointIds.includes(point.id) && isSelectablePoint(point)
  );
  const selection = buildSelection(selectedPoints);

  const importState = useResumeImport(userId, {
    aiAvailable,
    onSnapshotCreated: () => {
      if (userId) void refreshSnapshots(userId);
    },
    onRefreshLibrary: () => {
      if (userId) return refreshLibrary(userId);
    },
    onProfileApplied: () => {
      if (!userId) return;
      return apiClient.getProfile(userId).then((next) => {
        setProfile(next);
        setProfileRevision((value) => value + 1);
      });
    },
  });

  const bringInRecommendedPoints = async (pointIds: string[]): Promise<BringInResult> => {
    if (!userId) return { availableCount: 0, excludedCount: pointIds.length };
    const uniqueIds = Array.from(new Set(pointIds));
    const latestPoints = await apiClient.listPoints(userId);
    setPoints(latestPoints);
    const availableIds = uniqueIds.filter((id) => {
      const point = latestPoints.find((item) => item.id === id);
      return point !== undefined && isSelectablePoint(point);
    });
    const excludedCount = uniqueIds.length - availableIds.length;
    if (availableIds.length === 0) {
      return { availableCount: 0, excludedCount };
    }
    setSelectedPointIds((prev) => {
      const merged = [...prev];
      for (const id of availableIds) {
        if (!merged.includes(id)) merged.push(id);
      }
      return merged;
    });
    selectTab("select");
    return { availableCount: availableIds.length, excludedCount };
  };

  const effectiveTab: TabKey = activeTab === "ai" && !aiAvailable ? "overview" : activeTab;
  const navTab: "overview" | "ai" | "snapshot" | "export" =
    effectiveTab === "profile" ||
    effectiveTab === "entry" ||
    effectiveTab === "select" ||
    effectiveTab === "overview"
      ? "overview"
      : effectiveTab === "ai"
        ? "ai"
        : effectiveTab;

  const handleModalScroll = useCallback(
    (event: UIEvent<HTMLDivElement>) => {
      if (event.target !== event.currentTarget) return;
      tabScrollRef.current[navTab] = event.currentTarget.scrollTop;
    },
    [navTab]
  );

  // 切换一级入口或重新展开模态框后，恢复该入口上次的滚动位置。
  useLayoutEffect(() => {
    if (!modalOpen) return;
    const el = modalContentRef.current;
    if (!el) return;
    el.scrollTop = tabScrollRef.current[navTab] ?? 0;
  }, [navTab, modalOpen]);

  return (
    <>
      {resolveError ? (
        <main className="min-h-screen bg-[#f3f5f9]">
          <div className="mx-auto max-w-5xl space-y-4 px-4 py-8">
            <div
              role="alert"
              className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
            >
              {resolveError}
            </div>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => setResolveToken((value) => value + 1)}
            >
              重试
            </Button>
          </div>
        </main>
      ) : (
        <ResumeEditor
          key={resumeId ?? "resolving"}
          resumeId={resumeId}
          onDirtyChange={handleDirtyChange}
          onSnapshotChanged={() => {
            if (userId) void refreshSnapshots(userId);
          }}
          headerActions={
            <>
              <LogoutButton />
              <ChangePasswordButton />
              <Button
                ref={functionButtonRef}
                type="button"
                variant="outline"
                size="sm"
                onClick={() => {
                  if (modalOpen) {
                    closeModal();
                  } else if (isTabKey(tabParam)) {
                    selectTab(tabParam);
                  } else {
                    selectTab(activeTab, { jump: false });
                  }
                }}
                aria-expanded={modalOpen}
                className="h-8 gap-1.5"
              >
                <PanelRight className="h-4 w-4" aria-hidden />
                功能
              </Button>
            </>
          }
        />
      )}

      {modalMounted && (
        <Dialog
          modal={false}
          open={modalOpen}
          onOpenChange={(open) => {
            if (!open) closeModal();
          }}
        >
          <DialogPortal forceMount>
            <div className={modalOpen ? "fixed inset-0 z-40" : "hidden"}>
              <div
                className="fixed inset-0 bg-slate-900/30"
                onClick={(event) => {
                  const start = overlayPointerStart.current;
                  if (start && Math.hypot(event.clientX - start.x, event.clientY - start.y) <= 5) {
                    closeModal();
                  }
                  overlayPointerStart.current = null;
                }}
                onPointerDown={(event) => {
                  overlayPointerStart.current = { x: event.clientX, y: event.clientY };
                  event.stopPropagation();
                }}
                aria-hidden
              />
              <DialogPrimitive.Content
                ref={modalContentRef}
                onScroll={handleModalScroll}
                onOpenAutoFocus={(event) => {
                  // 打开时把焦点放到弹窗容器本身且不滚动，避免浏览器把内容滚回顶部而破坏恢复的滚动位置。
                  event.preventDefault();
                  modalContentRef.current?.focus({ preventScroll: true });
                }}
                tabIndex={-1}
                forceMount
                aria-label="工作区功能"
                aria-describedby={undefined}
                onPointerDownOutside={(event) => {
                  if (functionButtonRef.current?.contains(event.target as Node)) {
                    event.preventDefault();
                  }
                }}
                onInteractOutside={(event) => {
                  if (functionButtonRef.current?.contains(event.target as Node)) {
                    event.preventDefault();
                  }
                }}
                className="fixed left-1/2 top-1/2 z-50 flex w-[calc(100%-2rem)] max-w-[1280px] max-h-[94vh] -translate-x-1/2 -translate-y-1/2 flex-col overflow-y-auto rounded-lg border border-slate-200 bg-slate-50 p-4 shadow-xl focus:outline-none"
              >
                <div className="mb-3 flex items-center justify-between">
                  <DialogTitle className="text-base font-semibold text-slate-900">
                    工作区功能
                  </DialogTitle>
                  <div className="flex items-center gap-1">
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={closeModal}
                      className="gap-1"
                    >
                      <X className="h-4 w-4" aria-hidden />
                      收起
                    </Button>
                    <DialogClose asChild>
                      <Button type="button" variant="ghost" size="sm" className="h-8 w-8 p-0" aria-label="关闭">
                        <X className="h-4 w-4" aria-hidden />
                      </Button>
                    </DialogClose>
                  </div>
                </div>

                  <Tabs
                    value={navTab}
                    onValueChange={(value) => selectTab(value, { jump: false })}
                    activationMode="manual"
                    className="space-y-4"
                  >
                    <TabsList className="grid grid-cols-2 sm:inline-flex h-auto sm:h-10 w-full sm:w-auto">
                      <TabsTrigger value="overview" className="gap-2">
                        <LayoutDashboard className="h-4 w-4" aria-hidden />
                        简历信息库
                      </TabsTrigger>
                      {aiAvailable && (
                        <TabsTrigger value="ai" className="gap-2">
                          <Sparkles className="h-4 w-4" aria-hidden />
                          AI 增强
                        </TabsTrigger>
                      )}
                      {LEGACY_TABS.map((tab) => {
                        const Icon = tab.icon;
                        return (
                          <TabsTrigger key={tab.value} value={tab.value} className="gap-2">
                            <Icon className="h-4 w-4" aria-hidden />
                            {tab.label}
                          </TabsTrigger>
                        );
                      })}
                    </TabsList>

                    <TabsContent value="overview" forceMount hidden={navTab !== "overview"}>
                      {userId ? (
                        <LibraryPanel
                          userId={userId}
                          profile={profile}
                          profileLoading={profileLoading}
                          profileError={profileError}
                          profileRevision={profileRevision}
                          profileSaving={profileSaving}
                          profileSaveError={profileSaveError}
                          profileSaveMessage={profileSaveMessage}
                          onRetryProfile={() => {
                            if (userId) void refreshProfile(userId);
                          }}
                          onSaveProfile={handleSaveProfile}
                          projects={projects}
                          points={points}
                          archivedPoints={archivedPoints}
                          libraryLoading={libraryLoading}
                          libraryError={libraryError}
                          onRetryLibrary={() => {
                            if (userId) void refreshLibrary(userId);
                          }}
                          onLibraryChange={() => refreshLibrary(userId)}
                          aiAvailable={aiAvailable}
                          onGoDraftReview={() => {
                            setAiSection("draft");
                            selectTab("ai");
                          }}
                          selectedPointIds={selectedPointIds}
                          onCheckedChange={handleCheckedChange}
                          onPruneSelected={pruneSelected}
                          onGoSnapshot={() => selectTab("snapshot")}
                          anchor={anchorFor(effectiveTab)}
                          anchorNonce={anchorNonce}
                          importState={importState}
                        />
                      ) : (
                        <Card>
                          <CardHeader>
                            <CardTitle>简历信息库</CardTitle>
                            <CardDescription>
                              档案与项目点库在同一面板折叠管理，勾选经历点后即可创建快照。
                            </CardDescription>
                          </CardHeader>
                          <CardContent>
                            <p className="text-sm text-slate-600">正在准备工作区…</p>
                          </CardContent>
                        </Card>
                      )}
                    </TabsContent>

                    <TabsContent value="ai" forceMount hidden={navTab !== "ai"}>
                      {userId ? (
                        <AiPanel
                          userId={userId}
                          projects={projects}
                          points={points}
                          libraryLoading={libraryLoading}
                          libraryError={libraryError}
                          onRefreshLibrary={() => refreshLibrary(userId)}
                          onSelectTab={selectTab}
                          onBringInRecommendedPoints={bringInRecommendedPoints}
                          section={aiSection}
                          onSectionChange={setAiSection}
                          importState={importState}
                          onGoSnapshot={() => selectTab("snapshot")}
                        />
                      ) : (
                        <Card>
                          <CardHeader>
                            <CardTitle>AI 增强</CardTitle>
                            <CardDescription>
                              JD 匹配选点、缺口追问补点、完整简历导入与 AI 草稿审阅。
                            </CardDescription>
                          </CardHeader>
                          <CardContent>
                            <p className="text-sm text-slate-600">正在准备工作区…</p>
                          </CardContent>
                        </Card>
                      )}
                    </TabsContent>

                    <TabsContent value="snapshot" forceMount hidden={navTab !== "snapshot"}>
                      {userId ? (
                        <SnapshotPanel
                          userId={userId}
                          selection={selection}
                          selectedPoints={selectedPoints}
                          snapshots={snapshots}
                          onRefreshSnapshots={() => refreshSnapshots(userId)}
                          onGoSelect={() => selectTab("select")}
                          onBeforeManage={() => {
                            if (
                              editorDirty &&
                              !window.confirm("当前简历有未保存的修改，离开后会丢失。确定前往简历管理吗？")
                            ) {
                              return false;
                            }
                            return true;
                          }}
                        />
                      ) : (
                        <Card>
                          <CardHeader>
                            <CardTitle>快照</CardTitle>
                            <CardDescription>用已选的点创建快照，在「我的简历」管理页查看和管理全部简历。</CardDescription>
                          </CardHeader>
                          <CardContent>
                            <p className="text-sm text-slate-600">正在准备工作区…</p>
                          </CardContent>
                        </Card>
                      )}
                    </TabsContent>

                    <TabsContent value="export" forceMount hidden={navTab !== "export"}>
                      {userId ? (
                        <ExportPanel
                          userId={userId}
                          snapshots={snapshots}
                          snapshotsLoading={snapshotsLoading}
                          snapshotsError={snapshotsError}
                          onRetrySnapshots={() => void refreshSnapshots(userId)}
                          onGoSnapshot={() => selectTab("snapshot")}
                          onPreparePrint={(doc, title) => {
                            setPrintDoc(doc);
                            setPrintTitle(title);
                          }}
                        />
                      ) : (
                        <Card>
                          <CardHeader>
                            <CardTitle>导出</CardTitle>
                            <CardDescription>把快照导出为 Markdown 或纯文本文件。</CardDescription>
                          </CardHeader>
                          <CardContent>
                            <p className="text-sm text-slate-600">正在准备工作区…</p>
                          </CardContent>
                        </Card>
                      )}
                    </TabsContent>
                  </Tabs>
              </DialogPrimitive.Content>
            </div>
            {printDoc && (
              <div className="fluxcv-print-root" aria-hidden={!printDoc}>
                <h1 className="fluxcv-print-title">{printTitle}</h1>
                <ResumePreview document={printDoc} styleSettings={DEFAULT_RESUME_STYLE} />
              </div>
            )}
          </DialogPortal>
        </Dialog>
      )}
    </>
  );
}

function WorkspaceLoading() {
  return (
    <main className="min-h-screen bg-[#f3f5f9]">
      <div className="mx-auto max-w-5xl px-4 py-8 text-sm text-slate-600">正在准备工作区…</div>
    </main>
  );
}

export default function WorkspacePage() {
  return (
    <SessionGate>
      <Suspense fallback={<WorkspaceLoading />}>
        <WorkspaceContent />
      </Suspense>
    </SessionGate>
  );
}
