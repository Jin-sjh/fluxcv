"use client";

import { useEffect, useRef, useState } from "react";
import { History, Pencil } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { apiClient } from "@/lib/api-client";
import type { ExperiencePoint, PointUpdate, StatusAction } from "@/types";
import {
  isSelectablePoint,
  parseTags,
  pointErrorMessage,
  shouldRefreshLibrary,
  statusActionsFor,
  STATUS_ACTION_LABELS,
  STATUS_LABELS,
} from "./library-shared";
import { ExpressionManager } from "./expression-manager";

const MAX_LINE = 2000;
const MAX_METRIC = 100;

interface PointRowProps {
  userId: string;
  point: ExperiencePoint;
  checked: boolean;
  onCheckedChange: (pointId: string, checked: boolean) => void;
  onChanged: () => Promise<void> | void;
  onShowHistory: (point: ExperiencePoint) => void;
  /** D10：本次选择的所选表达（point_id → expression_id；缺省 = 默认表达），切换只影响本次选择 */
  selectedExpressionId?: string;
  onSelectedExpressionChange?: (pointId: string, expressionId: string | null) => void;
}

function sameTags(a: string[], b: string[]): boolean {
  return a.length === b.length && a.every((tag, index) => tag === b[index]);
}

export function PointRow({
  userId,
  point,
  checked,
  onCheckedChange,
  onChanged,
  onShowHistory,
  selectedExpressionId,
  onSelectedExpressionChange,
}: PointRowProps) {
  const [editing, setEditing] = useState(false);
  const [line, setLine] = useState(point.line);
  const [tags, setTags] = useState(point.tags.join(", "));
  const [metric, setMetric] = useState(point.metric ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [showExpressions, setShowExpressions] = useState(false);

  const selectable = isSelectablePoint(point);

  // 外部刷新（含 409 自动重载/并发）使该点版本前进时，丢弃陈旧编辑表单，防止用旧输入静默覆盖新内容
  const baseVersionRef = useRef(point.version);
  useEffect(() => {
    if (baseVersionRef.current !== point.version) {
      baseVersionRef.current = point.version;
      if (editing) {
        setEditing(false);
        setError(null);
        setNotice("该点已有新变化，表单已刷新为最新内容，请重新编辑");
      }
    }
  }, [point.version, editing]);

  const startEdit = () => {
    setLine(point.line);
    setTags(point.tags.join(", "));
    setMetric(point.metric ?? "");
    setError(null);
    setNotice(null);
    setEditing(true);
  };

  const buildPatch = (): PointUpdate => {
    const patch: PointUpdate = {};
    const nextLine = line.trim();
    const nextTags = parseTags(tags);
    const nextMetric = metric.trim() || null;
    if (nextLine !== point.line) patch.line = nextLine;
    if (!sameTags(nextTags, point.tags)) patch.tags = nextTags;
    if (nextMetric !== (point.metric ?? null)) patch.metric = nextMetric;
    return patch;
  };

  const handleSave = async () => {
    const nextLine = line.trim();
    if (!nextLine) {
      setError("经历描述不能为空");
      return;
    }
    if (nextLine.length > MAX_LINE) {
      setError(`经历描述不能超过 ${MAX_LINE} 字`);
      return;
    }
    if (metric.trim().length > MAX_METRIC) {
      setError(`量化结果不能超过 ${MAX_METRIC} 字`);
      return;
    }
    const patch = buildPatch();
    if (Object.keys(patch).length === 0) {
      setEditing(false);
      return;
    }
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await apiClient.updatePoint(userId, point.id, {
        ...patch,
        expected_version: point.version,
      });
      setEditing(false);
      setNotice("已保存修改。");
      await onChanged();
    } catch (e) {
      setError(pointErrorMessage(e));
      if (shouldRefreshLibrary(e)) await onChanged();
    } finally {
      setBusy(false);
    }
  };

  const handleStatus = async (action: StatusAction) => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await apiClient.changePointStatus(userId, point.id, {
        action,
        actor: "human",
        expected_version: point.version,
      });
      await onChanged();
    } catch (e) {
      setError(pointErrorMessage(e));
      if (shouldRefreshLibrary(e)) await onChanged();
    } finally {
      setBusy(false);
    }
  };

  if (editing) {
    return (
      <li className="space-y-3 bg-slate-50 px-4 py-3">
        <div className="space-y-1.5">
          <label htmlFor={`point-line-${point.id}`} className="text-sm font-medium text-slate-700">
            经历描述
          </label>
          <Textarea
            id={`point-line-${point.id}`}
            value={line}
            onChange={(event) => setLine(event.target.value)}
            maxLength={MAX_LINE}
            disabled={busy}
          />
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="space-y-1.5">
            <label htmlFor={`point-tags-${point.id}`} className="text-sm font-medium text-slate-700">
              标签
            </label>
            <Input
              id={`point-tags-${point.id}`}
              value={tags}
              onChange={(event) => setTags(event.target.value)}
              placeholder="用逗号分隔"
              disabled={busy}
            />
          </div>
          <div className="space-y-1.5">
            <label htmlFor={`point-metric-${point.id}`} className="text-sm font-medium text-slate-700">
              量化结果
            </label>
            <Input
              id={`point-metric-${point.id}`}
              value={metric}
              onChange={(event) => setMetric(event.target.value)}
              maxLength={MAX_METRIC}
              placeholder="可选"
              disabled={busy}
            />
          </div>
        </div>
        {error && (
          <p role="alert" className="text-sm text-red-600">
            {error}
          </p>
        )}
        <div className="flex flex-wrap gap-2">
          <Button type="button" size="sm" onClick={handleSave} disabled={busy}>
            {busy ? "保存中…" : "保存修改"}
          </Button>
          <Button
            type="button"
            size="sm"
            variant="ghost"
            onClick={() => {
              setEditing(false);
              setError(null);
            }}
            disabled={busy}
          >
            取消
          </Button>
        </div>
      </li>
    );
  }

  return (
    <li className="space-y-1.5 px-4 py-3">
      <div className="flex items-start gap-3">
        <input
          type="checkbox"
          aria-label={`勾选点：${point.line.slice(0, 20)}`}
          className="mt-1 h-4 w-4 shrink-0 rounded border-slate-300 text-blue-600 focus:ring-blue-500 disabled:cursor-not-allowed"
          checked={checked}
          disabled={!selectable || busy}
          onChange={(event) => onCheckedChange(point.id, event.target.checked)}
        />
        <div className="min-w-0 flex-1 space-y-1">
          <span className="flex flex-wrap items-center gap-2">
            <span className="break-words text-sm text-slate-900">{point.line}</span>
            <Badge variant={selectable ? "secondary" : "outline"}>{STATUS_LABELS[point.status]}</Badge>
          </span>
          {(point.tags.length > 0 || point.metric) && (
            <span className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
              {point.tags.map((tag) => (
                <span key={tag} className="rounded bg-slate-100 px-1.5 py-0.5">
                  #{tag}
                </span>
              ))}
              {point.metric && <span>量化：{point.metric}</span>}
            </span>
          )}
          {!selectable && (
            <span className="block text-xs text-slate-500">仅已确认或已锁定的点可选</span>
          )}
        </div>
      </div>
      {error && (
        <p role="alert" className="pl-7 text-xs text-red-600">
          {error}
        </p>
      )}
      {notice && (
        <p role="status" className="pl-7 text-xs text-emerald-700">
          {notice}
        </p>
      )}
      <div className="flex flex-wrap items-center gap-1 pl-7">
        <Button
          type="button"
          variant="ghost"
          size="sm"
          className="h-7 gap-1 px-2 text-xs text-slate-600"
          onClick={startEdit}
          disabled={busy}
        >
          <Pencil className="h-3.5 w-3.5" aria-hidden />
          编辑
        </Button>
        <Button
          type="button"
          variant="ghost"
          size="sm"
          className="h-7 gap-1 px-2 text-xs text-slate-600"
          onClick={() => setShowExpressions((v) => !v)}
          disabled={busy}
        >
          表达{point.expressions && point.expressions.length > 1 ? `（${point.expressions.length}）` : ""}
        </Button>
        {statusActionsFor(point).map((action) => (
          <Button
            key={action}
            type="button"
            variant="ghost"
            size="sm"
            className="h-7 px-2 text-xs text-slate-600"
            onClick={() => handleStatus(action)}
            disabled={busy}
          >
            {STATUS_ACTION_LABELS[action]}
          </Button>
        ))}
        <Button
          type="button"
          variant="ghost"
          size="sm"
          className="h-7 gap-1 px-2 text-xs text-slate-600"
          onClick={() => onShowHistory(point)}
          disabled={busy}
        >
          <History className="h-3.5 w-3.5" aria-hidden />
          历史
        </Button>
      </div>
      {showExpressions && (
        <div className="pl-7 space-y-2">
          <ExpressionManager userId={userId} point={point} onChanged={onChanged} />
          {checked && onSelectedExpressionChange && (point.expressions?.length ?? 0) > 1 && (
            <div className="border-t border-slate-200 pt-2">
              <p className="text-xs font-medium text-slate-600">本次简历使用的表达（只影响这次选择，不改点库默认）</p>
              <div className="mt-1 flex flex-wrap gap-1.5">
                <button
                  type="button"
                  className={`rounded px-2 py-1 text-xs ring-1 ${
                    !selectedExpressionId
                      ? "bg-blue-600 text-white ring-blue-600"
                      : "bg-white text-slate-600 ring-slate-300 hover:bg-slate-50"
                  }`}
                  onClick={() => onSelectedExpressionChange(point.id, null)}
                >
                  默认
                </button>
                {(point.expressions ?? [])
                  .filter((expr) => !expr.is_default)
                  .map((expr) => (
                    <button
                      key={expr.id}
                      type="button"
                      className={`rounded px-2 py-1 text-xs ring-1 ${
                        selectedExpressionId === expr.id
                          ? "bg-blue-600 text-white ring-blue-600"
                          : "bg-white text-slate-600 ring-slate-300 hover:bg-slate-50"
                      }`}
                      onClick={() => onSelectedExpressionChange(point.id, expr.id)}
                    >
                      {expr.line.slice(0, 24)}
                      {expr.direction ? `［${expr.direction}］` : ""}
                    </button>
                  ))}
              </div>
            </div>
          )}
        </div>
      )}
    </li>
  );
}
