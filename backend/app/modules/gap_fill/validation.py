"""
LLM 输出的校验：丢弃并告警，不修补。

- 追问：只取合格的前 3 个，不足 2 个算无效输出（502）；
- 补点草稿：行和标签整理后，草稿里出现的数字必须来自用户自己的话，否则丢弃；
  一条坏草稿只丢这一条，不让整个响应失败；
- 防编造只检查阿拉伯数字，不检查中文数字，也检查不了非数字的编造（已知限制，见 spec）。
"""

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Iterable, List, Optional, Set, Tuple

from app.exceptions import ResumeSelectionException
from app.models import GapWarning
from app.modules.point_library.service import line_key

MIN_QUESTIONS = 2
MAX_QUESTIONS = 3
QUESTION_MAX_CHARS = 200
FOLLOW_UP_MAX_CHARS = 300
MAX_DRAFTS = 3
LINE_MAX_CHARS = 200
MAX_TAGS = 5
TAG_MAX_CHARS = 20
WARNING_MAX_CHARS = 200
MAX_WARNINGS = 10

_LINE_BREAKS = re.compile(r"[\r\n\v\f\x1c\x1d\x1e\x85  ]+")
_THOUSANDS = re.compile(r"(?<=\d),(?=\d{3}(?!\d))", re.ASCII)
_NUMBER = re.compile(r"\d+(?:\.\d+)?", re.ASCII)


@dataclass
class Draft:
    line: str
    tags: List[str] = field(default_factory=list)


def invalid_output() -> ResumeSelectionException:
    """LLM 的输出不能用；和 resume_selection.llm 的 invalid_output 错误体一致，但不回显 LLM 的内容"""
    return ResumeSelectionException(
        message="The LLM call failed (invalid_output)",
        code="LLM_FAILED", status_code=502, details={"reason": "invalid_output"},
    )


def _fold(value: str) -> str:
    """换行和制表符折成空格，其余控制字符（如 NUL）直接去掉，再去首尾空白"""
    value = _LINE_BREAKS.sub(" ", value).replace("\t", " ")
    return "".join(c for c in value if unicodedata.category(c) != "Cc").strip()


def _warn(code: str, message: str) -> GapWarning:
    return GapWarning(code=code, message=message[:WARNING_MAX_CHARS])


# ---------------------------------------------------------------- questions and follow-up

def clean_questions(raw: Iterable[Any]) -> List[str]:
    out: List[str] = []
    for item in raw:
        if not isinstance(item, str):
            continue
        text = _fold(item)
        if not text or len(text) > QUESTION_MAX_CHARS or text in out:
            continue
        out.append(text)
    if len(out) < MIN_QUESTIONS:
        raise invalid_output()
    return out[:MAX_QUESTIONS]


def clean_follow_up(raw: Any) -> str:
    if not isinstance(raw, str):
        raise invalid_output()
    text = _fold(raw)
    if not text or len(text) > FOLLOW_UP_MAX_CHARS:
        raise invalid_output()
    return text


# ---------------------------------------------------------------- numbers must come from the user

def _canonical(number: str) -> str:
    """去前导零；小数去末尾的零（1.50 等于 1.5，1.0 等于 1）"""
    whole, _, fraction = number.partition(".")
    whole = whole.lstrip("0") or "0"
    fraction = fraction.rstrip("0")
    return f"{whole}.{fraction}" if fraction else whole


