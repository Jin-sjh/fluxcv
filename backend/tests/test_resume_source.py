"""
简历源码：快照 -> 源码、源码 -> 纯文本、解析与净化转义（变更 resume-editor）。

纯函数测试，不写文件、不访问 LLM。
"""

from datetime import datetime, timezone

from app.models import ResumeModule, ResumeSnapshot
from app.modules.resume_export import source as s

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


GOLDEN_SOURCE = f"""@[name](姓名: 张明)
@[phone](电话: 13800138001)
@[email](邮箱: zhangming@pku.edu.cn)

# 数据分析实习生

::education 教育背景
@[school](北京大学) @[major](计算机科学与技术) @[degree](硕士) @[time](2021.09-2024.06)
- GPA：3.9/4.0

::internship_experience
@[organization](阿里巴巴) @[role](算法实习生) @[time](2023.06-2023.09)
- {POINT_1}
- {POINT_2}

::skills
- SQL
- Python
"""

GOLDEN_TEXT = f"""张明
电话：13800138001
邮箱：zhangming@pku.edu.cn

数据分析实习生

教育背景
北京大学 · 计算机科学与技术（硕士）｜2021.09-2024.06
- GPA：3.9/4.0

实习经历
阿里巴巴 · 算法实习生｜2023.06-2023.09
- {POINT_1}
- {POINT_2}

专业技能
- SQL
- Python
"""


# ---------------------------------------------------------------- 1. 生成

def test_source_golden_text():
    assert s.snapshot_to_source(_golden_snapshot()) == GOLDEN_SOURCE


def test_source_is_deterministic_and_ends_with_one_newline():
    snap = _golden_snapshot()
    a, b = s.snapshot_to_source(snap), s.snapshot_to_source(snap)
    assert a == b and a.endswith("\n") and not a.endswith("\n\n")


def test_source_empty_snapshot_is_a_single_newline():
    assert s.snapshot_to_source(_snap(position="")) == "\n"


def test_source_basic_info_default_labels_and_missing_fields():
    src = s.snapshot_to_source(_snap(_basic(phone="", email=""), position=""))
    assert src == "@[name](姓名: 张明)\n"
    custom = s.snapshot_to_source(_snap(
        ResumeModule(key="basic_info", title="基本信息", content={"name": "张明", "age": "23", "wechat": "zm01"}),
        position=""))
    assert custom.split("\n")[:3] == ["@[name](姓名: 张明)", "@[age](年龄: 23)", "@[wechat](wechat: zm01)"]


def test_source_module_titles_omit_defaults_and_keep_custom():
    snap = _snap(
        _education(),
        _experience(_project(), [_point("a", "做了事")], title="实习经历"),
        ResumeModule(key="skills", title="专业技能", content=["SQL"]),
        position="")
    headings = [l for l in s.snapshot_to_source(snap).split("\n") if l.startswith("::")]
    assert headings == ["::education 教育背景", "::internship_experience", "::skills"]


def test_source_keeps_module_order_and_skips_unknown_or_malformed():
    snap = _snap(
        ResumeModule.model_construct(key="future_module", title="未来", content=["x"]),
        ResumeModule(key="internship_experience", title="实习", content="not a list"),
        ResumeModule(key="education", title="教育", content=[None, 3]),
        ResumeModule(key="skills", title="专业技能", content=["SQL"]),
        position="")
    src = s.snapshot_to_source(snap)
    assert "未来" not in src and "::internship_experience" not in src and "::education" not in src
    assert "::skills\n- SQL\n" in src


def test_source_experience_fields_and_points():
    same = s.snapshot_to_source(_snap(_experience(_project(), [_point("a", "第一条", metric="GMV+30%")]), position=""))
    assert "@[organization](阿里巴巴) @[role](算法实习生) @[time](2023.06-2023.09)\n- 第一条\n" in same
    assert "GMV" not in same and "#机器学习" not in same

    different = s.snapshot_to_source(_snap(
        _experience(_project(name="推荐项目", organization="字节", role="", time=""), [_point("a", "x")]), position=""))
    assert "@[organization](字节) @[project](推荐项目)\n" in different

    no_org = s.snapshot_to_source(_snap(
        _experience(_project(name="X", organization="", role="", time=""), [_point("a", "x")]), position=""))
    assert "@[project](X)\n" in no_org

    no_fields = s.snapshot_to_source(_snap(
        _experience(_project(name="", organization="", role="", time=""), [_point("a", "x")]), position=""))
    assert "::internship_experience\n- x\n" in no_fields


