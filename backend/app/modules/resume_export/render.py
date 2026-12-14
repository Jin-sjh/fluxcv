"""
简历快照 -> 协议文本 / 纯文本（纯函数，只读快照，不读点库和档案）。

用户写的字符串在输出前一律先净化：保证协议结构不会被用户内容破坏或伪造。
净化是不可逆的（目的是结构安全，不是字节还原）。
"""

import json
import re
from typing import Any, List, Optional

_LINE_BREAKS = re.compile(r"\r\n|[\r\n\v\f\x1c\x1d\x1e\x85\u2028\u2029]")
_LINE_START_MARKERS = "#-+*>\\"
_SCALAR_EXTRA = set(" .·()（）/+-_")


def _fold(value: Any) -> str:
    if value is None:
        return ""
    return _LINE_BREAKS.sub(" ", str(value)).strip()


def clean(value: Any) -> str:
    """换行折成一个空格并去首尾空白；`<!--`、`-->` 不能冒充注释；全角 `｜` 是标题里的时间分隔符，内容里的换成半角。"""
    return _fold(value).replace("<!--", "&lt;!--").replace("-->", "--&gt;").replace("｜", "|")


def _lead(text: str) -> str:
    """已净化的文字：行首若是协议记号就加一个反斜杠。"""
    return "\\" + text if text and text[0] in _LINE_START_MARKERS else text


def line(value: Any) -> str:
    """单独成行的文字：先净化，行首若是协议记号就加一个反斜杠。"""
    return _lead(clean(value))


def tag(value: Any) -> Optional[str]:
    """标签：去开头 `#`，空白折成 `-`，`--` 压成 `-`（`-->` 因此不会提前结束注释），为空返回 None。"""
    text = re.sub(r"\s+", "-", re.sub(r"^[#\s]+", "", _fold(value)))
    while "--" in text:
        text = text.replace("--", "-")
    return "#" + text if text else None


def tags(values: List[Any]) -> List[str]:
    """去重，保持首次出现的顺序。"""
    seen: List[str] = []
    for value in values:
        item = tag(value)
        if item and item not in seen:
            seen.append(item)
    return seen


def scalar(value: Any) -> str:
    """front matter 的取值：只含安全字符时写裸值，否则写成 JSON 风格的双引号字符串。"""
    text = clean(value)
    safe = (bool(text) and text[0].isalnum() and text[-1] != " "
            and all(ch.isalnum() or ch in _SCALAR_EXTRA for ch in text))
    return text if safe else json.dumps(text, ensure_ascii=False)


# ---------------------------------------------------------------- 中间表示：段落 -> 组 -> 行

from app.models import ResumeSnapshot  # noqa: E402
from app.models.resume_structure import EXPERIENCE_MODULES  # noqa: E402

UNTITLED = "（未命名）"


class Group:
    """一组紧挨着的行：可选的标题行（带可选的标签），后面是条目或段落行。"""

    def __init__(self, heading: Optional[str] = None, tags_: Optional[List[str]] = None, lines: Optional[List[str]] = None):
        self.heading = heading
        self.tags = tags_ or []
        self.lines = lines or []


def _strs(value: Any) -> List[str]:
    return [clean(v) for v in value if clean(v)] if isinstance(value, list) else []


def _heading(parts: List[str], time: str) -> str:
    text = " · ".join(p for p in parts if p) or UNTITLED
    return f"{text}｜{time}" if time else text


def _experience_groups(content: Any) -> List[Group]:
    groups = []
    for entry in content:
        project, points = entry["project"], entry["points"]
        names: List[str] = []
        for name in (clean(project.get("organization")), clean(project.get("name"))):
            if name and name not in names:
                names.append(name)
        head = _heading(names + ([clean(project.get("role"))] if clean(project.get("role")) else []),
                        clean(project.get("time")))
        lines = [f"- {clean(p.get('line'))}" for p in points if clean(p.get("line"))]
        found = tags([t for p in points if isinstance(p.get("tags"), list) for t in p["tags"]])
        groups.append(Group(head, found, lines))
    return groups


