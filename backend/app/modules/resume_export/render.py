"""
简历快照 -> 协议文本 / 纯文本（纯函数，只读快照，不读点库和档案）。

用户写的字符串在输出前一律先净化：保证协议结构不会被用户内容破坏或伪造。
净化是不可逆的（目的是结构安全，不是字节还原）。
"""

import json
import re
from typing import Any, List, Optional

_LINE_BREAKS = re.compile(r"\r\n|[\r\n\v\f\x85  ]")
_LINE_START_MARKERS = "#-+*>\\"
_SCALAR_EXTRA = set(" .·()（）/+-_")


def clean(value: Any) -> str:
    """换行折成一个空格并去首尾空白；`<!--` 不能冒充注释；全角 `｜` 是标题里的时间分隔符，内容里的换成半角。"""
    if value is None:
        return ""
    text = _LINE_BREAKS.sub(" ", str(value)).strip()
    return text.replace("<!--", "&lt;!--").replace("｜", "|")


def line(value: Any) -> str:
    """单独成行的文字：先净化，行首若是协议记号就加一个反斜杠。"""
    text = clean(value)
    return "\\" + text if text and text[0] in _LINE_START_MARKERS else text


def tag(value: Any) -> Optional[str]:
    """标签：去开头 `#`，空白折成 `-`，`--` 压成 `-`（`-->` 因此不会提前结束注释），为空返回 None。"""
    text = re.sub(r"\s+", "-", clean(value).lstrip("#").strip())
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
