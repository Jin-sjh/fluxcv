"""回退脚本：把点表达折叠回 v4 之前的旧形状（D8）。

用法：``python -m app.db.downgrade_point_expressions``（backend 目录，
``FLUXCV_DATABASE_URL`` 指向目标库）。

逐用户行折叠：点内默认表达写回点级 ``line/tags/metric``（点级旧字段是
默认表达的镜像，折叠以默认表达为准），非默认表达按出现顺序追加到 data
顶层 ``dropped_expressions`` 数组，随后删掉点内 ``expressions`` 键。
无 ``expressions`` 的旧形状点原样不动；仅一条默认表达时不创建
``dropped_expressions``。旧代码不读 ``dropped_expressions``，数据不丢。

脚本幂等：折叠完成后无点再有 ``expressions``，重复执行不再写库。
配套回退路径见 tools/backup-db.sh + tools/restore-db.sh（备份→折叠→
恢复到空库→逐行比对，见 D8/Rollback）。
"""

import sys

from app.db.connection import close_database, get_connection, jsonb

from app.db.migrate import _error_reason


def _fold_row(data: dict) -> tuple[int, int]:
    """折叠单行 data，返回（折叠点数，保留到 dropped 的表达条数）。"""
    folded = 0
    kept = 0
    for point in data.get("points", {}).values():
        expressions = point.get("expressions")
        if not expressions:
            continue
        default = next(
            (e for e in expressions if e.get("is_default")), None
        )
        if default is None:
            continue
        # 点级旧字段是默认表达的镜像，折叠以默认表达为准
        point["line"] = default["line"]
        point["tags"] = list(default.get("tags") or [])
        point["metric"] = default.get("metric")
        extras = [e for e in expressions if e is not default]
        if extras:
            data.setdefault("dropped_expressions", []).extend(extras)
        del point["expressions"]
        folded += 1
        kept += len(extras)
    return folded, kept


def main() -> int:
    try:
        folded_points = 0
        kept_expressions = 0
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT user_id, data FROM point_libraries"
            ).fetchall()
            for row in rows:
                data = row["data"]
                folded, kept = _fold_row(data)
                if folded == 0:
                    continue
                conn.execute(
                    "UPDATE point_libraries SET data = %s WHERE user_id = %s",
                    (jsonb(data), row["user_id"]),
                )
                folded_points += folded
                kept_expressions += kept
    except Exception as exc:
        print(f"downgrade failed: {_error_reason(exc)}", file=sys.stderr)
        return 1
    finally:
        close_database()
    print(
        f"downgraded {folded_points} point(s); "
        f"{kept_expressions} expression(s) kept in dropped_expressions"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
