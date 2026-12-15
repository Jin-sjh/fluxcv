"""标签归一：把用户输入的标签映射到标准标签或自定义标签，其余为待归位。

纯函数：不读写文件。调用方传入词表和该用户的自定义标签（名称 -> 能力域）。
"""

from typing import Iterable, List, Mapping, Optional, Tuple

from app.modules.tag_vocabulary.vocabulary import Vocabulary, normalize_key


def canonicalize(text: str, vocab: Vocabulary, custom: Mapping[str, str]) -> Optional[str]:
    """依次匹配内置标准标签、内置别名、用户自定义标签；都不命中返回 None。"""
    standard = vocab.canonical(text)
    if standard is not None:
        return standard
    key = normalize_key(text)
    for name in custom:
        if normalize_key(name) == key:
            return name
    return None


def normalize_tags(
    tags: Iterable[str], vocab: Vocabulary, custom: Mapping[str, str]
) -> Tuple[List[str], List[str]]:
    """返回 (保留的标签, 待归位的原始标签)。

    保留的标签按出现顺序去重；待归位的原始标签去掉多余空白后按比较键去重。
    空白标签被丢弃。
    """
    kept: List[str] = []
    kept_keys = set()
    pending: List[str] = []
    pending_keys = set()
    for raw in tags:
        text = " ".join(str(raw).split())
        if not text:
            continue
        resolved = canonicalize(text, vocab, custom)
        if resolved is None:
            key = normalize_key(text)
            if key not in pending_keys:
                pending_keys.add(key)
                pending.append(text)
            continue
        key = normalize_key(resolved)
        if key not in kept_keys:
            kept_keys.add(key)
            kept.append(resolved)
    return kept, pending
