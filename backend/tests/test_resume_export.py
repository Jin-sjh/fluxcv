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
    ("x --> y", "x --&gt; y"),
    ("a\x1cb\x1dc\x1ed", "a b c d"),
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
    ("#", None), ("   ", None), ("", None), ("a\nb", "#a-b"), ("# #a", "#a"), ("##x", "#x"),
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


# ---------------------------------------------------------------- 1.2 markup

from datetime import datetime, timezone  # noqa: E402

from app.models import ResumeModule, ResumeSnapshot  # noqa: E402

_NOW = datetime(2026, 12, 14, 10, 0, tzinfo=timezone.utc)

BASIC = {"name": "张明", "phone": "13800138001", "email": "zhangming@pku.edu.cn"}
POINT_1 = "负责用户行为数据的清洗和特征工程，处理日均千万级数据"
POINT_2 = "参与推荐系统算法优化项目"


def _project(name="阿里巴巴", organization="阿里巴巴", role="算法实习生", time="2023.06-2023.09", ptype="internship"):
    return {"id": "p-1", "name": name, "organization": organization, "role": role, "time": time, "type": ptype}


def _point(pid, text, tags=None, version=1, metric=None):
    return {"id": pid, "line": text, "tags": tags or [], "metric": metric, "version": version}


def _experience(project, points, key="internship_experience", title="实习经历"):
    return ResumeModule(key=key, title=title, content=[{"project": project, "points": points}])


def _snap(*modules, position="数据分析实习生", company="字节"):
    return ResumeSnapshot(
        id="r-1", title="t", status="draft", scenario="campus_recruit",
        jd={"company": company, "position": position, "text": "JD"},
        modules=list(modules), applied_to=None, created_at=_NOW, updated_at=_NOW)


def _basic(**overrides):
    return ResumeModule(key="basic_info", title="基本信息", content={**BASIC, **overrides})


def _education(**overrides):
    entry = {"school": "北京大学", "major": "计算机科学与技术", "degree": "硕士", "time": "2021.09-2024.06",
             "gpa": "3.9/4.0", "courses": [], "ranking": ""}
    entry.update(overrides)
    return ResumeModule(key="education", title="教育背景", content=[entry])


def _golden_snapshot():
    return _snap(
        _basic(), _education(),
        _experience(_project(), [_point("a", POINT_1, ["机器学习", "Python"]), _point("b", POINT_2, ["机器学习"])]),
        ResumeModule(key="skills", title="专业技能", content=["SQL", "Python"]),
    )


GOLDEN_MARKUP = f"""---
name: 张明
target: 数据分析实习生
contact: {{ phone: "13800138001", email: "zhangming@pku.edu.cn" }}
---

## 教育背景

### 北京大学 · 计算机科学与技术（硕士）｜2021.09-2024.06
- GPA：3.9/4.0

## 实习经历

### 阿里巴巴 · 算法实习生｜2023.06-2023.09  <!-- tags: #机器学习 #Python -->
- {POINT_1}
- {POINT_2}

## 专业技能

SQL、Python
"""


def test_markup_golden_text():
    assert r.render_markup(_golden_snapshot()) == GOLDEN_MARKUP


def test_markup_is_deterministic_and_ends_with_one_newline():
    snap = _golden_snapshot()
    a, b = r.render_markup(snap), r.render_markup(snap)
    assert a == b and a.endswith("\n") and not a.endswith("\n\n")


def _front(text):
    lines = text.split("\n")
    assert lines[0] == "---"
    return lines[1:lines.index("---", 1)]


def test_markup_front_matter_variants():
    assert _front(r.render_markup(_snap(_basic(email=""), position=""))) == ["name: 张明", 'contact: { phone: "13800138001" }']
    assert _front(r.render_markup(_snap(_basic(phone="", email="")))) == ["name: 张明", "target: 数据分析实习生"]
    # no basic info at all: the front matter is still there, with whatever is known
    text = r.render_markup(_snap(position="产品"))
    assert text.startswith("---\ntarget: 产品\n---\n")
    assert r.render_markup(_snap(position="")).startswith("---\n---")