def test_source_projects_keep_order_and_separate_with_blank_line():
    module = ResumeModule(key="internship_experience", title="实习经历", content=[
        {"project": _project(name="乙", organization="", role="", time=""), "points": [_point("a", "1")]},
        {"project": _project(name="甲", organization="", role="", time=""), "points": [_point("b", "2")]}])
    text = s.snapshot_to_source(_snap(module, position=""))
    assert "::internship_experience\n@[project](乙)\n- 1\n\n@[project](甲)\n- 2\n" in text


def test_source_education_variants():
    assert "- 排名：前 10%" in s.snapshot_to_source(_snap(_education(ranking="前 10%"), position=""))
    assert "- 主修课程：数据结构、操作系统" in s.snapshot_to_source(
        _snap(_education(courses=["数据结构", "操作系统"]), position=""))
    text = s.snapshot_to_source(_snap(_education(gpa=None, major="", time=""), position=""))
    assert "@[school](北京大学) @[degree](硕士)\n" in text and "GPA" not in text and "排名" not in text


def test_source_profile_modules():
    text = s.snapshot_to_source(_snap(
        ResumeModule(key="job_intention", title="求职意向", content={"positions": ["产品", "运营"], "cities": ["北京"]}),
        ResumeModule(key="self_evaluation", title="自我评价", content="热爱数据。"),
        ResumeModule(key="certificates", title="证书与语言", content=[{"name": "英语六级", "detail": "580"}, {"name": "驾照", "detail": ""}]),
        ResumeModule(key="honors", title="荣誉奖项", content=["国家奖学金", "ACM 银牌"]),
        ResumeModule(key="skills", title="专业技能", content=["SQL", " ", "Python"]),
        position=""))
    assert ("::job_intention\n- 意向岗位：产品、运营\n- 意向城市：北京\n\n"
            "::self_evaluation\n热爱数据。\n\n"
            "::certificates\n- 英语六级：580\n- 驾照\n\n"
            "::honors\n- 国家奖学金\n- ACM 银牌\n\n"
            "::skills\n- SQL\n- Python\n") in text
    only_cities = s.snapshot_to_source(_snap(
        ResumeModule(key="job_intention", title="求职意向", content={"positions": [], "cities": ["北京"]}), position=""))
    assert "意向岗位" not in only_cities and "- 意向城市：北京" in only_cities


def test_source_sanitises_user_text_and_escapes_markers():
    forged = _experience(
        _project(name="---", organization="", role="a<!--b-->c", time=""),
        [_point("a", "第一行\n## 假标题\n- 假条目")])
    src = s.snapshot_to_source(_snap(forged, position=""))
    lines = src.split("\n")
    assert any("a&lt;!--b--&gt;c" in l for l in lines)
    assert "- 第一行 ## 假标题 - 假条目" in lines
    # user text cannot forge new directive/heading lines
    assert not any(l.startswith("## ") for l in lines)
    assert any(l.startswith("@[project](---)") for l in lines)


def test_source_escapes_directive_values_and_leading_markers():
    snap = _snap(
        _basic(name="张(明)\\李"),
        ResumeModule(key="self_evaluation", title="自我评价", content="---\n正文"),
        position="")
    src = s.snapshot_to_source(snap)
    assert "@[name](姓名: 张\\(明\\)\\\\李)" in src.split("\n")
    assert "--- 正文" in src.split("\n")
    escaped = s.snapshot_to_source(_snap(
        ResumeModule(key="self_evaluation", title="自我评价", content="@[x](y)"), position=""))
    assert escaped.split("\n") == ["::self_evaluation", "\\@[x](y)", ""]
    escaped_section = s.snapshot_to_source(_snap(
        ResumeModule(key="self_evaluation", title="自我评价", content="::模块"), position=""))
    assert escaped_section.split("\n") == ["::self_evaluation", "\\::模块", ""]
    parsed = s.parse_source("::self_evaluation\n\\::模块\n")
    assert [b.text for b in parsed.sections[0].blocks] == ["::模块"]
    assert parsed.sections[0].entries == []


