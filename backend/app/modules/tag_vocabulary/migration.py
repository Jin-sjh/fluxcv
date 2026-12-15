"""标签迁移的计划与指纹（纯函数，不读写文件）。

计划按点计算：每个非归档点的标签经归一后，
- 归一结果与原标签不同 → 进入 mapped（记录 from / to）；
- 含有未知标签 → 未知标签进入 pending（按比较键汇总，记下关联点）；
- 两者都没有 → 计入 unchanged。

指纹是点库内容（点的标签、状态、版本等）与自定义标签、待归位清单的 sha256，
不包含时间戳和历史，用于确认时检查预览之后数据有没有变化。
"""

import hashlib
import json
from typing import Dict, List, Mapping

from app.modules.tag_vocabulary.normalize import normalize_tags
from app.modules.tag_vocabulary.vocabulary import Vocabulary, normalize_key


def build_plan(data: dict, vocab: Vocabulary, custom: Mapping[str, str]) -> dict:
    mapped: List[dict] = []
    pending: Dict[str, dict] = {}
    unchanged = 0
    for point in data["points"].values():
        if point["status"] == "archived":
            continue
        old = list(point["tags"])
        kept, raws = normalize_tags(old, vocab, custom)
        if kept != old:
            mapped.append({"point_id": point["id"], "from": old, "to": kept})
        for raw in raws:
            entry = pending.setdefault(normalize_key(raw), {"raw": raw, "point_ids": []})
            entry["point_ids"].append(point["id"])
        if kept == old and not raws:
            unchanged += 1
    return {
        "mapped": mapped,
        "pending": list(pending.values()),
        "unchanged": unchanged,
    }


def fingerprint(data: dict) -> str:
    points = sorted(
        (
            [p["id"], p["project_id"], p["line"], p["tags"], p.get("metric"), p["status"], p["version"]]
            for p in data["points"].values()
        ),
        key=lambda row: row[0],
    )
    payload = {
        "points": points,
        "custom_tags": data.get("custom_tags") or {},
        "pending_tags": data.get("pending_tags") or {},
    }
    text = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