def test_markup_front_matter_quotes_unsafe_values():
    text = r.render_markup(_snap(_basic(name='张: "明"', phone='1"3', email="a\\b")))
    assert _front(text)[0] == 'name: "张: \\"明\\""'
    assert _front(text)[2] == 'contact: { phone: "1\\"3", email: "a\\\\b" }'
    assert _front(r.render_markup(_snap(_basic(name="#hash"))))[0] == 'name: "#hash"'


def test_markup_modules_keep_snapshot_order_and_basic_info_is_not_a_section():
    text = r.render_markup(_golden_snapshot())
    assert [l for l in text.split("\n") if l.startswith("## ")] == ["## 教育背景", "## 实习经历", "## 专业技能"]
    assert "基本信息" not in text and text.count("张明") == 1 and "13800138001" in text and text.count("13800138001") == 1
    reordered = _snap(ResumeModule(key="skills", title="专业技能", content=["SQL"]), _education())
    assert [l for l in r.render_markup(reordered).split("\n") if l.startswith("## ")] == ["## 专业技能", "## 教育背景"]


@pytest.mark.parametrize("project,expected", [
    (_project(), "### 阿里巴巴 · 算法实习生｜2023.06-2023.09"),
    (_project(name="推荐项目", organization="字节", role="", time=""), "### 字节 · 推荐项目"),
    (_project(name="校园二手交易平台", organization="", role="产品负责人", time="2022"), "### 校园二手交易平台 · 产品负责人｜2022"),
    (_project(name="X", organization="", role="", time="2022"), "### X｜2022"),
])
def test_markup_project_headings(project, expected):
    text = r.render_markup(_snap(_experience(project, [_point("a", "做了事")])))
    assert expected in text.split("\n")


def test_markup_tags_deduplicated_in_first_seen_order_and_omitted_when_empty():
    with_tags = r.render_markup(_snap(_experience(_project(), [_point("a", "x", ["B", "A"]), _point("b", "y", ["A", "C"])])))
    assert "### 阿里巴巴 · 算法实习生｜2023.06-2023.09  <!-- tags: #B #A #C -->" in with_tags
    without = r.render_markup(_snap(_experience(_project(), [_point("a", "x"), _point("b", "y", [""])])))
    assert "<!--" not in without


def test_markup_points_are_listed_in_order_verbatim_and_metric_is_not_added():
    text = r.render_markup(_snap(_experience(_project(), [_point("b", "第二条", metric="GMV+30%"), _point("a", "第一条")])))
    bullets = [l for l in text.split("\n") if l.startswith("- ")]
    assert bullets == ["- 第二条", "- 第一条"] and "GMV" not in text


def test_markup_projects_keep_snapshot_order_and_are_separated_by_a_blank_line():
    module = ResumeModule(key="internship_experience", title="实习经历", content=[
        {"project": _project(name="乙", organization="", role=""), "points": [_point("a", "1")]},
        {"project": _project(name="甲", organization="", role=""), "points": [_point("b", "2")]}])
    text = r.render_markup(_snap(module))
    assert "### 乙｜2023.06-2023.09\n- 1\n\n### 甲｜2023.06-2023.09\n- 2\n" in text


def test_markup_education_variants():
    assert "- 排名：前 10%" in r.render_markup(_snap(_education(ranking="前 10%")))
    assert "- 主修课程：数据结构、操作系统" in r.render_markup(_snap(_education(courses=["数据结构", "操作系统"])))
    text = r.render_markup(_snap(_education(gpa=None, major="", time="")))
    assert "### 北京大学（硕士）" in text.split("\n") and "GPA" not in text and "排名" not in text


