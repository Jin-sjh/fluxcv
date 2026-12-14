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
                              "project_experience", "education", "skills", "certificates", "honors",
                              "other_experience"]
    assert {t: social.type_mapping[t] for t in TYPES} == {
        "internship": "work_experience", "work": "work_experience", "project": "project_experience",
        "research": "project_experience", "campus": None, "other": "other_experience"}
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
    assert social["type_mapping"]["campus"] is None
    assert social["type_mapping"]["other"] == "other_experience"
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


# ---------------------------------------------------------------- 2.5 assemble

from datetime import datetime, timezone  # noqa: E402

from app.models import ExperiencePoint, Project, UserProfile  # noqa: E402
from app.modules.resume_structure.service import assemble  # noqa: E402
from app.modules.resume_structure.templates import get_templates  # noqa: E402

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _proj(pid, type_, time="", name=None):
    return Project(id=pid, name=name or pid, type=type_, time=time, created_at=NOW, updated_at=NOW)


def _pt(pid, project_id, status="confirmed", line=None):
    return ExperiencePoint(id=pid, project_id=project_id, line=line or pid, status=status,
                           source="human", version=1, updated_by="human", created_at=NOW, updated_at=NOW)


FULL_PROFILE = UserProfile.model_validate({
    "user_id": "u",
    "basic_info": {"name": "张三", "phone": "138", "email": ""},
    "job_intention": {"positions": ["产品经理"], "cities": []},
    "education": [{"school": "某大学", "major": "计算机", "courses": ["数据结构"], "ranking": "前 10%"}],
    "skills": ["SQL"],
    "certificates": [{"name": "英语六级", "detail": "620"}],
    "honors": ["奖学金"],
    "self_evaluation": "热爱产品",
})


def _run(scenario, profile=FULL_PROFILE, projects=(), points=()):
    modules, hints = assemble(profile, list(projects), list(points), get_templates()[scenario])
    return {m.key: m for m in modules}, [m.key for m in modules], hints


def test_assemble_order_follows_template_and_drops_empty():
    profile = UserProfile.model_validate({"user_id": "u", "basic_info": {"name": "张三"},
                                          "education": [{"school": "某大学"}], "skills": ["  "]})
    modules, order, _ = _run("campus_recruit", profile)
    assert order == ["basic_info", "education"]


def test_assemble_full_profile_order_campus():
    projects = [_proj("i1", "internship", "2023.06-2023.09"), _proj("c1", "campus", "2022.09-2023.06")]
    points = [_pt("p1", "i1"), _pt("p2", "c1")]
    _, order, _ = _run("campus_recruit", projects=projects, points=points)
    assert order == ["basic_info", "job_intention", "education", "internship_experience",
                     "campus_experience", "honors", "skills", "certificates", "self_evaluation"]


def test_assemble_social_education_and_overview():
    modules, order, _ = _run("social_recruit")
    assert order.index("self_evaluation") == 2
    assert modules["self_evaluation"].title == "职业概述"
    entry = modules["education"].content[0]
    assert "courses" not in entry and "ranking" not in entry
    campus_entry = _run("campus_recruit")[0]["education"].content[0]
    assert campus_entry["courses"] == ["数据结构"] and campus_entry["ranking"] == "前 10%"


def test_assemble_social_maps_internship_and_hides_campus():
    projects = [_proj("i1", "internship"), _proj("c1", "campus")]
    points = [_pt("p1", "i1"), _pt("p2", "c1")]
    modules, order, _ = _run("social_recruit", projects=projects, points=points)
    assert modules["work_experience"].title == "工作经历"
    assert [e["project"]["id"] for e in modules["work_experience"].content] == ["i1"]
    assert "campus_experience" not in order and "other_experience" not in order


