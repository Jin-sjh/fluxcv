"use client";

import { Suspense, useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import {
  Download,
  FilePlus,
  FileText,
  LayoutDashboard,
  ListChecks,
  PanelRight,
  Sparkles,
  User,
  X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { apiClient } from "@/lib/api-client";
import { SESSION_EXPIRED_EVENT, getSession, getUser } from "@/lib/session";
import { defaultScenario, defaultSnapshotTitle } from "@/lib/resume-meta";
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
import { LibraryOverview } from "./library-overview";
import { PointEntry } from "./point-entry";
import { PointSelector, isSelectablePoint } from "./point-selector";
import { ProfilePanel } from "./profile-panel";
import { ResumeEditor } from "./resume-editor";
import { SnapshotPanel } from "./snapshot-panel";
import type { BringInResult } from "./jd-match-panel";

type TabKey = "overview" | "profile" | "entry" | "ai" | "select" | "snapshot" | "export";
type LibraryTabKey = "overview" | "profile" | "entry";
type LegacyTabKey = "select" | "snapshot" | "export";

const LIBRARY_TABS: ReadonlyArray<{ value: LibraryTabKey; label: string; icon: typeof FilePlus }> = [
  { value: "overview", label: "总览", icon: LayoutDashboard },
  { value: "profile", label: "档案", icon: User },
  { value: "entry", label: "录入", icon: FilePlus },
];

const LEGACY_TABS: ReadonlyArray<{ value: LegacyTabKey; label: string; icon: typeof FilePlus }> = [
  { value: "select", label: "手动选点", icon: ListChecks },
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

function isLibraryTab(value: TabKey): value is LibraryTabKey {
  return value === "overview" || value === "profile" || value === "entry";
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
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [drawerMounted, setDrawerMounted] = useState(false);
  const [activeTab, setActiveTab] = useState<TabKey>("overview");
  const [aiSection, setAiSection] = useState<AiSection>("jd");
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

  const refreshLibrary = useCallback(async (uid: string) => {
    setLibraryLoading(true);
    setLibraryError(null);
    try {
      const [nextProjects, nextPoints, nextArchivedPoints] = await Promise.all([
        apiClient.listProjects(uid),
        apiClient.listPoints(uid),
        apiClient.listPoints(uid, "archived"),
      ]);
      setProjects(nextProjects);
      setPoints(nextPoints);
      setArchivedPoints(nextArchivedPoints);
    } catch (error) {
      setLibraryError(errorMessage(error));
    } finally {
      setLibraryLoading(false);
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
      setActiveTab(tabParam);
      setDrawerMounted(true);
      setDrawerOpen(true);
    } else {
      setDrawerOpen(false);
    }
  }, [tabParam]);

  const writeUrl = useCallback((mutate: (params: URLSearchParams) => void) => {
    const url = new URL(window.location.href);
    mutate(url.searchParams);
    window.history.replaceState(null, "", url.toString());
  }, []);

  const selectTab = useCallback(
    (value: string) => {
      if (!isTabKey(value)) return;
      if (value === "profile") {
        setProfileSaveError(null);
        setProfileSaveMessage(null);
      }
      setActiveTab(value);
      setDrawerMounted(true);
      setDrawerOpen(true);
      writeUrl((params) => params.set("tab", value));
    },
    [writeUrl]
  );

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

  const closeDrawer = useCallback(() => {
    setDrawerOpen(false);
    writeUrl((params) => params.delete("tab"));
  }, [writeUrl]);

  const handleDirtyChange = useCallback((dirty: boolean) => {
    setEditorDirty(dirty);
  }, []);

  const selectedPoints = points.filter(
    (point) => selectedPointIds.includes(point.id) && isSelectablePoint(point)
  );
  const validSelectedIds = selectedPoints.map((point) => point.id);
  const selection = buildSelection(selectedPoints);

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
                type="button"
                variant="outline"
                size="sm"
                onClick={() => (drawerOpen ? closeDrawer() : selectTab(activeTab))}
                aria-expanded={drawerOpen}
                className="h-8 gap-1.5"
              >
                <PanelRight className="h-4 w-4" aria-hidden />
                功能
              </Button>
            </>
          }
        />
      )}

      {drawerMounted && (
        <div className={drawerOpen ? "fixed inset-0 z-40 flex justify-end" : "hidden"}>
          <div className="fixed inset-0 bg-slate-900/30" onClick={closeDrawer} aria-hidden />
          <aside
            role="dialog"
            aria-label="工作区功能"
            className="relative z-10 flex h-full w-full max-w-[560px] flex-col overflow-y-auto bg-slate-50 p-4 shadow-xl"
          >
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-base font-semibold text-slate-900">工作区功能</h2>
              <Button type="button" variant="ghost" size="sm" onClick={closeDrawer} className="gap-1">
                <X className="h-4 w-4" aria-hidden />
                收起
              </Button>
            </div>

            <div className="space-y-4">
              <div className="flex flex-wrap gap-2">
                {aiAvailable && (
                  <Button
                    type="button"
                    variant={effectiveTab === "ai" ? "default" : "outline"}
                    size="sm"
                    className="gap-1.5"
                    onClick={() => selectTab("ai")}
                    aria-pressed={effectiveTab === "ai"}
                  >
                    <Sparkles className="h-4 w-4" aria-hidden />
                    AI 增强
                  </Button>
                )}
                <Button
                  type="button"
                  variant={isLibraryTab(effectiveTab) ? "default" : "outline"}
                  size="sm"
                  className="gap-1.5"
                  onClick={() => selectTab("overview")}
                  aria-pressed={isLibraryTab(effectiveTab)}
                >
                  <LayoutDashboard className="h-4 w-4" aria-hidden />
                  简历信息库
                </Button>
              </div>

              {isLibraryTab(effectiveTab) && (
                <Tabs value={effectiveTab} onValueChange={selectTab} className="space-y-4">
                  <TabsList className="grid grid-cols-3 sm:inline-flex h-auto sm:h-10 w-full sm:w-auto">
                    {LIBRARY_TABS.map((tab) => {
                      const Icon = tab.icon;
                      return (
                        <TabsTrigger key={tab.value} value={tab.value} className="gap-2">
                          <Icon className="w-4 h-4" />
                          {tab.label}
                        </TabsTrigger>
                      );
                    })}
                  </TabsList>

                  <TabsContent value="overview">
                    <LibraryOverview
                      profile={profile}
                      profileLoading={profileLoading}
                      profileError={profileError}
                      onRetryProfile={() => {
                        if (userId) void refreshProfile(userId);
                      }}
                      projects={projects}
                      points={points}
                      archivedPoints={archivedPoints}
                      libraryLoading={libraryLoading}
                      libraryError={libraryError}
                      onRetryLibrary={() => {
                        if (userId) void refreshLibrary(userId);
                      }}
                      aiAvailable={aiAvailable}
                      onEditProfile={() => selectTab("profile")}
                      onGoEntry={() => selectTab("entry")}
                      onGoDraftReview={() => {
                        setAiSection("draft");
                        selectTab("ai");
                      }}
                    />
                  </TabsContent>

                  <TabsContent value="profile">
                    <ProfilePanel
                      key={profileRevision}
                      profile={profile}
                      loading={profileLoading}
                      error={profileError}
                      onRetry={() => {
                        if (userId) void refreshProfile(userId);
                      }}
                      saving={profileSaving}
                      saveError={profileSaveError}
                      saveMessage={profileSaveMessage}
                      onSave={handleSaveProfile}
                    />
                  </TabsContent>

                  <TabsContent value="entry">
                    {userId ? (
                      <PointEntry
                        userId={userId}
                        projects={projects}
                        pointCount={points.length}
                        libraryLoading={libraryLoading}
                        libraryError={libraryError}
                        onRetryLibrary={() => void refreshLibrary(userId)}
                        onLibraryChange={() => refreshLibrary(userId)}
                      />
                    ) : (
                      <Card>
                        <CardHeader>
                          <CardTitle>录入</CardTitle>
                          <CardDescription>把经历写入点库，作为后续选点的来源。</CardDescription>
                        </CardHeader>
                        <CardContent>
                          <p className="text-sm text-slate-600">正在准备工作区…</p>
                        </CardContent>
                      </Card>
                    )}
                  </TabsContent>
                </Tabs>
              )}

              {effectiveTab === "ai" &&
                (userId ? (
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
                  />
                ) : (
                  <Card>
                    <CardHeader>
                      <CardTitle>AI 增强</CardTitle>
                      <CardDescription>
                        JD 匹配选点、缺口追问补点、导入抽取与 AI 草稿审阅。
                      </CardDescription>
                    </CardHeader>
                    <CardContent>
                      <p className="text-sm text-slate-600">正在准备工作区…</p>
                    </CardContent>
                  </Card>
                ))}

              <div className="border-t border-slate-200 pt-4">
                <Tabs value={activeTab} onValueChange={selectTab} className="space-y-4">
                  <TabsList className="grid grid-cols-3 sm:inline-flex h-auto sm:h-10 w-full sm:w-auto">
                    {LEGACY_TABS.map((tab) => {
                      const Icon = tab.icon;
                      return (
                        <TabsTrigger key={tab.value} value={tab.value} className="gap-2">
                          <Icon className="w-4 h-4" />
                          {tab.label}
                        </TabsTrigger>
                      );
                    })}
                  </TabsList>

                  <TabsContent value="select">
                    <PointSelector
                      projects={projects}
                      points={points}
                      loading={libraryLoading}
                      error={libraryError}
                      selectedPointIds={validSelectedIds}
                      onSelectionChange={setSelectedPointIds}
                      onRetry={() => {
                        if (userId) void refreshLibrary(userId);
                      }}
                      onGoEntry={() => selectTab("entry")}
                      onGoSnapshot={() => selectTab("snapshot")}
                    />
                  </TabsContent>

                  <TabsContent value="snapshot">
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

                  <TabsContent value="export">
                    {userId ? (
                      <ExportPanel
                        userId={userId}
                        snapshots={snapshots}
                        snapshotsLoading={snapshotsLoading}
                        snapshotsError={snapshotsError}
                        onRetrySnapshots={() => void refreshSnapshots(userId)}
                        onGoSnapshot={() => selectTab("snapshot")}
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
              </div>
            </div>
          </aside>
        </div>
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