def _raw_numbers(text: str) -> List[str]:
    text = unicodedata.normalize("NFKC", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Cf")  # 零宽字符不能把数字隔开或藏起来
    text = _THOUSANDS.sub("", text)
    return _NUMBER.findall(text)


def _numbers(text: str) -> List[str]:
    return [_canonical(n) for n in _raw_numbers(text)]


def _is_date_like(number: str) -> bool:
    """2024.06 这样的年.月写法：整数部分 4 位、小数部分 1 到 2 位"""
    whole, _, fraction = number.partition(".")
    return len(whole) == 4 and 1 <= len(fraction) <= 2 and fraction.isdigit() and whole.isdigit()


def _has_foreign_digit(text: str) -> bool:
    """NFKC 之后仍不是 ASCII 的十进制数字（如阿拉伯-印度数字）：无法核对，当作不合格"""
    return any(unicodedata.category(c) == "Nd" and not c.isascii()
               for c in unicodedata.normalize("NFKC", text))


def _source_numbers(user_texts: Iterable[str]) -> Set[str]:
    source: Set[str] = set()
    for text in user_texts:
        for raw in _raw_numbers(text):
            source.add(_canonical(raw))
            if _is_date_like(raw):  # 年.月的写法两段各自也算（2024.10 的月是 10）；普通小数（12.5）的小数部分不算
                whole, _, fraction = raw.partition(".")
                source.add(_canonical(whole))
                source.add(_canonical(fraction))
    return source


def digits_grounded(text: str, user_texts: Iterable[str]) -> bool:
    """text 里的每个数字串都出现在用户自己的文字里；不含数字的文字总是通过"""
    if _has_foreign_digit(text):
        return False
    numbers = _numbers(text)
    return not numbers or set(numbers) <= _source_numbers(user_texts)


# ---------------------------------------------------------------- drafts

def _clean_tags(raw: Any, source: Set[str]) -> List[str]:
    if not isinstance(raw, list):
        return []
    tags: List[str] = []
    for item in raw:
        if not isinstance(item, str):
            continue
        tag = _fold(item)
        if not tag or len(tag) > TAG_MAX_CHARS or tag in tags:
            continue
        if _has_foreign_digit(tag) or not set(_numbers(tag)) <= source:
            continue
        tags.append(tag)
    return tags[:MAX_TAGS]


def clean_drafts(raw: Iterable[Any], user_texts: List[str]) -> Tuple[List[Draft], List[GapWarning]]:
    """返回 (保留的草稿, 告警)。最多保留 MAX_DRAFTS 条。"""
    source = _source_numbers(user_texts)
    kept: List[Draft] = []
    warnings: List[GapWarning] = []
    seen: Set[str] = set()
    for index, item in enumerate(raw, start=1):
        label = f"第 {index} 条草稿"
        if not isinstance(item, dict):
            warnings.append(_warn("MALFORMED_DRAFT", f"{label}不是对象，已丢弃"))
            continue
        line = item.get("line")
        if not isinstance(line, str):
            warnings.append(_warn("MALFORMED_DRAFT", f"{label}没有文字内容，已丢弃"))
            continue
        line = _fold(line)
        if not line:
            warnings.append(_warn("EMPTY_LINE", f"{label}是空的，已丢弃"))
            continue
        if len(line) > LINE_MAX_CHARS:
            warnings.append(_warn("LINE_TOO_LONG", f"{label}超过 {LINE_MAX_CHARS} 字，已丢弃"))
            continue
        if not digits_grounded(line, user_texts):
            warnings.append(_warn("UNGROUNDED_NUMBER", f"{label}里有你没说过的数字，已丢弃"))
            continue
        key = line_key(line)
        if key in seen:
            warnings.append(_warn("DUPLICATE_LINE", f"{label}与前面的草稿重复，已丢弃"))
            continue
        seen.add(key)
        kept.append(Draft(line=line, tags=_clean_tags(item.get("tags"), source)))
    if len(warnings) > MAX_WARNINGS:
        extra = len(warnings) - MAX_WARNINGS
        warnings = warnings[:MAX_WARNINGS] + [_warn("MORE_WARNINGS", f"还有 {extra} 条告警没有列出")]
    if len(kept) > MAX_DRAFTS:
        warnings.append(_warn("TOO_MANY_DRAFTS", f"草稿多于 {MAX_DRAFTS} 条，只保留前 {MAX_DRAFTS} 条"))
        kept = kept[:MAX_DRAFTS]
    return kept, warnings