def test_assemble_point_status_filter_and_empty_projects():
    projects = [_proj("i1", "internship", "2023.01"), _proj("i2", "internship", "2022.01")]
    points = [_pt(f"p_{s}", "i1", s) for s in ("confirmed", "locked", "draft", "suggested", "archived")]
    points += [_pt("q1", "i2", "draft"), _pt("q2", "i2", "suggested")]
    modules, _, _ = _run("internship", projects=projects, points=points)
    content = modules["internship_experience"].content
    assert [e["project"]["id"] for e in content] == ["i1"]
    assert [p["id"] for p in content[0]["points"]] == ["p_confirmed", "p_locked"]


def test_assemble_module_dropped_when_no_usable_points():
    modules, order, hints = _run("internship", projects=[_proj("i1", "internship")],
                                 points=[_pt("p1", "i1", "draft")])
    assert "internship_experience" not in order
    assert "POINT_LIBRARY_EMPTY" not in hints


def test_assemble_hint_when_no_projects():
    _, order, hints = _run("internship")
    assert hints == ["POINT_LIBRARY_EMPTY"]
    assert not any(k.endswith("_experience") for k in order)


def test_assemble_experience_sorted_by_time():
    projects = [_proj("old", "internship", "2022.09-2023.06"), _proj("now", "internship", "2023.06-至今"),
                _proj("mid", "work", "2023.6-2023.9"), _proj("none", "internship", "大二暑假")]
    points = [_pt(f"p_{p.id}", p.id) for p in projects]
    modules, _, _ = _run("internship", projects=projects, points=points)
    assert [e["project"]["id"] for e in modules["internship_experience"].content] == ["now", "mid", "old", "none"]


# ---------------------------------------------------------------- 2.6 GET /api/resume-structure/{user_id}

import hashlib  # noqa: E402
import uuid  # noqa: E402

from app.config import settings  # noqa: E402

RS = "/api/resume-structure"


def _new_uid():
    return f"u_{uuid.uuid4().hex[:12]}"


def _setup_user(client, uid, default_scenario=None):
    profile = {"user_id": uid, "basic_info": {"name": "张三", "phone": "", "email": ""},
               "education": [{"school": "某大学"}], "experiences": [], "honors": [], "skills": []}
    if default_scenario:
        profile["default_scenario"] = default_scenario
    assert client.post(f"/api/profile/{uid}", json=profile).status_code == 200
    project = client.post(f"/api/points/{uid}/projects",
                          json={"name": "某公司", "type": "internship", "time": "2023.06-2023.09"}).json()
    assert client.post(f"/api/points/{uid}", json={"project_id": project["id"], "line": "做了一件事"}).status_code == 200
    return project


def _error_code(resp, status):
    assert resp.status_code == status, resp.text
    return resp.json().get("code")


def test_structure_api_uses_default_scenario(client):
    uid = _new_uid()
    _setup_user(client, uid, default_scenario="internship")
    resp = client.get(f"{RS}/{uid}")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert (body["user_id"], body["scenario"], body["scenario_source"]) == (uid, "internship", "default")
    assert [m["key"] for m in body["modules"]] == ["basic_info", "education", "internship_experience"]
    assert body["hints"] == []


def test_structure_api_request_overrides_default(client):
    uid = _new_uid()
    _setup_user(client, uid, default_scenario="internship")
    body = client.get(f"{RS}/{uid}", params={"scenario": "social_recruit"}).json()
    assert (body["scenario"], body["scenario_source"]) == ("social_recruit", "request")
    assert "work_experience" in [m["key"] for m in body["modules"]]


def test_structure_api_scenario_required(client):
    uid = _new_uid()
    _setup_user(client, uid)
    assert _error_code(client.get(f"{RS}/{uid}"), 400) == "SCENARIO_REQUIRED"


def test_structure_api_invalid_scenario(client):
    assert client.get(f"{RS}/{_new_uid()}", params={"scenario": "gov"}).status_code == 422


def test_structure_api_invalid_user_id(client):
    resp = client.get(f"{RS}/bad.id", params={"scenario": "internship"})
    assert _error_code(resp, 400) == "INVALID_USER_ID"
    assert _error_code(client.get(f"{RS}/bad.id"), 400) == "INVALID_USER_ID"