def test_source_skips_profile_modules_with_unexpected_shapes():
    snap = _snap(
        ResumeModule(key="self_evaluation", title="自我评价", content={"x": "y"}),
        position="")
    assert s.snapshot_to_source(snap) == "\n"


# ---------------------------------------------------------------- 2. 解析

def test_parse_basic_headline_and_summary():
    doc = s.parse_source("@[name](姓名: 张明)\n@[phone](13800138001)\n# 算法工程师\n热爱数据\n\n第二段\n")
    assert [(f.key, f.label, f.value) for f in doc.basic] == [
        ("name", "姓名", "张明"), ("phone", "电话", "13800138001")]
    assert doc.headline == "算法工程师"
    assert doc.summary == ["热爱数据", "第二段"]


def test_parse_sections_entries_and_blocks():
    doc = s.parse_source(
        "::education 教育背景\n"
        "@[school](北京大学) @[time](2021.09-2024.06)\n"
        "- GPA：3.9/4.0\n"
        "  - 子项\n"
        "补充说明\n\n"
        "::future\n"
        "- 直接要点\n")
    assert [(x.key, x.title) for x in doc.sections] == [("education", "教育背景"), ("future", "future")]
    education, future = doc.sections
    assert len(education.entries) == 1
    entry = education.entries[0]
    assert [(f.key, f.value) for f in entry.fields] == [("school", "北京大学"), ("time", "2021.09-2024.06")]
    assert [(b.kind, b.level, b.text) for b in entry.blocks] == [
        ("bullet", 1, "GPA：3.9/4.0"), ("bullet", 2, "子项"), ("paragraph", 1, "补充说明")]
    assert future.entries == []
    assert [(b.kind, b.level, b.text) for b in future.blocks] == [("bullet", 1, "直接要点")]


def test_parse_nested_parens_escapes_and_tolerant_lines():
    doc = s.parse_source(
        "@[email](a(b)c)\n"
        "@[name](张\\(明\\))\n"
        "\\@[x](y)\n"
        "@[unclosed\n"
        "::\n")
    assert [(f.key, f.value) for f in doc.basic] == [("email", "a(b)c"), ("name", "张(明)")]
    assert doc.summary == ["@[x](y)", "@[unclosed", "::"]


def test_parse_escaped_markers_inside_section_are_plain_paragraphs():
    doc = s.parse_source("::skills\n\\- 不是要点\n\\::不是模块\n\\# 不是标题\n")
    section = doc.sections[0]
    assert section.entries == []
    assert [b.text for b in section.blocks] == ["- 不是要点", "::不是模块", "# 不是标题"]


def test_parse_directive_with_escaped_backslash_roundtrips():
    src = s.snapshot_to_source(_snap(_basic(name="张(明)\\李"), position=""))
    doc = s.parse_source(src)
    assert doc.basic[0].value == "张(明)\\李"


# ---------------------------------------------------------------- 3. 纯文本剥离

def test_text_golden_from_source_and_snapshot():
    assert s.source_to_text(GOLDEN_SOURCE) == GOLDEN_TEXT
    assert s.source_to_text(s.snapshot_to_source(_golden_snapshot())) == GOLDEN_TEXT


def test_text_empty_source_is_single_newline():
    assert s.source_to_text("") == "\n"
    assert s.source_to_text("   \n\n") == "\n"


def test_text_strips_bold_and_keeps_bullet_levels():
    text = s.source_to_text("::skills\n- 提升 **15%** 效率\n  - 子项 **粗体**\n- 未配对 **文字\n")
    lines = text.split("\n")
    assert lines[0] == "专业技能"
    assert "- 提升 15% 效率" in lines and "  - 子项 粗体" in lines and "- 未配对 **文字" in lines


