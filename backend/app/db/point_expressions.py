"""点库表达的底层助手（D6 共享助手）。

仅依赖标准库，不得 import app.models / app.modules：
app.db 现有单向依赖只到 app.db.connection，业务侧（app.modules）依赖 app.db，
反向 import 会形成环。D6 迁移、D7 回滚/历史合成、D10 旧选择回退共用
synthesize_default_expression 作为合成默认表达的单一事实源。
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def synthesize_default_expression(line: str, tags: list, metric: str | None) -> dict:
    """按 D1 形状构造一条默认表达（plain dict）。

    - id: uuid4 字符串（与业务侧 _new_id() 同语义）
    - direction: None（旧形状没有方向信息）
    - is_default: True
    - source: "human"（存量点都是人工写入；D7/D10 调用方按点来源覆盖）
    - created_at: 当前 UTC 时间（调用方可用点自身时间戳覆盖）
    """
    return {
        "id": str(uuid.uuid4()),
        "line": line,
        "tags": list(tags or []),
        "metric": metric,
        "direction": None,
        "is_default": True,
        "source": "human",
        "created_at": _now_iso(),
    }
