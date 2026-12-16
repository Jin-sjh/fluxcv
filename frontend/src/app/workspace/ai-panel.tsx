"use client";

import { useRef, useState } from "react";
import { ChevronDown, ChevronUp, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { ExperiencePoint, Project } from "@/types";
import { DraftReviewPanel } from "./draft-review-panel";
import { GapFillPanel, type GapPrefill } from "./gap-fill-panel";
import { ImportPanel } from "./import-panel";
import { JdMatchPanel, type BringInResult } from "./jd-match-panel";

type SectionKey = "jd" | "gap" | "import" | "draft";

const SECTIONS: ReadonlyArray<{ value: SectionKey; label: string }> = [
  { value: "jd", label: "JD 匹配选点" },
  { value: "gap", label: "缺口追问补点" },
  { value: "import", label: "导入抽取" },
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
}: AiPanelProps) {
  const [expanded, setExpanded] = useState(false);
  const [section, setSection] = useState<SectionKey>("jd");
  const [gapPrefill, setGapPrefill] = useState<GapPrefill | null>(null);
  const nextNonce = useRef(1);

  const handleUseRequirementForGap = (requirement: string, jdText: string) => {
    setGapPrefill({ requirement, jdText, nonce: nextNonce.current });
    nextNonce.current += 1;
    setSection("gap");
  };

  const handleBringInRecommendedPoints = async (
    pointIds: string[]
  ): Promise<BringInResult> => {
    const result = await onBringInRecommendedPoints(pointIds);
    if (result.availableCount > 0) onSelectTab("select");
    return result;
  };

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-1">
            <CardTitle className="flex items-center gap-2 text-lg">
              <Sparkles className="w-5 h-5" />
              AI 增强
            </CardTitle>
            <CardDescription>
              JD 匹配选点、缺口追问补点、导入抽取与 AI 草稿审阅。
            </CardDescription>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="gap-1"
            onClick={() => setExpanded((prev) => !prev)}
            aria-expanded={expanded}
          >
            {expanded ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
            {expanded ? "收起" : "展开"}
          </Button>
        </div>
      </CardHeader>

      {expanded && (
        <CardContent className="space-y-4">
          <div className="flex flex-wrap gap-2">
            {SECTIONS.map((option) => (
              <Button
                key={option.value}
                type="button"
                variant={section === option.value ? "default" : "outline"}
                size="sm"
                onClick={() => setSection(option.value)}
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
            <ImportPanel userId={userId} onRefreshLibrary={onRefreshLibrary} />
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
        </CardContent>
      )}
    </Card>
  );
}
