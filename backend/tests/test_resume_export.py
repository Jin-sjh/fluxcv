"""
Resume export (markup text and plain text), change resume-markup.

The renderer is a pure function over a ResumeSnapshot, so most tests build snapshots in code.
No test reaches an LLM; all data goes into the temporary DATA_DIR set up by conftest.py.
"""

import pytest
from pydantic import ValidationError

from app.models.resume_export import ResumeExport
from app.modules.resume_export import render as r

# ---------------------------------------------------------------- 1.1 sanitising


@pytest.mark.parametrize("raw,expected", [
    ("a\nb", "a b"),
    ("a\r\nb", "a b"),
    ("a\rb", "a b"),
    ("a\x0bb\x0cc\x85d e f", "a b c d e f"),
    ("  padded \n ", "padded"),
    ("x <!-- y", "x &lt;!-- y"),
    ("a｜b", "a|b"),
    ("", ""),
])
def test_clean_folds_newlines_and_neutralises_markers(raw, expected):
    assert r.clean(raw) == expected


def test_clean_accepts_non_strings():
    assert r.clean(None) == ""
    assert r.clean(3) == "3"


@pytest.mark.parametrize("raw,expected", [
    ("---", "\\---"), ("# h", "\\# h"), ("- x", "\\- x"), ("+ x", "\\+ x"), ("* x", "\\* x"),
    ("> q", "\\> q"), ("\\x", "\\\\x"), ("plain", "plain"), ("a - b", "a - b"), ("a # b", "a # b"),
    ("", ""),
])
def test_line_escapes_only_a_leading_marker(raw, expected):
    assert r.line(raw) == expected


def test_line_cleans_before_escaping():
    assert r.line("---\n正文") == "\\--- 正文"
    assert r.line("第一行\n## 假标题") == "第一行 ## 假标题"


@pytest.mark.parametrize("raw,expected", [
    ("机器学习", "#机器学习"), ("#a  b", "#a-b"), ("x-->y", "#x->y"), ("a----b", "#a-b"),
    ("#", None), ("   ", None), ("", None), ("a\nb", "#a-b"),
])
def test_tag_normalises_or_drops(raw, expected):
    assert r.tag(raw) == expected


def test_tags_are_deduplicated_in_first_seen_order():
    assert r.tags(["机器学习", "Python", "#机器学习", "x-->y", "x->y", ""]) == ["#机器学习", "#Python", "#x->y"]


@pytest.mark.parametrize("raw,expected", [
    ("张明", "张明"), ("Zhang Ming", "Zhang Ming"), ("数据分析实习生", "数据分析实习生"),
    ("A.B (C)", "A.B (C)"), ("产品（运营）", "产品（运营）"),
    ("a: b", '"a: b"'), ('say "hi"', '"say \\"hi\\""'), ("#tag", '"#tag"'), ("trailing ", "trailing"),
    ("-lead", '"-lead"'), ("back\\slash", '"back\\\\slash"'), ("{x}", '"{x}"'),
])
def test_scalar_is_bare_only_when_safe(raw, expected):
    assert r.scalar(raw) == expected


def test_scalar_quotes_empty_input_but_callers_skip_empty_values():
    assert r.scalar("") == '""'


def test_export_model():
    ok = ResumeExport(resume_id="r-1", format="markup", content="x")
    assert ok.model_dump() == {"resume_id": "r-1", "format": "markup", "content": "x"}
    assert ResumeExport(resume_id="r-1", format="text", content="").format == "text"
    with pytest.raises(ValidationError):
        ResumeExport(resume_id="r-1", format="pdf", content="x")
