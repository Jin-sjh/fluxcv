"use client";

import {
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent as ReactKeyboardEvent,
} from "react";
import { Check, ChevronDown, Search } from "lucide-react";
import { Input } from "@/components/ui/input";
import { EXPERIENCE_TYPE_OPTIONS } from "@/lib/experience-type";
import { cn } from "@/lib/utils";
import type {
  ExperiencePoint,
  ImportProjectMatchCandidate,
  Project,
  ProjectType,
} from "@/types";

export const REASON_LABELS: Record<string, string> = {
  same_name: "名称相同",
  similar_name: "名称相似",
  name_contains: "名称包含",
  name_prefix: "名称前缀相同",
  same_org_role_time: "组织/角色/时间相同",
  same_org_time: "组织与时间相同",
};

const TYPE_LABELS: Record<string, string> = Object.fromEntries(
  EXPERIENCE_TYPE_OPTIONS.map((opt) => [opt.value, opt.label])
);

interface PickerOption {
  id: string;
  name: string;
  organization: string;
  role: string;
  time: string;
  type?: ProjectType;
  pointCount?: number;
  searchText: string;
  reasons: string[];
  recommended: boolean;
}

function optionMeta(option: PickerOption): string {
  const parts: string[] = [];
  if (option.type) parts.push(TYPE_LABELS[option.type] ?? option.type);
  if (option.organization) parts.push(option.organization);
  if (option.role) parts.push(option.role);
  if (option.time) parts.push(option.time);
  if (option.pointCount !== undefined) parts.push(`${option.pointCount} 条经历点`);
  return parts.join(" · ");
}

function baseSearchText(option: { type?: ProjectType; organization: string; role: string; time: string }, lines: string[]): string {
  return [
    TYPE_LABELS[option.type ?? ""] ?? "",
    option.organization,
    option.role,
    option.time,
    ...lines,
  ]
    .join(" ")
    .toLowerCase();
}

interface ProjectTargetPickerProps {
  value: string;
  onChange: (projectId: string) => void;
  projects: Project[];
  points: ExperiencePoint[];
  candidates: ImportProjectMatchCandidate[];
  disabled?: boolean;
}

