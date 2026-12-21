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
    assert lines == ["清洗用户数据", "优化召回模型"]


def test_split_uses_star_without_raw_input():
    exp = _exp(company="X公司", star={"action": "搭建数据看板", "result": "周报耗时减少一半"}, description="看板")
    assert split_experience(exp)[1] == ["搭建数据看板", "周报耗时减少一半"]
    title_only = _exp(company="X公司", raw_input="X公司\n主要工作：", star={"action": "搭建数据看板"})
    assert split_experience(title_only)[1] == ["搭建数据看板"]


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
        raw_input="1. 清洗 用户数据\n2. 清洗用户数据\n3. 召回率提升15%",
        star={"action": "不应出现", "result": "不应出现"},
    )
    assert split_experience(exp)[1] == ["清洗 用户数据", "召回率提升15%"]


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


# ---------------------------------------------------------------- 3.2 migration service and endpoint

import hashlib  # noqa: E402
import json  # noqa: E402

from app import database  # noqa: E402

# Shaped like backend/data/user_demo_001.json; tests must not read backend/data itself.
DEMO_EXPERIENCES = [
    {
        "id": "exp_0",
        "type": "internship",
        "company": "某某巴巴",
        "role": "算法实习生",
        "time": "2023.06-2023.09",
        "raw_input": "推荐系统算法优化项目\n\n主要工作：\n1. 负责用户行为数据的清洗与特征工程，处理日均千万级数据\n"
                     "2. 参与召回模型优化，使用深度学习模型提升召回率15%\n3. 撰写技术文档与实验报告",
        "description": "推荐系统算法优化",
        "star": {
            "situation": "推荐系统需要提升召回效果",
            "task": "负责数据清洗、召回模型优化",
            "action": "清洗千万数据、优化深度学习召回模型、撰写技术文档",
            "result": "召回率提升15%，获得团队认可",
        },
        "tags": ["机器学习", "推荐系统", "Python"],
    },
    {
        "id": "exp_1",
        "type": "project",
        "company": "",
        "role": "课程项目负责人",
        "time": "2022.09-2022.12",
        "raw_input": "",
        "description": "搭建校园二手交易小程序",
        "star": None,
        "tags": [],
    },
]
# exp_0: raw_input only, 4 lines (title line kept: it neither contains nor is contained in company or
# role; "主要工作：" dropped; STAR ignored because raw_input has lines); exp_1: description fallback = 1.
EXPECTED_LINES = {
    "exp_0": [
        "推荐系统算法优化项目",
        "负责用户行为数据的清洗与特征工程，处理日均千万级数据",
        "参与召回模型优化，使用深度学习模型提升召回率15%",
        "撰写技术文档与实验报告",
    ],
    "exp_1": ["搭建校园二手交易小程序"],
}


def _seed_user(user):
    uid = user["user_id"]
    path = database.DATA_DIR / f"{uid}.json"
    payload = {
        "user_id": uid,
        "user_profile": {
            "user_id": uid,
            "basic_info": {"name": "迁移测试", "phone": "", "email": ""},
            "education": [],
            "experiences": DEMO_EXPERIENCES,
            "honors": [],
            "skills": [],
        },
    }
    database.DATA_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    database._load_all_data()
    return uid, path


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _lines_by_experience(client, uid):
    projects = {p["id"]: p["source_experience_id"] for p in client.get(f"/api/points/{uid}/projects").json()}
    result = {}
    for point in client.get(f"/api/points/{uid}").json():
        result.setdefault(projects[point["project_id"]], []).append(point["line"])
    return result


