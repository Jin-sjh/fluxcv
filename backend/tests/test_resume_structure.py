"""
Scenario templates and resume structure, change resume-structure (tasks 2.1-2.6).
"""

import json

import pytest

from app.modules.resume_structure.templates import TemplateConfigError, load_templates

TYPES = ["internship", "work", "project", "campus", "research", "other"]


# ---------------------------------------------------------------- 2.1 templates

def _order(tpl):
    return [m.key for m in tpl.modules]


def test_template_repo_config_matches_design():
    templates = load_templates()
    assert list(templates) == ["internship", "campus_recruit", "social_recruit"]
    for tpl in templates.values():
        assert sorted(tpl.type_mapping) == sorted(TYPES)

    intern = templates["internship"]
    assert _order(intern) == ["basic_info", "job_intention", "education", "internship_experience",
                              "project_experience", "campus_experience", "other_experience",
                              "skills", "certificates", "honors", "self_evaluation"]
    assert intern.type_mapping["work"] == "internship_experience"
    assert intern.type_mapping["research"] == "project_experience"
    assert intern.education_detail.courses and intern.education_detail.ranking
    assert intern.guidance["internship_experience"].entries == "1-3"
    assert intern.guidance["internship_experience"].bullets == "3-4"

    campus = templates["campus_recruit"]
    assert _order(campus) == ["basic_info", "job_intention", "education", "internship_experience",
                              "project_experience", "campus_experience", "other_experience",
                              "honors", "skills", "certificates", "self_evaluation"]
    assert campus.guidance["internship_experience"].entries == "2-4"
    assert campus.guidance["internship_experience"].bullets == "3-5"

    social = templates["social_recruit"]
    assert _order(social) == ["basic_info", "job_intention", "self_evaluation", "work_experience",
                              "project_experience", "education", "skills", "certificates", "honors"]
    assert {t: social.type_mapping[t] for t in TYPES} == {
        "internship": "work_experience", "work": "work_experience", "project": "project_experience",
        "research": "project_experience", "campus": None, "other": None}
    assert not social.education_detail.courses and not social.education_detail.ranking
    titles = {m.key: m.title for m in social.modules}
    assert titles["self_evaluation"] == "职业概述" and titles["work_experience"] == "工作经历"


def _valid_config():
    return [{
        "key": "internship",
        "name": "实习",
        "modules": [{"key": "basic_info", "title": "基本信息"},
                    {"key": "internship_experience", "title": "实习经历"}],
        "type_mapping": {t: ("internship_experience" if t == "internship" else None) for t in TYPES},
        "education_detail": {"courses": True, "ranking": True},
        "guidance": {"internship_experience": {"entries": "1-3", "bullets": "3-4", "focus": "产出"}},
    }]


def _write(tmp_path, config):
    path = tmp_path / "scenarios.json"
    path.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
    return path


def test_template_temp_config_loads(tmp_path):
    assert list(load_templates(_write(tmp_path, _valid_config()))) == ["internship"]


@pytest.mark.parametrize("breakage,needle", [
    (lambda c: c[0]["type_mapping"].pop("research"), "research"),
    (lambda c: c[0]["type_mapping"].update(campus="campus_experience"), "campus_experience"),
    (lambda c: c[0]["modules"].append({"key": "hobbies", "title": "爱好"}), "hobbies"),
    (lambda c: c[0]["modules"].append({"key": "basic_info", "title": "又一个"}), "basic_info"),
])
def test_template_invalid_config_fails(tmp_path, breakage, needle):
    config = _valid_config()
    breakage(config)
    with pytest.raises(TemplateConfigError) as err:
        load_templates(_write(tmp_path, config))
    assert needle in str(err.value)


# ---------------------------------------------------------------- 2.2 GET /api/scenarios

def test_scenarios_api_lists_three(client):
    resp = client.get("/api/scenarios")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert [s["key"] for s in body] == ["internship", "campus_recruit", "social_recruit"]
    for scenario in body:
        assert sorted(scenario["type_mapping"]) == sorted(TYPES)
        assert scenario["modules"] and scenario["name"]
        assert set(scenario["education_detail"]) == {"courses", "ranking"}


def test_scenarios_api_social_mapping(client):
    social = {s["key"]: s for s in client.get("/api/scenarios").json()}["social_recruit"]
    assert social["type_mapping"]["internship"] == social["type_mapping"]["work"] == "work_experience"
    assert social["type_mapping"]["campus"] is None and social["type_mapping"]["other"] is None
    assert social["guidance"]["work_experience"] == {"entries": "2-4", "bullets": "3-5",
                                                     "focus": "业务结果、职责范围、量化指标"}


# ---------------------------------------------------------------- 2.3 timeline

from app.modules.resume_structure.timeline import parse_period, sort_by_time  # noqa: E402

LATEST = (9999, 13)


@pytest.mark.parametrize("text,expected", [
    ("2023.06-2023.09", ((2023, 6), (2023, 9))),
    ("2023.6-2023.9", ((2023, 6), (2023, 9))),
    ("2023/06 - 2023/09", ((2023, 6), (2023, 9))),
    ("2023年6月-2023年9月", ((2023, 6), (2023, 9))),
    ("2021.07-至今", ((2021, 7), LATEST)),
    ("2021.07 - 现在", ((2021, 7), LATEST)),
    ("2022.03-目前", ((2022, 3), LATEST)),
    ("2022.03-今", ((2022, 3), LATEST)),
    ("2023.05", ((2023, 5), (2023, 5))),
    ("2023", ((2023, 0), (2023, 0))),
    ("2019-2023", ((2019, 0), (2023, 0))),
    ("大二暑假", None),
    ("", None),
])
def test_timeline_parse(text, expected):
    assert parse_period(text) == expected


def _sorted(times):
    return sort_by_time(times, lambda t: t)


def test_timeline_spec_until_now_first():
    assert _sorted(["2022.09-2023.06", "2023.06-至今", "2023.6-2023.9"]) == \
        ["2023.06-至今", "2023.6-2023.9", "2022.09-2023.06"]


def test_timeline_unparsable_last_and_stable():
    assert _sorted(["大二暑假", "2021.07-2021.09", "某段时间", "2020.01-2020.03"]) == \
        ["2021.07-2021.09", "2020.01-2020.03", "大二暑假", "某段时间"]


def test_timeline_year_only_after_months_of_same_year():
    assert _sorted(["2023", "2023.03-2023.05"]) == ["2023.03-2023.05", "2023"]


def test_timeline_same_end_later_start_first():
    assert _sorted(["2022.01-2023.06", "2023.01-2023.06"]) == ["2023.01-2023.06", "2022.01-2023.06"]


def test_timeline_equal_keys_keep_order():
    assert sort_by_time([("a", "2023.01"), ("b", "2023.01")], lambda x: x[1]) == [("a", "2023.01"), ("b", "2023.01")]