def test_markup_profile_modules():
    text = r.render_markup(_snap(
        ResumeModule(key="job_intention", title="求职意向", content={"positions": ["产品", "运营"], "cities": ["北京"]}),
        ResumeModule(key="self_evaluation", title="自我评价", content="热爱数据。"),
        ResumeModule(key="certificates", title="证书", content=[{"name": "英语六级", "detail": "580"}, {"name": "驾照", "detail": ""}]),
        ResumeModule(key="honors", title="荣誉", content=["国家奖学金", "ACM 银牌"]),
        ResumeModule(key="skills", title="技能", content=["SQL", " ", "Python"])))
    assert ("## 求职意向\n\n- 意向岗位：产品、运营\n- 意向城市：北京\n\n## 自我评价\n\n热爱数据。\n\n"
            "## 证书\n\n- 英语六级：580\n- 驾照\n\n## 荣誉\n\n- 国家奖学金\n- ACM 银牌\n\n## 技能\n\nSQL、Python\n") in text
    only_cities = r.render_markup(_snap(ResumeModule(key="job_intention", title="求职意向", content={"positions": [], "cities": ["北京"]})))
    assert "意向岗位" not in only_cities and "- 意向城市：北京" in only_cities


def test_markup_unknown_and_malformed_modules_are_skipped():
    text = r.render_markup(_snap(
        ResumeModule.model_construct(key="future_module", title="未来", content=["x"]),  # a key the model does not know yet
        ResumeModule(key="internship_experience", title="实习", content="not a list"),
        ResumeModule(key="education", title="教育", content=[None, 3]),
        ResumeModule(key="skills", title="技能", content=["SQL"])))
    assert "未来" not in text and "## 实习" not in text and "## 技能" in text


def test_markup_sanitises_user_text():
    forged = _experience(_project(role="<!-- tags: #x -->", time="2023｜2024"),
                         [_point("a", "第一行\n## 假标题\n- 假条目", ["x-->y"])])
    text = r.render_markup(_snap(forged, ResumeModule(key="self_evaluation", title="自我评价", content="---\n正文")))
    lines = text.split("\n")
    assert [l for l in lines if l.startswith("#")] == ["## 实习经历", '### 阿里巴巴 · &lt;!-- tags: #x --&gt;｜2023|2024  <!-- tags: #x->y -->', "## 自我评价"]
    assert "- 第一行 ## 假标题 - 假条目" in lines and "\\--- 正文" in lines
    heading = next(l for l in lines if l.startswith("### "))
    assert heading.count("｜") == 1 and heading.count("<!--") == 1


def test_markup_roundtrips_to_the_same_structure():
    """A tiny line parser (test-only) recovers sections, projects and points from the markup."""
    text = r.render_markup(_golden_snapshot())
    sections, current = [], None
    for ln in text.split("\n")[text.split("\n").index("---", 1) + 1:]:
        if ln.startswith("## "):
            current = {"title": ln[3:], "items": []}
            sections.append(current)
        elif ln.startswith("### "):
            current["items"].append({"heading": ln[4:].split("  <!--")[0], "bullets": []})
        elif ln.startswith("- ") and current["items"]:
            current["items"][-1]["bullets"].append(ln[2:])
    assert [s["title"] for s in sections] == ["教育背景", "实习经历", "专业技能"]
    assert sections[1]["items"] == [{"heading": "阿里巴巴 · 算法实习生｜2023.06-2023.09", "bullets": [POINT_1, POINT_2]}]


# ---------------------------------------------------------------- 1.3 plain text

GOLDEN_TEXT = f"""张明
目标岗位：数据分析实习生
电话：13800138001
邮箱：zhangming@pku.edu.cn

教育背景
北京大学 · 计算机科学与技术（硕士）｜2021.09-2024.06
- GPA：3.9/4.0

实习经历
阿里巴巴 · 算法实习生｜2023.06-2023.09
- {POINT_1}
- {POINT_2}

专业技能
SQL、Python
"""


def test_text_golden():
    assert r.render_text(_golden_snapshot()) == GOLDEN_TEXT


def test_text_has_no_markup_symbols_or_tags():
    text = r.render_text(_golden_snapshot())
    assert "<!--" not in text and "-->" not in text and "#" not in text and "---" not in text
    assert not any(l.startswith("#") for l in text.split("\n"))


