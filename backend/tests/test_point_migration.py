"""
Migration of old STAR experiences into the point library, change experience-point-library, checkpoint CP3.
"""

import pytest

from app.models import Experience, StarExperience
from app.modules.point_library.migration import split_experience


def _exp(**kw):
    star = kw.pop("star", None)
    return Experience(id=kw.pop("id", "exp_0"), star=StarExperience(**star) if star else None, **kw)


# ---------------------------------------------------------------- 3.1 split

def test_split_spec_scenario():
    exp = _exp(
        company="某科技",
        raw_input="某科技\n主要工作：\n1. 清洗用户数据\n2. 优化召回模型",
        star={"result": "召回率提升15%"},
    )
    project, lines, tags = split_experience(exp)
    assert project.name == "某科技"
    assert lines == ["召回率提升15%", "清洗用户数据", "优化召回模型"]


@pytest.mark.parametrize("raw, expected", [
    ("1. 甲", "甲"),
    ("1、乙", "乙"),
    ("(1) 丙", "丙"),
    ("（2）丁", "丁"),
    ("- 戊", "戊"),
    ("* 己", "己"),
    ("• 庚", "庚"),
    ("1.5 倍提效", "1.5 倍提效"),
])
def test_split_strips_list_markers(raw, expected):
    _, lines, _ = split_experience(_exp(company="X公司", raw_input=f"项目说明\n{raw}"))
    assert lines[-1] == expected


def test_split_drops_headings_and_blank_lines():
    exp = _exp(company="X公司", raw_input="标题行\n\n主要工作:\n职责：\n  负责排班  \n")
    _, lines, _ = split_experience(exp)
    assert lines == ["标题行", "负责排班"]


def test_split_skips_title_line_matching_company_or_role():
    by_role = _exp(company="某公司", role="产品实习生", raw_input="产品实习生\n写需求文档")
    assert split_experience(by_role)[1] == ["写需求文档"]
    contains = _exp(company="某公司", raw_input="某公司 · 产品\n写需求文档")
    assert split_experience(contains)[1] == ["写需求文档"]
    later_line = _exp(company="某公司", raw_input="写周报\n某公司")
    assert split_experience(later_line)[1] == ["写周报", "某公司"]


def test_split_keeps_short_real_lines():
    exp = _exp(company="某实验室", raw_input="发表SCI论文1篇")
    assert split_experience(exp)[1] == ["发表SCI论文1篇"]


def test_split_dedupes_ignoring_whitespace_and_markers():
    exp = _exp(
        company="X公司",
        raw_input="1. 清洗 用户数据\n2. 召回率提升 15%",
        star={"action": "清洗用户数据", "result": "召回率提升15%"},
    )
    assert split_experience(exp)[1] == ["清洗用户数据", "召回率提升15%"]


def test_split_falls_back_to_description():
    exp = _exp(company="X公司", raw_input="X公司\n主要工作：", description="  负责校园活动  ")
    assert split_experience(exp)[1] == ["负责校园活动"]
    assert split_experience(_exp(company="X公司"))[1] == []


def test_split_project_fields_and_tags():
    exp = _exp(company="", role="", type="internship", time="2023.06-2023.09",
               tags=["SQL", "Python"], star={"tags": ["Python", "A/B Test"]})
    project, _, tags = split_experience(exp)
    assert (project.name, project.type, project.time) == ("未命名项目", "internship", "2023.06-2023.09")
    assert tags == ["SQL", "Python", "A/B Test"]
    assert split_experience(_exp(role="助教", type=""))[0].name == "助教"
    assert split_experience(_exp(role="助教", type=""))[0].type == "other"
