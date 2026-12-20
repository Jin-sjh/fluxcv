"""
简历源码格式（变更 resume-editor）：
- `snapshot_to_source`：快照 modules 与 JD 岗位 -> 源码文本
- `parse_source`：源码文本 -> 文档结构（容错，永不抛错）
- `source_to_text`：源码文本 -> 不带记号的纯文本

纯函数，只读快照，不读点库和档案。用户输入的字符串在输出前净化并转义，
保证源码结构不会被用户内容破坏或伪造（不可逆，只保证结构安全）。
"""

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

_LINE_BREAKS = re.compile(r"\r\n|[\r\n\v\f\x1c\x1d\x1e\x85\u2028\u2029]")
_TEXT_LINE_MARKERS = "#-+*>\\"
_KEY_RE = re.compile(r"[A-Za-z0-9_]+")
_SECTION_RE = re.compile(r"^::([A-Za-z0-9_]+)(?:\s+(.*))?$")
_BULLET_RE = re.compile(r"^( *)- (.*)$")
_DIRECTIVE_START_RE = re.compile(r"@\[([A-Za-z0-9_]+)\]\(")
_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")
_CODE_RE = re.compile(r"`([^`]+)`")
_HIGHLIGHT_RE = re.compile(r"==([^=]+)==")

DEFAULT_BASIC_LABELS: Dict[str, str] = {
    "name": "姓名",
    "phone": "电话",
    "email": "邮箱",
    "age": "年龄",
    "political_status": "政治面貌",
    "native_place": "籍贯",
    "target": "求职意向",
}

DEFAULT_MODULE_TITLES: Dict[str, str] = {
    "education": "教育经历",
    "internship_experience": "实习经历",
    "work_experience": "工作经历",
    "project_experience": "项目经历",
    "campus_experience": "校园经历",
    "research_experience": "研究经历",
    "other_experience": "其他经历",
    "skills": "专业技能",
    "honors": "荣誉奖项",
    "certificates": "证书与语言",
    "job_intention": "求职意向",
    "self_evaluation": "自我评价",
}

FIELD_LABELS: Dict[str, str] = {
    "school": "学校",
    "major": "专业",
    "degree": "学历",
    "time": "时间",
    "organization": "组织",
    "project": "项目",
    "role": "角色",
    "city": "城市",
    "logo": "Logo",
    "tags": "标签",
}


# ---------------------------------------------------------------- 净化与转义

def clean(value: Any) -> str:
    """换行折成一个空格并去首尾空白；`<!--`、`-->` 替换，不能冒充注释。"""
    if value is None:
        return ""
    text = _LINE_BREAKS.sub(" ", str(value)).strip()
    return text.replace("<!--", "&lt;!--").replace("-->", "--&gt;")


def escape_directive(text: str) -> str:
    """已净化的指令值：转义 `\\`、`(`、`)`。"""
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def escape_line(text: str) -> str:
    """已净化的独立行：行首若可能是源码记号就加一个反斜杠。"""
    if text.startswith(("@[", "::", "# ", "- ", "\\")):
        return "\\" + text
    return text


def _ensure_line(text: str, line_markers: str = _TEXT_LINE_MARKERS) -> str:
    return "\\" + text if text and text[0] in line_markers else text


def _strip_markup(text: str) -> str:
    text = _HIGHLIGHT_RE.sub(r"\1", text)
    text = _CODE_RE.sub(r"\1", text)
    return _BOLD_RE.sub(r"\1", text)


# ---------------------------------------------------------------- 解析结构

@dataclass
class BasicField:
    key: str
    label: str
    value: str


@dataclass
class EntryField:
    key: str
    value: str


@dataclass
class Block:
    kind: str  # "paragraph" | "bullet"
    level: int  # 1 或 2
    text: str


@dataclass
class Entry:
    fields: List[EntryField] = field(default_factory=list)
    blocks: List[Block] = field(default_factory=list)


@dataclass
class Section:
    key: str
    title: str
    entries: List[Entry] = field(default_factory=list)
    blocks: List[Block] = field(default_factory=list)


@dataclass
class Document:
    basic: List[BasicField] = field(default_factory=list)
    headline: str = ""
    summary: List[str] = field(default_factory=list)
    sections: List[Section] = field(default_factory=list)


def _parse_directives(line: str) -> Optional[List[Tuple[str, str]]]:
    """整行必须由若干 `@[key](值)` 组成，指令间以空白分隔；格式不对返回 None。"""
    pos, size, out = 0, len(line), []
    while pos < size:
        while pos < size and line[pos] == " ":
            pos += 1
        if pos >= size:
            break
        match = _DIRECTIVE_START_RE.match(line, pos)
        if not match:
            return None
        key, pos = match.group(1), match.end()
        buf: List[str] = []
        depth = 1
        while pos < size and depth > 0:
            ch = line[pos]
            if ch == "\\" and pos + 1 < size and line[pos + 1] in "()\\":
                buf.append(line[pos + 1])
                pos += 2
                continue
            if ch == "(":
                depth += 1
                buf.append(ch)
            elif ch == ")":
                depth -= 1
                if depth > 0:
                    buf.append(ch)
            else:
                buf.append(ch)
            pos += 1
        if depth != 0:
            return None
        out.append((key, "".join(buf)))
        if pos < size and line[pos] != " ":
            return None
    return out or None