def test_text_header_lines_are_skipped_when_empty_and_first_line_is_never_blank():
    text = r.render_text(_snap(_basic(email=""), position=""))
    assert text.split("\n")[:2] == ["张明", "电话：13800138001"]
    no_name = r.render_text(_snap(_education(), position="产品"))
    assert no_name.split("\n")[0] == "目标岗位：产品"
    nothing = r.render_text(_snap(_education(), position=""))
    assert nothing.split("\n")[0] == "教育背景"
    assert r.render_text(_snap(position="")) == "\n"


def _order(text, markup):
    """Titles, project/education headings and bullets of a rendering, in order, stripped of markers."""
    out = []
    for ln in text.split("\n"):
        if markup:
            if ln.startswith("### "):
                out.append(ln[4:].split("  <!--")[0])
            elif ln.startswith("## "):
                out.append(ln[3:])
            elif ln.startswith("- "):
                out.append(ln)
    return out


def test_text_and_markup_have_the_same_content_in_the_same_order():
    snap = _snap(
        _basic(), _education(courses=["数据结构"]),
        ResumeModule(key="job_intention", title="求职意向", content={"positions": ["产品"], "cities": ["北京"]}),
        _experience(_project(), [_point("a", "一", ["x"]), _point("b", "二")]),
        ResumeModule(key="honors", title="荣誉", content=["奖"]),
    )
    markup_order = _order(r.render_markup(snap), markup=True)
    text_lines = [l for l in r.render_text(snap).split("\n")[4:] if l]
    assert text_lines == markup_order


def test_text_sanitises_user_text_too():
    snap = _snap(_experience(_project(role="a<!--b"), [_point("a", "第一行\n## 假标题", ["t"])]),
                 ResumeModule(key="self_evaluation", title="自我评价", content="---\n正文"))
    text = r.render_text(snap)
    assert "- 第一行 ## 假标题" in text.split("\n") and "\\--- 正文" in text.split("\n")
    assert not any(l.startswith("#") for l in text.split("\n")) and "#t" not in text and "<!--" not in text


def test_render_dispatches_on_format():
    snap = _golden_snapshot()
    assert r.render(snap, "markup") == r.render_markup(snap)
    assert r.render(snap, "text") == r.render_text(snap)
    with pytest.raises(ValueError):
        r.render(snap, "pdf")


def test_text_is_deterministic_and_ends_with_one_newline():
    snap = _golden_snapshot()
    a = r.render_text(snap)
    assert a == r.render_text(snap) and a.endswith("\n") and not a.endswith("\n\n")


# ---------------------------------------------------------------- 2.1 HTTP

from test_resume_snapshot import _PROJECTS, _digest, _request, _uid, _user  # noqa: E402


def _saved(client, **overrides):
    uid = _uid()
    made = _user(client, uid, _PROJECTS)
    body = _request(made, [(0, [0, 1]), (2, [1])], scenario="campus_recruit", **overrides).model_dump(mode="json", exclude_none=True)
    resp = client.post(f"/api/resumes/{uid}", json=body)
    assert resp.status_code == 201, resp.text
    return uid, made, resp.json()


def _export(client, uid, rid, fmt):
    return client.get(f"/api/resumes/{uid}/{rid}/export", params={"format": fmt} if fmt else {})


def test_http_exports_both_formats(client):
    uid, made, snap = _saved(client)
    for fmt in ("markup", "text"):
        resp = _export(client, uid, snap["id"], fmt)
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert set(body) == {"resume_id", "format", "content"}
        assert (body["resume_id"], body["format"]) == (snap["id"], fmt)
        expected = r.render(ResumeSnapshot(**snap), fmt)
        assert body["content"] == expected and expected
    markup = _export(client, uid, snap["id"], "markup").json()["content"]
    assert markup.startswith("---\nname: 张三\ntarget: 产品实习生\n---\n") and "## 实习经历" in markup
    assert "清洗数据" in markup and "搭建看板" in markup and "写论文" in markup and "写周报" not in markup


def test_http_every_status_can_be_exported(client):
    uid, made, snap = _saved(client)
    base = f"/api/resumes/{uid}/{snap['id']}"
    assert _export(client, uid, snap["id"], "markup").status_code == 200
    assert client.post(f"{base}/submit").status_code == 200
    assert _export(client, uid, snap["id"], "text").status_code == 200
    assert client.post(f"{base}/archive").status_code == 200
    assert _export(client, uid, snap["id"], "markup").status_code == 200


