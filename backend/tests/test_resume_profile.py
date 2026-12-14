"""
Profile fields added by change resume-structure (tasks 1.2-1.4).
"""

import pytest
from pydantic import ValidationError

from app.models import Education, UserProfile


# ---------------------------------------------------------------- 1.2 models

def test_model_new_fields_default_to_empty():
    dumped = UserProfile(user_id="u").model_dump()
    assert dumped.get("job_intention") == {"positions": [], "cities": []}
    assert dumped.get("certificates") == []
    assert dumped.get("self_evaluation") == ""
    assert "default_scenario" in dumped and dumped["default_scenario"] is None
    edu = Education(school="某大学").model_dump()
    assert edu.get("courses") == [] and edu.get("ranking") == ""


def test_model_accepts_new_fields():
    profile = UserProfile.model_validate({
        "user_id": "u",
        "job_intention": {"positions": ["产品经理"], "cities": ["上海", "杭州"]},
        "certificates": [{"name": "英语六级", "detail": "620"}, {"name": "PMP"}],
        "self_evaluation": "热爱产品",
        "default_scenario": "campus_recruit",
        "education": [{"school": "某大学", "courses": ["数据结构"], "ranking": "前 10%"}],
    }).model_dump()
    assert profile["job_intention"] == {"positions": ["产品经理"], "cities": ["上海", "杭州"]}
    assert profile["certificates"] == [{"name": "英语六级", "detail": "620"}, {"name": "PMP", "detail": ""}]
    assert profile["default_scenario"] == "campus_recruit"
    assert profile["education"][0]["courses"] == ["数据结构"]
    assert profile["education"][0]["ranking"] == "前 10%"


@pytest.mark.parametrize("value", ["internship", "campus_recruit", "social_recruit", None])
def test_model_default_scenario_allowed(value):
    assert UserProfile(user_id="u", default_scenario=value).model_dump().get("default_scenario") == value


@pytest.mark.parametrize("field,value", [
    ("default_scenario", "gov"),
    ("default_scenario", "campus"),
    ("job_intention", None),
    ("certificates", None),
])
def test_model_rejects_invalid_values(field, value):
    with pytest.raises(ValidationError):
        UserProfile.model_validate({"user_id": "u", field: value})


def test_model_old_profile_dict_still_valid():
    old = {
        "user_id": "u",
        "basic_info": {"name": "测试", "phone": "", "email": ""},
        "education": [{"school": "测试大学", "major": "计算机", "degree": "本科", "time": "2020-2024"}],
        "experiences": [],
        "honors": ["奖学金"],
        "skills": ["Python"],
    }
    dumped = UserProfile.model_validate(old).model_dump()
    assert dumped["basic_info"]["name"] == "测试" and dumped["skills"] == ["Python"]


# ---------------------------------------------------------------- 1.3 read with new fields

import json  # noqa: E402
import uuid  # noqa: E402

from app import database  # noqa: E402
from app.config import settings  # noqa: E402

NEW_FIELDS = {
    "job_intention": {"positions": ["产品经理"], "cities": ["上海"]},
    "certificates": [{"name": "英语六级", "detail": "620"}],
    "self_evaluation": "热爱产品",
    "default_scenario": "campus_recruit",
}


def _uid():
    return f"u_{uuid.uuid4().hex[:12]}"


def _write_user_file(uid, user_profile):
    path = settings.DATA_DIR / f"user_{uid}.json"
    path.write_text(json.dumps({"user_id": uid, "user_profile": {"user_id": uid, **user_profile}},
                               ensure_ascii=False), encoding="utf-8")
    database._load_all_data()


def test_read_old_file_gives_empty_new_fields(client):
    uid = _uid()
    _write_user_file(uid, {"basic_info": {"name": "老用户", "phone": "", "email": ""},
                           "education": [{"school": "某大学"}], "experiences": [], "honors": [], "skills": []})
    body = client.get(f"/api/profile/{uid}").json()
    assert body["basic_info"]["name"] == "老用户"
    assert body["job_intention"] == {"positions": [], "cities": []}
    assert body["certificates"] == [] and body["self_evaluation"] == "" and body["default_scenario"] is None
    assert body["education"][0]["courses"] == [] and body["education"][0]["ranking"] == ""


def test_read_new_fields_after_reload(client):
    uid = _uid()
    _write_user_file(uid, {"basic_info": {"name": "新用户", "phone": "", "email": ""},
                           "education": [{"school": "某大学", "courses": ["数据结构"], "ranking": "前 10%"}],
                           "experiences": [], "honors": [], "skills": [], **NEW_FIELDS})
    body = client.get(f"/api/profile/{uid}").json()
    for key, value in NEW_FIELDS.items():
        assert body[key] == value, key
    assert body["education"][0]["courses"] == ["数据结构"] and body["education"][0]["ranking"] == "前 10%"


def test_read_tolerates_bad_values(client):
    uid = _uid()
    _write_user_file(uid, {"basic_info": {"name": "脏数据", "phone": "", "email": ""},
                           "education": [], "experiences": [], "honors": [], "skills": ["SQL"],
                           "default_scenario": "gov", "job_intention": "产品经理",
                           "certificates": [{"detail": "缺名称"}], "self_evaluation": 123})
    resp = client.get(f"/api/profile/{uid}")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["basic_info"]["name"] == "脏数据" and body["skills"] == ["SQL"]
    assert body["default_scenario"] is None
    assert body["job_intention"] == {"positions": [], "cities": []}
    assert body["certificates"] == [] and body["self_evaluation"] == ""
    assert client.post(f"/api/points/{uid}/migrate").status_code == 200
