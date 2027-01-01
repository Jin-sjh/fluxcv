"use client";

import { useEffect, useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { apiClient } from "@/lib/api-client";
import type { ExperiencePoint, PointExpression } from "@/types";
import { pointErrorMessage, shouldRefreshLibrary } from "./library-shared";

const MAX_LINE = 2000;
const MAX_METRIC = 100;

interface ExpressionManagerProps {
  userId: string;
  point: ExperiencePoint;
  onChanged: () => Promise<void> | void;
}

/** 点库表达管理（D3/D4）：列出全部表达（默认标记/方向/来源），设默认、改方向、删除、追加。 */
export function ExpressionManager({ userId, point, onChanged }: ExpressionManagerProps) {
  const expressions: PointExpression[] = point.expressions ?? [];
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  const [newLine, setNewLine] = useState("");
  const [newDirection, setNewDirection] = useState("");
  const [directions, setDirections] = useState<string[]>([]);
  const [directionFor, setDirectionFor] = useState<string | null>(null);
  const [directionValue, setDirectionValue] = useState("");

  useEffect(() => {
    let alive = true;
    apiClient.getReferenceDirections().then(
      (body) => {
        if (alive) setDirections(body.directions);
      },
      () => {
        /* 软参考集加载失败不阻塞管理功能 */
      }
    );
    return () => {
      alive = false;
    };
  }, []);

  const run = async (action: () => Promise<unknown>, okMessage?: string) => {
    setBusy(true);
    setError(null);
    try {
      await action();
      if (okMessage) setError(null);
      await onChanged();
      return true;
    } catch (e) {
      setError(pointErrorMessage(e));
      if (shouldRefreshLibrary(e)) await onChanged();
      return false;
    } finally {
      setBusy(false);
    }
  };

  const handleSetDefault = (expr: PointExpression) => {
    if (expr.is_default) return;
    void run(() =>
      apiClient.patchExpression(userId, point.id, expr.id, { is_default: true })
    );
  };

  const handleSetDirection = (expr: PointExpression) => {
    const value = directionValue.trim();
    if (!value) return;
    void run(async () => {
      await apiClient.patchExpression(userId, point.id, expr.id, { direction: value });
      setDirectionFor(null);
      setDirectionValue("");
    });
  };

  const handleDelete = (expr: PointExpression) => {
    if (expressions.length <= 1) {
      setError("至少保留一条表达，不能删除");
      return;
    }
    void run(() => apiClient.deleteExpression(userId, point.id, expr.id));
  };

  const handleAdd = async () => {
    const value = newLine.trim();
    if (!value) {
      setError("新表达的描述不能为空");
      return;
    }
    if (value.length > MAX_LINE) {
      setError(`描述不能超过 ${MAX_LINE} 字`);
      return;
    }
    if (newDirection.trim().length > MAX_METRIC) {
      setError(`方向不能超过 ${MAX_METRIC} 字`);
      return;
    }
    const ok = await run(async () => {
      await apiClient.addExpression(userId, point.id, {
        line: value,
        direction: newDirection.trim() || null,
      });
      setAdding(false);
      setNewLine("");
      setNewDirection("");
    });
    if (!ok) return;
  };

  const sourceLabel: Record<string, string> = {
    human: "人工",
    ai: "AI",
    ai_edited_by_human: "AI·人工改",
  };

  if (expressions.length === 0) return null;

  return (
    <div className="space-y-2 border-t border-slate-200 pt-2">
      <p className="text-xs font-medium text-slate-600">全部表达（{expressions.length}）</p>
      <ul className="space-y-1.5">
        {expressions.map((expr) => (
          <li key={expr.id} className="rounded bg-white px-2 py-1.5 ring-1 ring-slate-200">
            <div className="flex flex-wrap items-center gap-2 text-xs">
              {expr.is_default ? (
                <Badge>默认</Badge>
              ) : (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  className="h-6 px-2 text-xs"
                  disabled={busy}
                  onClick={() => handleSetDefault(expr)}
                >
                  设为默认
                </Button>
              )}
              <span className="min-w-0 flex-1 break-words text-slate-800">{expr.line}</span>
              {expr.direction && (
                <span className="rounded bg-blue-50 px-1.5 py-0.5 text-blue-700">
                  方向：{expr.direction}
                </span>
              )}
              <span className="text-slate-400">{sourceLabel[expr.source] ?? expr.source}</span>
            </div>
            <div className="mt-1 flex flex-wrap items-center gap-1">
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="h-6 px-2 text-xs text-slate-600"
                disabled={busy}
                onClick={() => {
                  setDirectionFor(directionFor === expr.id ? null : expr.id);
                  setDirectionValue(expr.direction ?? "");
                }}
              >
                改方向
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="h-6 px-2 text-xs text-red-600"
                disabled={busy}
                onClick={() => handleDelete(expr)}
              >
                删除
              </Button>
            </div>
            {directionFor === expr.id && (
              <div className="mt-1 flex flex-wrap items-center gap-1.5">
                <Input
                  aria-label="方向"
                  value={directionValue}
                  onChange={(event) => setDirectionValue(event.target.value)}
                  className="h-7 w-48 text-xs"
                  placeholder="方向标签"
                  disabled={busy}
                />
                {directions.slice(0, 6).map((d) => (
                  <button
                    key={d}
                    type="button"
                    className="rounded bg-slate-100 px-1.5 py-0.5 text-xs text-slate-600 hover:bg-slate-200"
                    onClick={() => setDirectionValue(d)}
                  >
                    {d}
                  </button>
                ))}
                <Button
                  type="button"
                  size="sm"
                  className="h-7 px-2 text-xs"
                  disabled={busy || !directionValue.trim()}
                  onClick={() => handleSetDirection(expr)}
                >
                  保存方向
                </Button>
              </div>
            )}
          </li>
        ))}
      </ul>
      {adding ? (
        <div className="space-y-1.5 rounded bg-slate-50 p-2">
          <Input
            aria-label="新表达描述"
            value={newLine}
            onChange={(event) => setNewLine(event.target.value)}
            maxLength={MAX_LINE}
            placeholder="新表达的描述（不替换现有表达）"
            disabled={busy}
            className="text-xs"
          />
          <Input
            aria-label="新表达方向"
            value={newDirection}
            onChange={(event) => setNewDirection(event.target.value)}
            maxLength={MAX_METRIC}
            placeholder="方向（可选）"
            disabled={busy}
            className="text-xs"
          />
          <div className="flex gap-2">
            <Button type="button" size="sm" className="h-7 px-2 text-xs" disabled={busy || !newLine.trim()} onClick={handleAdd}>
              添加表达
            </Button>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              className="h-7 px-2 text-xs"
              disabled={busy}
              onClick={() => {
                setAdding(false);
                setNewLine("");
                setNewDirection("");
              }}
            >
              取消
            </Button>
          </div>
        </div>
      ) : (
        <Button
          type="button"
          variant="outline"
          size="sm"
          className="h-7 px-2 text-xs"
          disabled={busy}
          onClick={() => setAdding(true)}
        >
          追加表达
        </Button>
      )}
      {error && (
        <p role="alert" className="text-xs text-red-600">
          {error}
        </p>
      )}
    </div>
  );
}