def test_migrate_creates_projects_and_points(auth_client, auth_user):
    uid, _ = _seed_user(auth_user)
    response = auth_client.post(f"/api/points/{uid}/migrate")
    assert response.status_code == 200, response.text
    assert response.json() == {"projects_created": 2, "points_created": 5, "skipped_experiences": 0}
    assert _lines_by_experience(auth_client, uid) == EXPECTED_LINES
    projects = {p["source_experience_id"]: p for p in auth_client.get(f"/api/points/{uid}/projects").json()}
    assert (projects["exp_0"]["name"], projects["exp_0"]["role"], projects["exp_0"]["type"]) == (
        "某某巴巴", "算法实习生", "internship")
    assert projects["exp_1"]["name"] == "课程项目负责人"
    points = auth_client.get(f"/api/points/{uid}").json()
    assert {(p["status"], p["source"], p["version"], p["updated_by"]) for p in points} == {
        ("confirmed", "human", 1, "human")}
    first = next(p for p in points if p["line"] == "撰写技术文档与实验报告")
    assert first["tags"] == ["机器学习", "推荐系统", "Python"]
    history = auth_client.get(f"/api/points/{uid}/{first['id']}/history").json()
    assert [(h["version"], h["action"]) for h in history] == [(1, "migrate")]


def test_migrate_is_idempotent(auth_client, auth_user):
    uid, _ = _seed_user(auth_user)
    auth_client.post(f"/api/points/{uid}/migrate")
    before = database.Database.load_point_library(uid)
    again = auth_client.post(f"/api/points/{uid}/migrate").json()
    assert again == {"projects_created": 0, "points_created": 0, "skipped_experiences": 2}
    assert database.Database.load_point_library(uid) == before


def test_migrate_leaves_old_data_untouched(auth_client, auth_user):
    uid, path = _seed_user(auth_user)
    file_hash = _sha(path)
    profile_before = auth_client.get(f"/api/profile/{uid}").json()
    experiences_before = auth_client.get(f"/api/experience/{uid}").json()
    auth_client.post(f"/api/points/{uid}/migrate")
    assert _sha(path) == file_hash
    assert auth_client.get(f"/api/profile/{uid}").json() == profile_before
    assert auth_client.get(f"/api/experience/{uid}").json() == experiences_before


def test_migrate_after_profile_read_matches_direct_migration(auth_client, auth_user, make_user):
    direct = auth_user["user_id"]
    _seed_user(auth_user)
    auth_client.post(f"/api/points/{direct}/migrate")
    other, other_client = make_user()
    _seed_user(other)
    other_client.get(f"/api/profile/{other['user_id']}")
    response = other_client.post(f"/api/points/{other['user_id']}/migrate")
    assert response.status_code == 200
    assert _lines_by_experience(other_client, other["user_id"]) == _lines_by_experience(auth_client, direct)


def test_migrate_picks_up_new_experiences(auth_client, auth_user):
    uid, _ = _seed_user(auth_user)
    auth_client.post(f"/api/points/{uid}/migrate")
    auth_client.post(f"/api/experience/{uid}", json={"company": "新公司", "raw_input": "新公司\n负责增长实验"})
    result = auth_client.post(f"/api/points/{uid}/migrate").json()
    assert result == {"projects_created": 1, "points_created": 1, "skipped_experiences": 2}


def test_migrate_user_without_profile(auth_client, auth_user):
    uid = auth_user["user_id"]
    response = auth_client.post(f"/api/points/{uid}/migrate")
    assert response.status_code == 200
    assert response.json() == {"projects_created": 0, "points_created": 0, "skipped_experiences": 0}
    assert auth_client.post("/api/points/bad.id/migrate").status_code == 403


def test_split_title_check_only_applies_to_first_raw_line():
    """Review item 1: a heading first must not make the first real line look like a title."""
    exp = _exp(company="某科技", raw_input="主要工作：\n负责某科技APP推荐模块开发\n优化召回")
    assert split_experience(exp)[1] == ["负责某科技APP推荐模块开发", "优化召回"]
    numbered_title = _exp(company="某科技", raw_input="1. 某科技\n2. 优化召回")
    assert split_experience(numbered_title)[1] == ["优化召回"]


# ---------------------------------------------------------------- change resume-structure 1.1: six project types

def test_split_keeps_work_and_research_type():
    assert split_experience(_exp(company="某公司", type="work"))[0].type == "work"
    assert split_experience(_exp(company="某实验室", type="research"))[0].type == "research"
    assert split_experience(_exp(company="某公司", type="job"))[0].type == "other"