def _education_groups(content: Any) -> List[Group]:
    groups = []
    for entry in content:
        base = " · ".join(p for p in (clean(entry.get("school")), clean(entry.get("major"))) if p)
        if clean(entry.get("degree")):
            base += f"（{clean(entry.get('degree'))}）"
        lines = []
        if clean(entry.get("gpa")):
            lines.append(f"- GPA：{clean(entry.get('gpa'))}")
        if clean(entry.get("ranking")):
            lines.append(f"- 排名：{clean(entry.get('ranking'))}")
        courses = _strs(entry.get("courses"))
        if courses:
            lines.append(f"- 主修课程：{'、'.join(courses)}")
        groups.append(Group(_heading([base], clean(entry.get("time"))), None, lines))
    return groups


def _profile_groups(key: str, content: Any) -> List[Group]:
    if key == "job_intention":
        lines = []
        for label, field in (("意向岗位", "positions"), ("意向城市", "cities")):
            items = _strs(content.get(field))
            if items:
                lines.append(f"- {label}：{'、'.join(items)}")
        return [Group(lines=lines)] if lines else []
    if key == "self_evaluation":
        return [Group(lines=[line(content)])] if clean(content) else []
    if key == "skills":
        items = _strs(content)
        return [Group(lines=[line("、".join(items))])] if items else []
    if key == "certificates":
        lines = []
        for cert in content:
            name, detail = clean(cert.get("name")), clean(cert.get("detail"))
            if name:
                lines.append(f"- {name}：{detail}" if detail else f"- {name}")
        return [Group(lines=lines)] if lines else []
    if key == "honors":
        lines = [f"- {item}" for item in _strs(content)]
        return [Group(lines=lines)] if lines else []
    return []


def _sections(snapshot: ResumeSnapshot):
    sections = []
    for module in snapshot.modules:
        if module.key == "basic_info":
            continue
        try:
            if module.key in EXPERIENCE_MODULES:
                groups = _experience_groups(module.content)
            elif module.key == "education":
                groups = _education_groups(module.content)
            else:
                groups = _profile_groups(module.key, module.content)
        except (KeyError, TypeError, AttributeError):
            continue  # 不认识的形状：跳过这个模块，不让导出失败
        if groups:
            sections.append((clean(module.title), groups))
    return sections


def _basic(snapshot: ResumeSnapshot) -> dict:
    for module in snapshot.modules:
        if module.key == "basic_info" and isinstance(module.content, dict):
            return module.content
    return {}


def _body(sections, markup: bool) -> List[str]:
    out: List[str] = []
    for title, groups in sections:
        out.append("")
        out.append(f"## {title}" if markup else line(title))
        if markup:
            out.append("")
        for index, group in enumerate(groups):
            if markup and index:
                out.append("")
            if group.heading is not None:
                heading = f"### {group.heading}" if markup else _lead(group.heading)
                if markup and group.tags:
                    heading += f"  <!-- tags: {' '.join(group.tags)} -->"
                out.append(heading)
            out.extend(group.lines)
    return out


def render_markup(snapshot: ResumeSnapshot) -> str:
    basic = _basic(snapshot)
    front = []
    if clean(basic.get("name")):
        front.append(f"name: {scalar(basic.get('name'))}")
    if clean(snapshot.jd.position):
        front.append(f"target: {scalar(snapshot.jd.position)}")
    contact = [f'{key}: {json.dumps(clean(basic.get(key)), ensure_ascii=False)}'
               for key in ("phone", "email") if clean(basic.get(key))]
    if contact:
        front.append("contact: { " + ", ".join(contact) + " }")
    lines = ["---", *front, "---", *_body(_sections(snapshot), markup=True)]
    return "\n".join(lines) + "\n"


def render_text(snapshot: ResumeSnapshot) -> str:
    """纯文本（ATS）：同样的内容和顺序，不带协议记号，不带标签。"""
    basic = _basic(snapshot)
    head = []
    if clean(basic.get("name")):
        head.append(line(basic.get("name")))
    if clean(snapshot.jd.position):
        head.append(f"目标岗位：{clean(snapshot.jd.position)}")
    if clean(basic.get("phone")):
        head.append(f"电话：{clean(basic.get('phone'))}")
    if clean(basic.get("email")):
        head.append(f"邮箱：{clean(basic.get('email'))}")
    text = "\n".join([*head, *_body(_sections(snapshot), markup=False)]).lstrip("\n")
    return text + "\n"


def render(snapshot: ResumeSnapshot, fmt: str) -> str:
    if fmt == "markup":
        return render_markup(snapshot)
    if fmt == "text":
        return render_text(snapshot)
    raise ValueError(f"unknown export format: {fmt}")
