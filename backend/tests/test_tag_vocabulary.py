"""标签词表：内置词表校验（任务 1.1）"""

import json

import pytest

from app.modules.tag_vocabulary.vocabulary import (
    BUILTIN_VOCABULARY_PATH,
    VocabularyError,
    load_vocabulary,
)


def _write(tmp_path, doc):
    path = tmp_path / "vocab.json"
    path.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    return path


def _doc(tags, domains=None):
    return {
        "version": 1,
        "domains": domains or [{"id": "tech", "name": "技术研发"}, {"id": "data", "name": "数据分析"}],
        "tags": tags,
    }


def test_builtin_vocabulary_loads_and_validates():
    vocab = load_vocabulary(BUILTIN_VOCABULARY_PATH)
    assert len(vocab.domains) == 11
    assert vocab.domain_name("tech") == "技术研发"
    assert any(t.name == "前端开发" and t.kind == "skill" for t in vocab.tags)


def test_builtin_every_tag_belongs_to_known_domain():
    vocab = load_vocabulary(BUILTIN_VOCABULARY_PATH)
    for tag in vocab.tags:
        assert tag.domain in vocab.domains, tag.name
        assert tag.kind in ("skill", "tool"), tag.name


def test_builtin_alias_points_to_one_standard_tag():
    vocab = load_vocabulary(BUILTIN_VOCABULARY_PATH)
    assert vocab.canonical("数据驱动") == "数据分析"
    assert vocab.canonical("编辑") == "内容编辑"
    assert vocab.canonical("投行") == "投行业务"


def test_valid_custom_document_loads(tmp_path):
    path = _write(tmp_path, _doc([{"name": "Python", "domain": "tech", "kind": "tool", "aliases": ["py"]}]))
    vocab = load_vocabulary(path)
    assert vocab.canonical("PY") == "Python"


def test_unknown_domain_of_tag_is_rejected(tmp_path):
    path = _write(tmp_path, _doc([{"name": "SQL", "domain": "nope", "kind": "tool", "aliases": []}]))
    with pytest.raises(VocabularyError, match="SQL"):
        load_vocabulary(path)


def test_duplicate_domain_id_is_rejected(tmp_path):
    doc = _doc([], domains=[{"id": "tech", "name": "a"}, {"id": "tech", "name": "b"}])
    with pytest.raises(VocabularyError, match="tech"):
        load_vocabulary(_write(tmp_path, doc))


def test_alias_pointing_to_two_standard_tags_is_rejected(tmp_path):
    path = _write(
        tmp_path,
        _doc(
            [
                {"name": "Python", "domain": "tech", "kind": "tool", "aliases": ["派森"]},
                {"name": "Java", "domain": "tech", "kind": "tool", "aliases": ["派森"]},
            ]
        ),
    )
    with pytest.raises(VocabularyError, match="派森"):
        load_vocabulary(path)


def test_standard_names_equal_ignoring_case_are_rejected(tmp_path):
    path = _write(
        tmp_path,
        _doc(
            [
                {"name": "Python", "domain": "tech", "kind": "tool", "aliases": []},
                {"name": "python", "domain": "tech", "kind": "tool", "aliases": []},
            ]
        ),
    )
    with pytest.raises(VocabularyError, match="python"):
        load_vocabulary(path)


def test_alias_equal_to_other_standard_name_is_rejected(tmp_path):
    path = _write(
        tmp_path,
        _doc(
            [
                {"name": "Python", "domain": "tech", "kind": "tool", "aliases": []},
                {"name": "Java", "domain": "tech", "kind": "tool", "aliases": ["  python "]},
            ]
        ),
    )
    with pytest.raises(VocabularyError, match="python"):
        load_vocabulary(path)


def test_unknown_kind_is_rejected(tmp_path):
    path = _write(tmp_path, _doc([{"name": "SQL", "domain": "tech", "kind": "job", "aliases": []}]))
    with pytest.raises(VocabularyError, match="SQL"):
        load_vocabulary(path)


def test_resolve_domain_for_standard_and_alias():
    from app.modules.tag_vocabulary.vocabulary import resolve_domain

    vocab = load_vocabulary(BUILTIN_VOCABULARY_PATH)
    assert resolve_domain("前端开发", vocab, {}) == "tech"
    assert resolve_domain("数据驱动", vocab, {}) == "data"


def test_resolve_domain_for_custom_tag():
    from app.modules.tag_vocabulary.vocabulary import resolve_domain

    vocab = load_vocabulary(BUILTIN_VOCABULARY_PATH)
    assert resolve_domain("内部工具", vocab, {"内部工具": "tech"}) == "tech"


def test_resolve_domain_unknown_returns_none():
    from app.modules.tag_vocabulary.vocabulary import resolve_domain

    vocab = load_vocabulary(BUILTIN_VOCABULARY_PATH)
    assert resolve_domain("区块链", vocab, {}) is None
