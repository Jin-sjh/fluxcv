"""用户标签状态（点库行里的 custom_tags / pending_tags）的纯函数操作。

data 是点库 JSON 文档的内存字典。这里只修改字典，不读写数据库；保存由点库服务负责。

- custom_tags: {自定义标签名: 能力域 id}
- pending_tags: {比较键: {"raw": 原始文字, "point_ids": [点 id, ...]}}
"""

from typing import Iterable

from app.modules.tag_vocabulary.vocabulary import normalize_key


def ensure_tag_state(data: dict) -> None:
    """老数据没有这两个键：补成空结构。"""
    data.setdefault("custom_tags", {})
    data.setdefault("pending_tags", {})


def custom_tags(data: dict) -> dict:
    return dict(data.get("custom_tags") or {})


def set_point_pending(data: dict, point_id: str, raws: Iterable[str]) -> None:
    """把该点的待归位记录整体替换为 raws：先移除旧记录，再登记新的。"""
    ensure_tag_state(data)
    drop_point_pending(data, point_id)
    pending = data["pending_tags"]
    for raw in raws:
        key = normalize_key(raw)
        entry = pending.setdefault(key, {"raw": raw, "point_ids": []})
        if point_id not in entry["point_ids"]:
            entry["point_ids"].append(point_id)


def drop_point_pending(data: dict, point_id: str) -> None:
    """从所有待归位记录里移除该点；没有关联点的记录整条删除。"""
    ensure_tag_state(data)
    pending = data["pending_tags"]
    for key in list(pending):
        ids = [pid for pid in pending[key]["point_ids"] if pid != point_id]
        if ids:
            pending[key]["point_ids"] = ids
        else:
            del pending[key]