def test_text_strips_inline_code_and_highlight_and_entry_logo():
    text = s.source_to_text(
        "::internship_experience\n"
        "@[organization](字节跳动) @[logo](https://example.com/logo.png) @[role](算法实习生)\n"
        "- 使用 `relay run` 执行，线上 CTR 提升 ==25%+==，未配对 `文字 与 ==符号\n")
    lines = text.split("\n")
    assert "字节跳动 · 算法实习生" in lines
    assert "- 使用 relay run 执行，线上 CTR 提升 25%+，未配对 `文字 与 ==符号" in lines
    assert not any("Logo" in line or "example.com" in line for line in lines)


def test_text_entry_heading_rules_for_education_experience_and_generic():
    src = (
        "::education\n"
        "@[school](北京大学) @[major](计算机科学与技术) @[degree](硕士) @[time](2021.09-2024.06)\n"
        "::internship_experience\n"
        "@[organization](字节) @[project](字节) @[role](实习生) @[time](2023)\n"
        "::other\n"
        "@[foo](bar) @[city](北京)\n")
    text = s.source_to_text(src)
    assert "北京大学 · 计算机科学与技术（硕士）｜2021.09-2024.06" in text.split("\n")
    assert "字节 · 实习生｜2023" in text.split("\n")
    assert "foo：bar · 城市：北京" in text.split("\n")


def test_text_entry_heading_includes_school_tags_and_hides_tags_label():
    src = (
        "::education\n"
        "@[school](北京大学) @[tags](985、211、双一流、QS Top 50) @[major](计算机科学与技术) "
        "@[degree](硕士) @[time](2021.09-2024.06)\n")
    lines = s.source_to_text(src).split("\n")
    assert "北京大学[985/211/双一流/QS Top 50] · 计算机科学与技术（硕士）｜2021.09-2024.06" in lines
    assert not any("标签：" in line for line in lines)


def test_text_entry_school_tags_absent_or_without_school_keeps_old_heading():
    without_tags = s.source_to_text(
        "::education\n@[school](北京大学) @[major](计算机科学与技术) @[degree](硕士)\n")
    assert "北京大学 · 计算机科学与技术（硕士）" in without_tags.split("\n")
    tags_without_school = s.source_to_text("::education\n@[tags](985、211)\n")
    assert "标签：985、211" in tags_without_school.split("\n")


def test_text_entry_without_school_or_organization_does_not_duplicate_time():
    src = (
        "::other\n"
        "@[role](算法实习生) @[time](2023)\n"
        "::education\n"
        "@[major](计算机科学与技术) @[degree](硕士) @[time](2021.09-2024.06)\n")
    lines = s.source_to_text(src).split("\n")
    assert "角色：算法实习生｜2023" in lines
    assert "专业：计算机科学与技术 · 学历：硕士｜2021.09-2024.06" in lines
    assert not any("时间：2023" in line or "时间：2021.09-2024.06" in line for line in lines)


def test_text_escapes_all_marker_prefixes():
    text = s.source_to_text("+ 加号\n* 星号\n> 引用\n\\ 反斜线\n- 顶层横线\n")
    assert text.split("\n") == [
        "\\+ 加号", "\\* 星号", "\\> 引用", "\\\\ 反斜线", "\\- 顶层横线", ""]


def test_text_never_has_marker_lines_even_when_user_text_looks_like_markers():
    snap = _snap(
        _basic(name="# a"),
        _experience(_project(name="---", organization="", role="", time=""), [_point("a", "x")], title="# x\n---"),
        ResumeModule(key="education", title="- 教育", content=[{"school": "#学校", "major": "", "degree": "", "time": ""}]),
        _experience(_project(name="x", organization="", role="a -->", time=""), [_point("b", "y")],
                    key="work_experience", title="工作"),
        ResumeModule(key="self_evaluation", title="自我评价", content="---\n正文"),
        position="---")
    text = s.source_to_text(s.snapshot_to_source(snap))
    lines = text.split("\n")
    assert not any(l.startswith("#") or l == "---" for l in lines)
    assert "-->" not in text and "<!--" not in text
    assert lines[0] == "\\# a" and "\\---" in lines
    assert "\\# x ---" in lines and "\\#学校" in lines and "\\- 教育" in lines
    assert "- x" in lines and "- y" in lines
    assert "\\--- 正文" in lines