def test_structure_api_new_user(client):
    resp = client.get(f"{RS}/{_new_uid()}", params={"scenario": "internship"})
    assert resp.status_code == 200, resp.text
    assert resp.json()["modules"] == [] and resp.json()["hints"] == ["POINT_LIBRARY_EMPTY"]


def _tree_digest():
    root = settings.DATA_DIR
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


def test_structure_api_is_read_only(client):
    uid = _new_uid()
    _setup_user(client, uid, default_scenario="campus_recruit")
    before = _tree_digest()
    for scenario in ("internship", "campus_recruit", "social_recruit"):
        assert client.get(f"{RS}/{uid}", params={"scenario": scenario}).status_code == 200
    assert client.get(f"{RS}/{uid}").status_code == 200
    assert _tree_digest() == before
    assert client.get(f"/api/profile/{uid}").json()["default_scenario"] == "campus_recruit"


def test_assemble_social_shows_other_last():
    projects = [_proj("w1", "work", "2020.01-2021.01"), _proj("o1", "other", "2021.07-至今")]
    points = [_pt("p1", "w1"), _pt("p2", "o1")]
    modules, order, _ = _run("social_recruit", projects=projects, points=points)
    assert order[-1] == "other_experience"
    assert modules["other_experience"].title == "其他经历"
    assert [e["project"]["id"] for e in modules["other_experience"].content] == ["o1"]


# ---------------------------------------------------------------- spec scenario: not migrated yet (spec-verify W1)

def test_structure_api_hint_before_migration(client):
    uid = _new_uid()
    client.post(f"/api/profile/{uid}", json={"user_id": uid, "basic_info": {"name": "张三"}})
    assert client.post(f"/api/experience/{uid}", json={
        "type": "internship", "company": "某公司", "role": "实习生", "time": "2023.06-2023.09",
        "raw_input": "负责数据清洗"}).status_code == 200
    body = client.get(f"{RS}/{uid}", params={"scenario": "internship"}).json()
    assert body["hints"] == ["POINT_LIBRARY_EMPTY"]
    assert not any(m["key"].endswith("_experience") for m in body["modules"])


# ---------------------------------------------------------------- code review fixes

def test_review_all_three_scenarios_required(tmp_path):
    """M-2: the config must define all three scenarios."""
    with pytest.raises(TemplateConfigError) as err:
        load_templates(_write(tmp_path, _valid_config()), require_all=True)
    assert "campus_recruit" in str(err.value) and "social_recruit" in str(err.value)


def test_review_template_rejects_unknown_field(tmp_path):
    """M-3: a misspelt field must fail instead of silently using the default."""
    config = _valid_config()
    config[0]["education_details"] = config[0].pop("education_detail")
    with pytest.raises(TemplateConfigError) as err:
        load_templates(_write(tmp_path, config))
    assert "education_details" in str(err.value)


@pytest.mark.parametrize("text,until_now", [
    ("1999.9-2003.6 今日头条", False),
    ("2021.07-今", True),
    ("2021.07 至今", True),
    ("2021.07-现在", True),
    ("2022.03 ~ 目前", True),
])
def test_review_until_now_needs_separator(text, until_now):
    """M-5: a bare 今 elsewhere in the text is not 'until now'."""
    assert (parse_period(text)[1] == LATEST) is until_now


def test_review_startup_fails_on_bad_config(tmp_path, monkeypatch):
    """M-6: the lifespan wiring stops startup when the config is invalid."""
    from fastapi.testclient import TestClient
    from app.main import app
    from app.modules.resume_structure import templates as tpl

    bad = _valid_config()
    bad[0]["type_mapping"].pop("research")
    monkeypatch.setattr(tpl, "CONFIG_PATH", _write(tmp_path, bad))
    monkeypatch.setattr(tpl, "_templates", None)
    with pytest.raises(TemplateConfigError):
        with TestClient(app):
            pass