def _split_basic(key: str, content: str) -> Tuple[str, str]:
    default = DEFAULT_BASIC_LABELS.get(key, key)
    for index, ch in enumerate(content):
        if ch in ":：":
            label = content[:index].strip()
            if label:
                return label, content[index + 1:].strip()
            break
    return default, content.strip()


def parse_source(content: str) -> Document:
    """按行解析源码；未闭合指令、格式错误的行都当作普通段落，永不抛错。"""
    doc = Document()
    section: Optional[Section] = None
    entry: Optional[Entry] = None

    def add_plain(text: str) -> None:
        if section is None:
            doc.summary.append(text.strip())
        else:
            block = Block("paragraph", 1, text.strip())
            (entry.blocks if entry is not None else section.blocks).append(block)

    lines = (content or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    for raw in lines:
        line = raw.rstrip()
        if not line.strip():
            continue
        if line.startswith("\\") and line[1:].startswith(("@[", "::", "# ", "- ", "\\")):
            add_plain(line[1:])
            continue
        if line.startswith("::"):
            match = _SECTION_RE.match(line)
            if match:
                key = match.group(1)
                title = (match.group(2) or "").strip() or DEFAULT_MODULE_TITLES.get(key, key)
                section, entry = Section(key=key, title=title), None
                doc.sections.append(section)
            else:
                add_plain(line)
            continue
        if section is None:
            if line.startswith("# "):
                text = line[2:].strip()
                if not doc.headline:
                    doc.headline = text
                else:
                    doc.summary.append(text)
                continue
            if line.startswith("@["):
                parsed = _parse_directives(line)
                if parsed is not None:
                    for key, value in parsed:
                        label, val = _split_basic(key, value)
                        doc.basic.append(BasicField(key, label, val))
                    continue
            doc.summary.append(line.strip())
            continue
        if line.startswith("@["):
            parsed = _parse_directives(line)
            if parsed is not None:
                entry = Entry(fields=[EntryField(key, value.strip()) for key, value in parsed])
                section.entries.append(entry)
                continue
        bullet = _BULLET_RE.match(line)
        if bullet:
            indent = len(bullet.group(1))
            block = Block("bullet", 2 if indent >= 2 else 1, bullet.group(2))
            (entry.blocks if entry is not None else section.blocks).append(block)
            continue
        add_plain(line)
    return doc


# ---------------------------------------------------------------- 快照 -> 源码

def _strs(value: Any) -> List[str]:
    return [clean(v) for v in value if clean(v)] if isinstance(value, list) else []


def _basic_info(snapshot: Any) -> Dict[str, Any]:
    for module in snapshot.modules:
        if module.key == "basic_info" and isinstance(module.content, dict):
            return module.content
    return {}


def _directive_line(parts: List[Tuple[str, str]]) -> Optional[str]:
    items = [f"@[{key}]({escape_directive(value)})" for key, value in parts if value]
    return " ".join(items) if items else None


def _experience_lines(content: Any) -> List[str]:
    lines: List[str] = []
    for item in content:
        project, points = item["project"], item["points"]
        org, name = clean(project.get("organization")), clean(project.get("name"))
        parts: List[Tuple[str, str]] = []
        if org:
            parts.append(("organization", org))
            if name and name != org:
                parts.append(("project", name))
        elif name:
            parts.append(("project", name))
        role, time = clean(project.get("role")), clean(project.get("time"))
        if role:
            parts.append(("role", role))
        if time:
            parts.append(("time", time))
        entry_lines = []
        directive = _directive_line(parts)
        if directive:
            entry_lines.append(directive)
        for point in points:
            text = clean(point.get("line"))
            if text:
                entry_lines.append(f"- {text}")
        if entry_lines:
            if lines:
                lines.append("")
            lines.extend(entry_lines)
    return lines


def _education_lines(content: Any) -> List[str]:
    lines: List[str] = []
    for item in content:
        parts = [(key, clean(item.get(key))) for key in ("school", "major", "degree", "time")]
        entry_lines = []
        directive = _directive_line(parts)
        if directive:
            entry_lines.append(directive)
        if clean(item.get("gpa")):
            entry_lines.append(f"- GPA：{clean(item.get('gpa'))}")
        if clean(item.get("ranking")):
            entry_lines.append(f"- 排名：{clean(item.get('ranking'))}")
        courses = _strs(item.get("courses"))
        if courses:
            entry_lines.append(f"- 主修课程：{'、'.join(courses)}")
        if entry_lines:
            if lines:
                lines.append("")
            lines.extend(entry_lines)
    return lines


def _profile_lines(key: str, content: Any) -> List[str]:
    if key == "job_intention":
        lines = []
        for label, name in (("意向岗位", "positions"), ("意向城市", "cities")):
            items = _strs(content.get(name))
            if items:
                lines.append(f"- {label}：{'、'.join(items)}")
        return lines
    if key == "self_evaluation":
        if not isinstance(content, str):
            return []
        text = clean(content)
        return [escape_line(text)] if text else []
    if key == "skills":
        return [f"- {item}" for item in _strs(content)]
    if key == "certificates":
        lines = []
        for cert in content:
            name, detail = clean(cert.get("name")), clean(cert.get("detail"))
            if name:
                lines.append(f"- {name}：{detail}" if detail else f"- {name}")
        return lines
    if key == "honors":
        return [f"- {item}" for item in _strs(content)]
    return []


from app.models.resume_structure import EXPERIENCE_MODULES  # noqa: E402


def _section_lines(module: Any) -> List[str]:
    key = module.key
    default = DEFAULT_MODULE_TITLES.get(key, "")
    title = clean(module.title)
    header = f"::{key} {title}" if title and title != default else f"::{key}"
    if key in EXPERIENCE_MODULES:
        body = _experience_lines(module.content)
    elif key == "education":
        body = _education_lines(module.content)
    else:
        body = _profile_lines(key, module.content)
    return [header, *body] if body else []


def snapshot_to_source(snapshot: Any) -> str:
    """由快照的 modules 与 JD 岗位生成源码；形状不符或未知模块跳过。"""
    blocks: List[List[str]] = []
    basic_lines = []
    basic = _basic_info(snapshot)
    for key, value in basic.items():
        if not isinstance(key, str) or not _KEY_RE.fullmatch(key):
            continue
        text = clean(value)
        if text:
            basic_lines.append(
                f"@[{key}]({DEFAULT_BASIC_LABELS.get(key, key)}: {escape_directive(text)})")
    if basic_lines:
        blocks.append(basic_lines)
    headline = clean(snapshot.jd.position)
    if headline:
        blocks.append([f"# {headline}"])
    for module in snapshot.modules:
        if module.key == "basic_info":
            continue
        try:
            lines = _section_lines(module)
        except (KeyError, TypeError, AttributeError):
            continue
        if lines:
            blocks.append(lines)
    body = "\n\n".join("\n".join(block) for block in blocks)
    return body + "\n" if body else "\n"


# ---------------------------------------------------------------- 源码 -> 纯文本

def _entry_heading(fields: List[EntryField]) -> str:
    values = {item.key: item.value for item in fields if item.value}
    if "school" in values:
        school, major, degree = values.get("school", ""), values.get("major", ""), values.get("degree", "")
        if major and degree:
            study = f"{major}（{degree}）"
        else:
            study = major or degree
        raw_tags = values.get("tags", "")
        tags = [tag.strip() for tag in re.split(r"[、,，/|;；]+", raw_tags) if tag.strip()]
        school_part = f"{school}[{'/'.join(tags)}]" if school and tags else school
        parts = [part for part in (school_part, study) if part]
        known = {"school", "major", "degree", "time", "logo", "tags"}
    elif "organization" in values or "project" in values:
        parts: List[str] = []
        for key in ("organization", "project", "role"):
            value = values.get(key, "")
            if value and value not in parts:
                parts.append(value)
        known = {"organization", "project", "role", "time", "logo"}
    else:
        parts = []
        known = set()
    for item in fields:
        if item.key not in known and item.key not in ("time", "logo") and item.value:
            parts.append(f"{FIELD_LABELS.get(item.key, item.key)}：{item.value}")
    time = values.get("time", "")
    body = " · ".join(parts)
    if time:
        return f"{body}｜{time}" if body else time
    return body


def _text_line(text: str) -> str:
    return _ensure_line(clean(_strip_markup(text)))


def _text_block(block: Block) -> str:
    text = clean(_strip_markup(block.text))
    if block.kind == "bullet":
        return ("  - " if block.level >= 2 else "- ") + text
    return _ensure_line(text)


def source_to_text(content: str) -> str:
    """逐行剥离源码记号得到纯文本；不产生 `#` 开头行、`---` 行与注释记法。"""
    doc = parse_source(content)
    blocks: List[List[str]] = []
    top = [_text_line(item.value if item.key == "name" else f"{item.label}：{item.value}")
           for item in doc.basic if item.value]
    if top:
        blocks.append(top)
    if doc.headline:
        blocks.append([_text_line(doc.headline)])
    if doc.summary:
        blocks.append([_text_line(paragraph) for paragraph in doc.summary])
    for section in doc.sections:
        lines = [_text_line(section.title)]
        lines.extend(_text_block(block) for block in section.blocks)
        for entry in section.entries:
            heading = _entry_heading(entry.fields)
            if heading:
                lines.append(_text_line(heading))
            lines.extend(_text_block(block) for block in entry.blocks)
        blocks.append(lines)
    body = "\n\n".join("\n".join(block) for block in blocks)
    return body + "\n" if body else "\n"