def test_http_errors(client):
    uid, made, snap = _saved(client)
    assert _export(client, uid, snap["id"], None).status_code == 422
    assert _export(client, uid, snap["id"], "pdf").status_code == 422
    gone = _export(client, uid, "nope", "markup")
    assert gone.status_code == 404 and gone.json()["code"] == "RESUME_NOT_FOUND"
    bad = _export(client, "bad.id", "x", "markup")
    assert bad.status_code == 400 and bad.json()["code"] == "INVALID_USER_ID"
    other = _export(client, _uid(), snap["id"], "markup")
    assert other.status_code == 404


def test_http_export_writes_nothing(client):
    uid, made, snap = _saved(client)
    before = _digest()
    for fmt in ("markup", "text"):
        _export(client, uid, snap["id"], fmt)
    assert _digest() == before
    assert client.get(f"/api/resumes/{uid}/{snap['id']}").json()["updated_at"] == snap["updated_at"]


def test_http_export_is_frozen_against_library_and_profile_changes(client):
    uid, made, snap = _saved(client)
    first = _export(client, uid, snap["id"], "markup").json()["content"]
    assert client.patch(f"/api/points/{uid}/{made[0]['points'][0]}", json={"line": "改过的原文"}).status_code == 200
    assert client.post(f"/api/points/{uid}/{made[0]['points'][1]}/status", json={"action": "archive"}).status_code == 200
    assert client.post(f"/api/profile/{uid}", json={"user_id": uid, "basic_info": {"name": "李四"}}).status_code == 200
    assert _export(client, uid, snap["id"], "markup").json()["content"] == first


def test_http_export_does_not_read_library_or_profile(client, monkeypatch):
    from app import database
    from app.modules.resume_snapshot import service as snapshot_service

    uid, made, snap = _saved(client)

    def boom(*args, **kwargs):
        raise AssertionError("export must only read the snapshot file")

    monkeypatch.setattr(database.Database, "load_point_library", staticmethod(boom))
    monkeypatch.setattr(database.Database, "get_profile", staticmethod(boom))
    monkeypatch.setattr(snapshot_service, "build_structure", boom)
    assert _export(client, uid, snap["id"], "markup").status_code == 200


def test_http_existing_snapshot_routes_still_work(client):
    uid, made, snap = _saved(client)
    assert client.get(f"/api/resumes/{uid}/{snap['id']}").json()["id"] == snap["id"]
    assert [x["id"] for x in client.get(f"/api/resumes/{uid}").json()] == [snap["id"]]
    assert "/api/resumes/{user_id}/{resume_id}/export" in client.get("/openapi.json").json()["paths"]


def test_text_never_has_marker_lines_even_when_user_text_looks_like_markers():
    snap = _snap(
        _basic(name="# a"),
        _experience(_project(name="---", organization="", role="", time=""), [_point("a", "x")], title="# x\n---"),
        ResumeModule(key="education", title="- 教育", content=[{"school": "#学校", "major": "", "degree": "", "time": ""}]),
        _experience(_project(name="x", organization="", role="a -->", time=""), [_point("b", "y")], key="work_experience", title="工作"),
        position="---")
    text = r.render_text(snap)
    lines = text.split("\n")
    assert not any(l.startswith("#") or l == "---" or l.startswith("--") for l in lines)
    assert "-->" not in text and "<!--" not in text
    assert lines[0] == "\\# a" and "目标岗位：---" in lines
    assert "\\# x ---" in lines
    assert "\\#学校" in lines and "\\- 教育" in lines
    # bullets that are really bullets still start with "- "
    assert "- x" in lines and "- y" in lines


def test_markup_headings_keep_their_prefix_and_do_not_need_escaping():
    snap = _snap(_experience(_project(name="# 假", organization="", role="", time=""), [_point("a", "x")]))
    assert "### # 假" in r.render_markup(snap).split("\n")