export function ProjectTargetPicker({
  value,
  onChange,
  projects,
  points,
  candidates,
  disabled = false,
}: ProjectTargetPickerProps) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const containerRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const listRef = useRef<HTMLDivElement>(null);
  const listId = useId();

  useEffect(() => {
    if (disabled) setOpen(false);
  }, [disabled]);

  useEffect(() => {
    if (!open) return;
    const onPointerDown = (event: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    // 捕获阶段先于 Radix Dialog 的 document Escape 监听，避免按 Esc 只关下拉却把外层弹窗一并关闭。
    const onEscapeCapture = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      event.preventDefault();
      event.stopPropagation();
      setOpen(false);
      triggerRef.current?.focus();
    };
    document.addEventListener("mousedown", onPointerDown);
    window.addEventListener("keydown", onEscapeCapture, true);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      window.removeEventListener("keydown", onEscapeCapture, true);
    };
  }, [open]);

  const { pointCountById, pointLinesById } = useMemo(() => {
    const counts = new Map<string, number>();
    const lines = new Map<string, string[]>();
    for (const point of points) {
      counts.set(point.project_id, (counts.get(point.project_id) ?? 0) + 1);
      const bucket = lines.get(point.project_id);
      if (bucket) bucket.push(point.line);
      else lines.set(point.project_id, [point.line]);
    }
    return { pointCountById: counts, pointLinesById: lines };
  }, [points]);

  const allOptions = useMemo<PickerOption[]>(
    () =>
      projects.map((project) => {
        const lines = pointLinesById.get(project.id) ?? [];
        const pointCount = pointCountById.get(project.id) ?? 0;
        return {
          id: project.id,
          name: project.name,
          organization: project.organization,
          role: project.role,
          time: project.time,
          type: project.type,
          pointCount,
          searchText: `${project.name} ${baseSearchText(project, lines)}`.toLowerCase(),
          reasons: [],
          recommended: false,
        };
      }),
    [projects, pointCountById, pointLinesById]
  );

  const recommendedOptions = useMemo<PickerOption[]>(
    () =>
      candidates.map((candidate) => {
        const project = projects.find((item) => item.id === candidate.project_id);
        const lines = pointLinesById.get(candidate.project_id) ?? [];
        const option: PickerOption = {
          id: candidate.project_id,
          name: candidate.name,
          organization: candidate.organization || project?.organization || "",
          role: candidate.role || project?.role || "",
          time: candidate.time || project?.time || "",
          type: project?.type,
          pointCount: project ? pointCountById.get(project.id) ?? 0 : undefined,
          searchText: "",
          reasons: candidate.reasons,
          recommended: true,
        };
        option.searchText = `${option.name} ${baseSearchText(option, lines)}`.toLowerCase();
        return option;
      }),
    [candidates, projects, pointCountById, pointLinesById]
  );

  const recommendedIds = useMemo(
    () => new Set(recommendedOptions.map((option) => option.id)),
    [recommendedOptions]
  );
  const otherOptions = useMemo(
    () => allOptions.filter((option) => !recommendedIds.has(option.id)),
    [allOptions, recommendedIds]
  );

  const keyword = query.trim().toLowerCase();
  const filteredRecommended = keyword
    ? recommendedOptions.filter((option) => option.searchText.includes(keyword))
    : recommendedOptions;
  const filteredAll = keyword
    ? otherOptions.filter((option) => option.searchText.includes(keyword))
    : otherOptions;

  const selected =
    recommendedOptions.find((option) => option.id === value) ??
    allOptions.find((option) => option.id === value);
  const selectedMeta = selected ? optionMeta(selected) : "";

  const toggleOpen = () => {
    if (disabled) return;
    setOpen((prev) => {
      if (!prev) setQuery("");
      return !prev;
    });
  };

  const selectOption = (projectId: string) => {
    onChange(projectId);
    setOpen(false);
    setQuery("");
    triggerRef.current?.focus();
  };

  const handleKeyDown = (event: ReactKeyboardEvent<HTMLDivElement>) => {
    if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
    const container = listRef.current;
    if (!container) return;
    const options = Array.from(container.querySelectorAll<HTMLButtonElement>('[role="option"]'));
    if (options.length === 0) return;
    event.preventDefault();
    const current = options.indexOf(document.activeElement as HTMLButtonElement);
    const next =
      event.key === "ArrowDown"
        ? (current + 1) % options.length
        : current <= 0
          ? options.length - 1
          : current - 1;
    options[next]?.focus();
  };

  const renderOption = (option: PickerOption) => {
    const isSelected = option.id === value;
    const meta = optionMeta(option);
    return (
      <button
        key={option.id}
        type="button"
        role="option"
        aria-selected={isSelected}
        onClick={() => selectOption(option.id)}
        className={cn(
          "flex w-full items-start gap-2 rounded-md px-2 py-1.5 text-left text-sm text-ink outline-none hover:bg-hairline-soft focus-visible:bg-hairline-soft",
          isSelected && "bg-hairline-soft"
        )}
      >
        <span className="min-w-0 flex-1 space-y-0.5">
          <span className="block truncate font-medium">{option.name}</span>
          {meta && <span className="block text-xs text-mute">{meta}</span>}
          {option.recommended && option.reasons.length > 0 && (
            <span className="block text-xs text-link-deep">
              推荐原因：{option.reasons.map((reason) => REASON_LABELS[reason] ?? reason).join("、")}
            </span>
          )}
        </span>
        {isSelected && <Check className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />}
      </button>
    );
  };

  return (
    <div ref={containerRef} className="relative">
      <button
        ref={triggerRef}
        type="button"
        disabled={disabled}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={listId}
        onClick={toggleOpen}
        className={cn(
          "flex min-h-10 w-full items-center justify-between gap-2 rounded-md border border-hairline bg-elevated px-3 py-1.5 text-left text-sm text-ink focus:border-link focus:outline-none focus:ring-2 focus:ring-link/20 disabled:cursor-not-allowed disabled:bg-hairline-soft disabled:opacity-50",
          !selected && "text-faint"
        )}
      >
        <span className="min-w-0 flex-1">
          {selected ? (
            <span className="flex flex-col">
              <span className="truncate font-medium text-ink">{selected.name}</span>
              {selectedMeta && <span className="truncate text-xs text-mute">{selectedMeta}</span>}
            </span>
          ) : (
            <span>选择目标项目</span>
          )}
        </span>
        <ChevronDown className="h-4 w-4 shrink-0 text-mute" aria-hidden />
      </button>

      {open && (
        <div
          onKeyDown={handleKeyDown}
          className="absolute left-0 right-0 z-30 mt-1 overflow-hidden rounded-lg border border-hairline bg-elevated shadow-level-2"
        >
          <div className="relative border-b border-hairline p-2">
            <Search
              className="pointer-events-none absolute left-4 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-mute"
              aria-hidden
            />
            <Input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="搜索项目名称、组织、角色、时间、类型或经历点"
              aria-label="搜索目标项目"
              className="h-8 pl-8 text-sm"
              autoFocus
            />
          </div>
          <div
            ref={listRef}
            id={listId}
            role="listbox"
            aria-label="选择目标项目"
            className="max-h-72 overflow-y-auto p-1"
          >
            {candidates.length === 0 && projects.length > 0 && !keyword && (
              <p className="px-2 py-1 text-xs text-mute">
                未自动匹配到已有项目，已列出点库全部项目，可手动选择
              </p>
            )}
            {filteredRecommended.length > 0 && (
              <div role="group" aria-label="推荐匹配">
                <div className="px-2 pb-1 pt-2 text-xs font-medium text-mute">推荐匹配</div>
                {filteredRecommended.map(renderOption)}
              </div>
            )}
            {filteredAll.length > 0 && (
              <div role="group" aria-label="全部项目">
                <div className="px-2 pb-1 pt-2 text-xs font-medium text-mute">全部项目</div>
                {filteredAll.map(renderOption)}
              </div>
            )}
            {filteredRecommended.length === 0 && filteredAll.length === 0 && (
              <p className="px-2 py-2 text-xs text-mute">
                {projects.length === 0 && candidates.length === 0
                  ? "暂无可选已有项目，请先到信息库新建项目，或选择「新建」"
                  : "没有匹配的项目"}
              </p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
