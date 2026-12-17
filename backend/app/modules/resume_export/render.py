"""
简历快照 -> 源码 / 纯文本（纯函数，只读快照，不读点库和档案）。

`markup` 是快照上保存的用户源码；保存过就原样导出，否则由 `modules` 现场生成。
纯文本从同一份源码剥离记号得到（见 `source.py`）。
"""

from app.models import ResumeSnapshot
from app.modules.resume_export.source import snapshot_to_source, source_to_text


def render_markup(snapshot: ResumeSnapshot) -> str:
    if snapshot.markup is not None:
        return snapshot.markup
    return snapshot_to_source(snapshot)


def render_text(snapshot: ResumeSnapshot) -> str:
    """纯文本：对与 `format=markup` 相同的源码剥离记号。"""
    return source_to_text(render_markup(snapshot))


def render(snapshot: ResumeSnapshot, fmt: str) -> str:
    if fmt == "markup":
        return render_markup(snapshot)
    if fmt == "text":
        return render_text(snapshot)
    raise ValueError(f"unknown export format: {fmt}")
