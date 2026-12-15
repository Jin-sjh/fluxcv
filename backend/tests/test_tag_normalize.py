"""标签归一（任务 1.2）"""

from app.modules.tag_vocabulary.normalize import canonicalize, normalize_tags
from app.modules.tag_vocabulary.vocabulary import load_vocabulary

VOCAB = load_vocabulary()


def test_alias_resolves_to_standard_tag():
    assert canonicalize("数据驱动", VOCAB, {}) == "数据分析"
    assert canonicalize("数据分析", VOCAB, {}) == "数据分析"


def test_case_and_whitespace_variants_map_to_standard():
    assert canonicalize("  python  ", VOCAB, {}) == "Python"
    assert canonicalize("ai  coding工具", VOCAB, {}) == "AI Coding工具"
    assert canonicalize("NODE.JS", VOCAB, {}) == "Node.js"


def test_custom_tag_keeps_its_own_name():
    assert canonicalize("内部工具", VOCAB, {"内部工具": "tech"}) == "内部工具"
    assert canonicalize("内部   工具", VOCAB, {"内部 工具": "tech"}) == "内部 工具"


def test_unknown_tag_returns_none():
    assert canonicalize("区块链", VOCAB, {}) is None


def test_normalize_keeps_standard_and_collects_pending():
    kept, pending = normalize_tags(["数据分析", "区块链", "Python"], VOCAB, {})
    assert kept == ["数据分析", "Python"]
    assert pending == ["区块链"]


def test_normalize_dedupes_kept_in_original_order():
    kept, pending = normalize_tags(["Python", "数据驱动", "python", "数据分析"], VOCAB, {})
    assert kept == ["Python", "数据分析"]
    assert pending == []


def test_normalize_drops_empty_and_blank():
    kept, pending = normalize_tags(["", "   ", "Python"], VOCAB, {})
    assert kept == ["Python"]
    assert pending == []


def test_normalize_dedupes_pending_by_key():
    kept, pending = normalize_tags(["区块链", " 区块链 ", "区块  链"], VOCAB, {})
    assert kept == []
    assert pending == ["区块链", "区块 链"]


def test_normalize_uses_custom_tags():
    kept, pending = normalize_tags(["内部工具", "区块链"], VOCAB, {"内部工具": "tech"})
    assert kept == ["内部工具"]
    assert pending == ["区块链"]


def test_normalize_does_not_mutate_inputs():
    tags = ["数据分析", "区块链"]
    custom = {"内部工具": "tech"}
    normalize_tags(tags, VOCAB, custom)
    assert tags == ["数据分析", "区块链"]
    assert custom == {"内部工具": "tech"}
