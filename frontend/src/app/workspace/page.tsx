"use client";

import { Suspense, useCallback, useEffect, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Download, FilePlus, FileText, ListChecks, PanelRight, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { APIError, apiClient } from "@/lib/api-client";
import { ADMIN_TOKEN_CHANGED_EVENT, getAdminToken } from "@/lib/admin-token";
import { getCurrentUserId, setCurrentUserId } from "@/lib/storage";
import type {
  ExperiencePoint,
  Project,
  ResumeSummary,
  ScenarioKey,
  SelectionItem,
} from "@/types";
import { AiPanel } from "./ai-panel";
import { errorMessage } from "./errors";
import { ExportPanel } from "./export-panel";
import { PointEntry } from "./point-entry";
import { PointSelector, isSelectablePoint } from "./point-selector";
import { ResumeEditor } from "./resume-editor";
import { SnapshotPanel, defaultSnapshotTitle } from "./snapshot-panel";
import type { BringInResult } from "./jd-match-panel";

type TabKey = "entry" | "select" | "snapshot" | "export";

const TABS: ReadonlyArray<{ value: TabKey; label: string; icon: typeof FilePlus }> = [
  { value: "entry", label: "录入", icon: FilePlus },
  { value: "select", label: "手动选点", icon: ListChecks },
  { value: "snapshot", label: "快照", icon: FileText },
  { value: "export", label: "导出", icon: Download },
];

function isTabKey(value: string | null): value is TabKey {
  return value !== null && TABS.some((tab) => tab.value === value);
}

function ensureWorkspaceUserId(): string {
  const existing = getCurrentUserId();
  if (existing) return existing;
  const generated = `user_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`;
  setCurrentUserId(generated);
  return generated;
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

async function defaultScenario(userId: string): Promise<ScenarioKey> {
  try {
    const profile = await apiClient.getProfile(userId);
    return profile.default_scenario ?? "campus_recruit";
  } catch (error) {
    if (error instanceof APIError && error.status === 404) return "campus_recruit";
    throw error;
  }
}

function WorkspaceContent() {
  const router = useRouter();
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
  const [activeTab, setActiveTab] = useState<TabKey>("entry");
  const [projects, setProjects] = useState<Project[]>([]);
  const [points, setPoints] = useState<ExperiencePoint[]>([]);
  const [libraryLoading, setLibraryLoading] = useState(true);
  const [libraryError, setLibraryError] = useState<string | null>(null);
  const [selectedPointIds, setSelectedPointIds] = useState<string[]>([]);
  const [snapshots, setSnapshots] = useState<ResumeSummary[]>([]);
  const [snapshotsLoading, setSnapshotsLoading] = useState(true);
  const [snapshotsError, setSnapshotsError] = useState<string | null>(null);
  const [aiAvailable, setAiAvailable] = useState(false);

  const snapshotsSeq = useRef(0);

  const refreshLibrary = useCallback(async (uid: string) => {
    setLibraryLoading(true);
    setLibraryError(null);
    try {
      const [nextProjects, nextPoints] = await Promise.all([
        apiClient.listProjects(uid),
        apiClient.listPoints(uid),
      ]);
      setProjects(nextProjects);
      setPoints(nextPoints);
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

  useEffect(() => {
    const uid = ensureWorkspaceUserId();
    setUserId(uid);
    void refreshLibrary(uid);
    void refreshSnapshots(uid);
  }, [refreshLibrary, refreshSnapshots]);

  useEffect(() => {
    let active = true;
    let probeSeq = 0;

    const probeAiAvailability = async () => {
      const seq = ++probeSeq;
      if (!getAdminToken()) {
        setAiAvailable(false);
        return;
      }
      try {
        const response = await apiClient.getModelConfig();
        if (active && seq === probeSeq) {
          setAiAvailable(response.success === true && response.config?.llm_available === true);
        }
      } catch {
        if (active && seq === probeSeq) setAiAvailable(false);
      }
    };

    void probeAiAvailability();
    const handleTokenChange = () => {
      void probeAiAvailability();
    };
    window.addEventListener(ADMIN_TOKEN_CHANGED_EVENT, handleTokenChange);
    return () => {
      active = false;
      window.removeEventListener(ADMIN_TOKEN_CHANGED_EVENT, handleTokenChange);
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
      setActiveTab(value);
      setDrawerMounted(true);
      setDrawerOpen(true);
      writeUrl((params) => params.set("tab", value));
    },
    [writeUrl]
  );

  const closeDrawer = useCallback(() => {
    setDrawerOpen(false);
    writeUrl((params) => params.delete("tab"));
  }, [writeUrl]);

  const openSnapshotList = useCallback(() => {
    selectTab("snapshot");
  }, [selectTab]);

  const handleDirtyChange = useCallback((dirty: boolean) => {
    setEditorDirty(dirty);
  }, []);

  const handleSnapshotDeleted = useCallback(
    (deletedId: string) => {
      if (deletedId !== resumeId) return;
      setResumeId(null);
      // 去掉地址栏里的 resume_id，让上面的解析重新挑一份简历
      router.replace(drawerOpen ? `/workspace?tab=${activeTab}` : "/workspace");
    },
    [resumeId, router, drawerOpen, activeTab]
  );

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
          onOpenSnapshotList={openSnapshotList}
          onDirtyChange={handleDirtyChange}
          onSnapshotChanged={() => {
            if (userId) void refreshSnapshots(userId);
          }}
          headerActions={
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
              {userId && aiAvailable && (
                <AiPanel
                  userId={userId}
                  projects={projects}
                  points={points}
                  libraryLoading={libraryLoading}
                  libraryError={libraryError}
                  onRefreshLibrary={() => refreshLibrary(userId)}
                  onSelectTab={selectTab}
                  onBringInRecommendedPoints={bringInRecommendedPoints}
                />
              )}

              <Tabs value={activeTab} onValueChange={selectTab} className="space-y-4">
                <TabsList className="grid grid-cols-2 sm:inline-flex h-auto sm:h-10 w-full sm:w-auto">
                  {TABS.map((tab) => {
                    const Icon = tab.icon;
                    return (
                      <TabsTrigger key={tab.value} value={tab.value} className="gap-2">
                        <Icon className="w-4 h-4" />
                        {tab.label}
                      </TabsTrigger>
                    );
                  })}
                </TabsList>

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
                      snapshotsLoading={snapshotsLoading}
                      snapshotsError={snapshotsError}
                      onRefreshSnapshots={() => refreshSnapshots(userId)}
                      onRetrySnapshots={() => void refreshSnapshots(userId)}
                      onGoSelect={() => selectTab("select")}
                      onBeforeOpen={() => {
                        if (editorDirty && !window.confirm("当前简历有未保存的修改，切换后会丢失。确定切换吗？")) {
                          return false;
                        }
                        setDrawerOpen(false);
                        return true;
                      }}
                      onSnapshotDeleted={handleSnapshotDeleted}
                      onBeforeDelete={(id) =>
                        !(id === resumeId && editorDirty) ||
                        window.confirm("这份简历有未保存的修改，删除后会丢失。确定删除吗？")
                      }
                    />
                  ) : (
                    <Card>
                      <CardHeader>
                        <CardTitle>快照</CardTitle>
                        <CardDescription>用已选的点创建快照，查看和删除已保存的快照。</CardDescription>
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
    <Suspense fallback={<WorkspaceLoading />}>
      <WorkspaceContent />
    </Suspense>
  );
}
