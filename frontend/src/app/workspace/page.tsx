"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowLeft,
  Download,
  FilePlus,
  FileText,
  ListChecks,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { apiClient } from "@/lib/api-client";
import { getCurrentUserId, setCurrentUserId } from "@/lib/storage";
import type { ExperiencePoint, Project, ResumeSummary, SelectionItem } from "@/types";
import { errorMessage } from "./errors";
import { ExportPanel } from "./export-panel";
import { PointEntry } from "./point-entry";
import { PointSelector, isSelectablePoint } from "./point-selector";
import { SnapshotPanel } from "./snapshot-panel";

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

function readTabFromUrl(): TabKey {
  if (typeof window === "undefined") return "entry";
  const value = new URLSearchParams(window.location.search).get("tab");
  return isTabKey(value) ? value : "entry";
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

export default function WorkspacePage() {
  const [activeTab, setActiveTab] = useState<TabKey>("entry");
  const [userId, setUserId] = useState<string | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [points, setPoints] = useState<ExperiencePoint[]>([]);
  const [libraryLoading, setLibraryLoading] = useState(true);
  const [libraryError, setLibraryError] = useState<string | null>(null);
  const [selectedPointIds, setSelectedPointIds] = useState<string[]>([]);
  const [snapshots, setSnapshots] = useState<ResumeSummary[]>([]);
  const [snapshotsLoading, setSnapshotsLoading] = useState(true);
  const [snapshotsError, setSnapshotsError] = useState<string | null>(null);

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
    setSnapshotsLoading(true);
    setSnapshotsError(null);
    try {
      const nextSnapshots = await apiClient.listResumeSnapshots(uid);
      setSnapshots(nextSnapshots);
    } catch (error) {
      setSnapshotsError(errorMessage(error));
    } finally {
      setSnapshotsLoading(false);
    }
  }, []);

  useEffect(() => {
    setActiveTab(readTabFromUrl());
    const uid = ensureWorkspaceUserId();
    setUserId(uid);
    void refreshLibrary(uid);
    void refreshSnapshots(uid);
  }, [refreshLibrary, refreshSnapshots]);

  const selectedPoints = points.filter(
    (point) => selectedPointIds.includes(point.id) && isSelectablePoint(point)
  );
  const validSelectedIds = selectedPoints.map((point) => point.id);
  const selection = buildSelection(selectedPoints);

  const selectTab = (value: string) => {
    if (!isTabKey(value)) return;
    setActiveTab(value);
    const url = new URL(window.location.href);
    if (value === "entry") {
      url.searchParams.delete("tab");
    } else {
      url.searchParams.set("tab", value);
    }
    window.history.replaceState(null, "", url.toString());
  };

  return (
    <main className="min-h-screen bg-slate-50">
      <div className="max-w-5xl mx-auto px-4 py-8 space-y-6">
        <header className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-1">
            <h1 className="text-2xl font-bold text-slate-900">核心工作区</h1>
            <p className="text-sm text-slate-600">
              录入经历、手动选点、创建简历快照，并导出 Markdown 或纯文本。
            </p>
          </div>
          <Link href="/">
            <Button variant="outline" size="sm" className="gap-2">
              <ArrowLeft className="w-4 h-4" />
              返回首页
            </Button>
          </Link>
        </header>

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
    </main>
  );
}
