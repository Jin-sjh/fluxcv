"""内置标签词表：加载、校验、别名解析与能力域查询。

词表是随代码发布的产品数据（不是用户数据）。应用启动时加载并校验，结构错误直接报错，
服务不启动。归一的比较键见 `normalize_key`：去首尾空白、折叠内部空白、大小写不敏感。
"""

import json
from functools import lru_cache
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional, Tuple

BUILTIN_VOCABULARY_PATH = Path(__file__).with_name("vocabulary.json")
TAG_KINDS = ("skill", "tool")


class VocabularyError(Exception):
    """词表结构错误。消息包含出错的标签名或 id，便于定位。"""


def normalize_key(text: str) -> str:
    """归一比较键：去首尾空白、折叠内部空白、大小写不敏感。"""
    return " ".join(str(text).split()).casefold()


@dataclass(frozen=True)
class Tag:
    name: str
    domain: str
    kind: str
    aliases: Tuple[str, ...]


@dataclass(frozen=True)
class Vocabulary:
    version: int
    domains: Dict[str, str]
    tags: Tuple[Tag, ...]
    _index: Dict[str, Tuple[Tag, str]]  # 比较键 -> (所属标准标签, 命中的文字)

    def domain_name(self, domain_id: str) -> Optional[str]:
        return self.domains.get(domain_id)

    def find(self, text: str) -> Optional[Tag]:
        """按标准标签或别名找到标准标签对象；未命中返回 None。"""
        hit = self._index.get(normalize_key(text))
        return hit[0] if hit else None

    def canonical(self, text: str) -> Optional[str]:
        """别名或标准标签 → 标准标签名；未命中返回 None。"""
        tag = self.find(text)
        return tag.name if tag else None

    def domain_of(self, text: str) -> Optional[str]:
        tag = self.find(text)
        return tag.domain if tag else None


def _fail(message: str) -> VocabularyError:
    return VocabularyError(message)


def _build(doc: dict) -> Vocabulary:
    if not isinstance(doc, dict):
        raise _fail("词表顶层必须是对象")
    version = doc.get("version")
    if not isinstance(version, int):
        raise _fail("词表缺少整数 version")

    domains: Dict[str, str] = {}
    for item in doc.get("domains") or []:
        domain_id = str(item.get("id", "")).strip()
        name = str(item.get("name", "")).strip()
        if not domain_id or not name:
            raise _fail(f"能力域缺少 id 或名称: {item!r}")
        if domain_id in domains:
            raise _fail(f"能力域 id 重复: {domain_id}")
        domains[domain_id] = name

    tags = []
    index: Dict[str, Tuple[Tag, str]] = {}
    owners: Dict[str, int] = {}  # 比较键 -> 定义它的条目序号（同名的两条定义也算重复）
    for position, item in enumerate(doc.get("tags") or []):
        name = str(item.get("name", "")).strip()
        if not name:
            raise _fail(f"标签缺少名称: {item!r}")
        domain = item.get("domain")
        if domain not in domains:
            raise _fail(f"标签 {name} 所属的能力域不存在: {domain}")
        kind = item.get("kind")
        if kind not in TAG_KINDS:
            raise _fail(f"标签 {name} 的类型必须是 skill 或 tool: {kind}")
        aliases = tuple(str(a).strip() for a in (item.get("aliases") or []))
        tag = Tag(name=name, domain=domain, kind=kind, aliases=aliases)
        tags.append(tag)
        for text in (name, *aliases):
            if not text:
                raise _fail(f"标签 {name} 含有空别名")
            key = normalize_key(text)
            owner = owners.get(key)
            if owner is not None and owner != position:
                raise _fail(f"{text!r} 被定义了两次（{index[key][0].name} 与 {name}）")
            owners[key] = position
            index[key] = (tag, text)

    return Vocabulary(version=version, domains=domains, tags=tuple(tags), _index=index)


def load_vocabulary(path: Path = BUILTIN_VOCABULARY_PATH) -> Vocabulary:
    """读取并校验词表文件。任何结构错误都抛出 VocabularyError。"""
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise _fail(f"词表无法读取: {exc}") from exc
    return _build(doc)


def validate_vocabulary_at_startup() -> None:
    """启动时调用：内置词表有结构错误时直接抛出 VocabularyError，服务不启动。"""
    get_vocabulary()


def resolve_domain(text: str, vocab: Vocabulary, custom: Dict[str, str]) -> Optional[str]:
    """标签 → 所属能力域 id。标准标签和别名取词表中的能力域，自定义标签取创建时指定的能力域，未知返回 None。"""
    domain = vocab.domain_of(text)
    if domain is not None:
        return domain
    key = normalize_key(text)
    for name, custom_domain in custom.items():
        if normalize_key(name) == key:
            return custom_domain
    return None


@lru_cache(maxsize=1)
def get_vocabulary() -> Vocabulary:
    """应用内共享的内置词表（首次使用时加载并校验）。"""
    return load_vocabulary(BUILTIN_VOCABULARY_PATH)
