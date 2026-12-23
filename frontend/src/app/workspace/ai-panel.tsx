"use client";

import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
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
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        {SECTIONS.map((option) => (
          <Button
            key={option.value}
            type="button"
            variant={section === option.value ? "default" : "outline"}
            size="sm"
            onClick={() => onSectionChange(option.value)}
            aria-pressed={section === option.value}
          >
            {option.label}
          </Button>
        ))}
      </div>

      {section === "jd" && (
        <JdMatchPanel
          userId={userId}
          onBringInRecommendedPoints={handleBringInRecommendedPoints}
          onUseRequirementForGap={handleUseRequirementForGap}
        />
      )}

      {section === "gap" && (
        <GapFillPanel
          userId={userId}
          projects={projects}
          onRefreshLibrary={onRefreshLibrary}
          prefill={gapPrefill}
        />
      )}

      {section === "import" && (
        <ResumeImportPanel
          userId={userId}
          state={importState}
          aiAvailable
          onRefreshLibrary={onRefreshLibrary}
          onGoSnapshot={onGoSnapshot}
        />
      )}

      {section === "draft" && (
        <DraftReviewPanel
          userId={userId}
          projects={projects}
          points={points}
          libraryLoading={libraryLoading}
          libraryError={libraryError}
          onRefreshLibrary={onRefreshLibrary}
        />
      )}
    </div>
  );
}
