"use client";

import { useRef, useState } from "react";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import type { ExperiencePoint, Project } from "@/types";
import { DraftReviewPanel } from "./draft-review-panel";
import { GapFillPanel, type GapPrefill } from "./gap-fill-panel";
import { JdMatchPanel, type BringInResult } from "./jd-match-panel";
import { ResumeImportPanel } from "./resume-import-panel";
import type { ResumeImportState } from "./use-resume-import";

export type AiSection = "jd" | "gap" | "import" | "draft";

const SECTIONS: ReadonlyArray<{ value: AiSection; label: string }> = [
  { value: "jd", label: "JD 匹配选点" },
  { value: "gap", label: "缺口追问补点" },
  { value: "import", label: "完整简历导入" },
  { value: "draft", label: "AI 草稿审阅" },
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
  section: AiSection;
  onSectionChange: (section: AiSection) => void;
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
  const nextNonce = useRef(1);

  const handleUseRequirementForGap = (requirement: string, jdText: string) => {
    setGapPrefill({ requirement, jdText, nonce: nextNonce.current });
    nextNonce.current += 1;
    onSectionChange("gap");
  };

  const handleBringInRecommendedPoints = async (
    pointIds: string[]
  ): Promise<BringInResult> => {
    const result = await onBringInRecommendedPoints(pointIds);
    if (result.availableCount > 0) onSelectTab("select");
    return result;
  };

  return (
    <Tabs
      value={section}
      onValueChange={(value) => onSectionChange(value as AiSection)}
      activationMode="manual"
      className="space-y-4"
    >
      <TabsList className="grid grid-cols-2 sm:inline-flex h-auto sm:h-10 w-full sm:w-auto">
        {SECTIONS.map((option) => (
          <TabsTrigger key={option.value} value={option.value} className="gap-2">
            {option.label}
          </TabsTrigger>
        ))}
      </TabsList>

      <TabsContent value="jd" forceMount hidden={section !== "jd"}>
        <JdMatchPanel
          userId={userId}
          onBringInRecommendedPoints={handleBringInRecommendedPoints}
          onUseRequirementForGap={handleUseRequirementForGap}
        />
      </TabsContent>

      <TabsContent value="gap" forceMount hidden={section !== "gap"}>
        <GapFillPanel
          userId={userId}
          projects={projects}
          onRefreshLibrary={onRefreshLibrary}
          prefill={gapPrefill}
        />
      </TabsContent>

      <TabsContent value="import" forceMount hidden={section !== "import"}>
        <ResumeImportPanel
          userId={userId}
          state={importState}
          aiAvailable
          onRefreshLibrary={onRefreshLibrary}
          onGoSnapshot={onGoSnapshot}
        />
      </TabsContent>

      <TabsContent value="draft" forceMount hidden={section !== "draft"}>
        <DraftReviewPanel
          userId={userId}
          projects={projects}
          points={points}
          libraryLoading={libraryLoading}
          libraryError={libraryError}
          onRefreshLibrary={onRefreshLibrary}
        />
      </TabsContent>
    </Tabs>
  );
}
