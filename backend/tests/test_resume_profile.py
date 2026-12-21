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

from app import database  # noqa: E402
from app.config import settings  # noqa: E402

NEW_FIELDS = {
    "job_intention": {"positions": ["产品经理"], "cities": ["上海"]},
    "certificates": [{"name": "英语六级", "detail": "620"}],
    "self_evaluation": "热爱产品",
    "default_scenario": "campus_recruit",
}


def _write_user_file(uid, user_profile):
    # session uids start with "user_", so database.py stores them as "{uid}.json".
    path = settings.DATA_DIR / f"{uid}.json"
    path.write_text(json.dumps({"user_id": uid, "user_profile": {"user_id": uid, **user_profile}},
                               ensure_ascii=False), encoding="utf-8")
    database._load_all_data()


def test_read_old_file_gives_empty_new_fields(auth_client, uid):
    _write_user_file(uid, {"basic_info": {"name": "老用户", "phone": "", "email": ""},
                           "education": [{"school": "某大学"}], "experiences": [], "honors": [], "skills": []})
    body = auth_client.get(f"/api/profile/{uid}").json()
    assert body["basic_info"]["name"] == "老用户"
    assert body["job_intention"] == {"positions": [], "cities": []}
    assert body["certificates"] == [] and body["self_evaluation"] == "" and body["default_scenario"] is None
    assert body["education"][0]["courses"] == [] and body["education"][0]["ranking"] == ""


def test_read_new_fields_after_reload(auth_client, uid):
    _write_user_file(uid, {"basic_info": {"name": "新用户", "phone": "", "email": ""},
                           "education": [{"school": "某大学", "courses": ["数据结构"], "ranking": "前 10%"}],
                           "experiences": [], "honors": [], "skills": [], **NEW_FIELDS})
    body = auth_client.get(f"/api/profile/{uid}").json()
    for key, value in NEW_FIELDS.items():
        assert body[key] == value, key
    assert body["education"][0]["courses"] == ["数据结构"] and body["education"][0]["ranking"] == "前 10%"


def test_read_tolerates_bad_values(auth_client, uid):
    _write_user_file(uid, {"basic_info": {"name": "脏数据", "phone": "", "email": ""},
                           "education": [], "experiences": [], "honors": [], "skills": ["SQL"],
                           "default_scenario": "gov", "job_intention": "产品经理",
                           "certificates": [{"detail": "缺名称"}], "self_evaluation": 123})
    resp = auth_client.get(f"/api/profile/{uid}")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["basic_info"]["name"] == "脏数据" and body["skills"] == ["SQL"]
    assert body["default_scenario"] is None
    assert body["job_intention"] == {"positions": [], "cities": []}
    assert body["certificates"] == [] and body["self_evaluation"] == ""
    assert auth_client.post(f"/api/points/{uid}/migrate").status_code == 200


# ---------------------------------------------------------------- 1.4 save only the fields that were sent

TIMESTAMPS = ("created_at", "updated_at")  # kept only in memory by the existing code, never written to file

OLD = {
    "basic_info": {"name": "张三", "phone": "138", "email": "a@b.c"},
    "education": [{"school": "某大学", "major": "计算机", "degree": "本科", "time": "2020-2024",
                   "courses": ["数据结构", "操作系统"], "ranking": "前 10%"}],
    "experiences": [],
    "honors": ["奖学金"],
    "skills": ["Python"],
}


def _post(auth_client, uid, body):
    resp = auth_client.post(f"/api/profile/{uid}", json={"user_id": uid, **body})
    return resp


def _read_twice(auth_client, uid):
    """GET in the same process, then reload the data files and GET again; both must agree."""
    first = auth_client.get(f"/api/profile/{uid}").json()
    database._load_all_data()
    second = auth_client.get(f"/api/profile/{uid}").json()
    for body in (first, second):
        for key in TIMESTAMPS:
            body.pop(key, None)
    assert first == second
    return first


def test_save_and_read_back_new_fields(auth_client, uid):
    resp = _post(auth_client, uid, {**OLD, **NEW_FIELDS})
    assert resp.status_code == 200 and resp.json() == {"success": True, "user_id": uid}
    body = _read_twice(auth_client, uid)
    for key, value in NEW_FIELDS.items():
        assert body[key] == value, key
    assert body["education"][0]["courses"] == ["数据结构", "操作系统"]
    assert body["education"][0]["ranking"] == "前 10%"


def test_save_rejects_invalid_default_scenario(auth_client, uid):
    _post(auth_client, uid, {**OLD, **NEW_FIELDS})
    assert _post(auth_client, uid, {"default_scenario": "gov"}).status_code == 422
    assert _post(auth_client, uid, {"job_intention": None}).status_code == 422
    assert _read_twice(auth_client, uid)["default_scenario"] == "campus_recruit"


def test_save_null_clears_default_scenario(auth_client, uid):
    _post(auth_client, uid, {**OLD, **NEW_FIELDS})
    assert _post(auth_client, uid, {"default_scenario": None}).status_code == 200
    body = _read_twice(auth_client, uid)
    assert body["default_scenario"] is None and body["self_evaluation"] == "热爱产品"


def test_save_old_format_keeps_new_fields(auth_client, uid):
    _post(auth_client, uid, {**OLD, **NEW_FIELDS})
    renamed = {**OLD, "basic_info": {**OLD["basic_info"], "name": "新名字"},
               "education": [{k: v for k, v in OLD["education"][0].items() if k not in ("courses", "ranking")}]}
    assert _post(auth_client, uid, renamed).status_code == 200
    body = _read_twice(auth_client, uid)
    assert body["basic_info"]["name"] == "新名字"
    for key, value in NEW_FIELDS.items():
        assert body[key] == value, key
    assert body["education"][0]["courses"] == ["数据结构", "操作系统"]


def test_save_only_default_scenario_changes_nothing_else(auth_client, uid):
    _post(auth_client, uid, {**OLD, **NEW_FIELDS})
    before = _read_twice(auth_client, uid)
    assert _post(auth_client, uid, {"default_scenario": "internship"}).status_code == 200
    after = _read_twice(auth_client, uid)
    assert after["default_scenario"] == "internship"
    assert {k: v for k, v in after.items() if k != "default_scenario"} == \
        {k: v for k, v in before.items() if k != "default_scenario"}


def test_save_education_entries_matched_one_to_one(auth_client, uid):
    same = {"school": "某大学", "major": "计算机", "degree": "本科"}
    _post(auth_client, uid, {**OLD, "education": [
        {**same, "courses": ["第一条"], "ranking": "A"},
        {**same, "courses": ["第二条"], "ranking": "B"},
        {"school": "", "major": "", "degree": "", "courses": ["空白条目的课程"]},
    ]})
    _post(auth_client, uid, {"education": [dict(same), dict(same), {"school": "", "major": "", "degree": ""},
                                      {"school": "别的大学"}]})
    education = _read_twice(auth_client, uid)["education"]
    assert [e["courses"] for e in education] == [["第一条"], ["第二条"], [], []]
    assert [e["ranking"] for e in education] == ["A", "B", "", ""]


def test_save_explicit_courses_replace_old(auth_client, uid):
    _post(auth_client, uid, OLD)
    _post(auth_client, uid, {"education": [{**OLD["education"][0], "courses": [], "ranking": ""}]})
    education = _read_twice(auth_client, uid)["education"]
    assert education[0]["courses"] == [] and education[0]["ranking"] == ""


# ---------------------------------------------------------------- spec scenario: unknown user (spec-verify W2)

def test_read_unknown_user_has_empty_new_fields(auth_client, uid):
    body = auth_client.get(f"/api/profile/{uid}").json()
    assert body["experiences"] == [] and body["basic_info"]["name"] == ""
    assert body["default_scenario"] is None and body["job_intention"] == {"positions": [], "cities": []}


# ---------------------------------------------------------------- code review fixes

def test_review_bad_course_field_keeps_education(auth_client, uid):
    """I-1: a bad courses/ranking value must not wipe the whole education list."""
    _write_user_file(uid, {"basic_info": {"name": "x", "phone": "", "email": ""}, "experiences": [], "honors": [],
                           "skills": [], "education": [{"school": "S", "courses": ["x"], "ranking": None},
                                                       {"school": "T", "courses": "不是列表"},
                                                       {"school": "U", "courses": ["好课"]}]})
    education = auth_client.get(f"/api/profile/{uid}").json()["education"]
    assert [e["school"] for e in education] == ["S", "T", "U"]
    assert [e["courses"] for e in education] == [["x"], [], ["好课"]]
    assert [e["ranking"] for e in education] == ["", "", ""]


def test_review_merge_keeps_non_list_raw_value(auth_client, uid):
    """M-1: a field that was not sent must be kept as-is, not split into characters."""
    _write_user_file(uid, {"basic_info": {"name": "x", "phone": "", "email": ""}, "experiences": [],
                           "honors": "一个字符串", "skills": [], "education": []})
    assert _post(auth_client, uid, {"default_scenario": "internship"}).status_code == 200
    stored = json.loads((settings.DATA_DIR / f"{uid}.json").read_text(encoding="utf-8"))
    assert stored["user_profile"]["honors"] == "一个字符串"


def test_review_certificate_detail_null_is_empty(auth_client, uid):
    """M-4: detail may be null and is read back as an empty string."""
    assert _post(auth_client, uid, {"certificates": [{"name": "PMP", "detail": None}]}).status_code == 200
    assert auth_client.get(f"/api/profile/{uid}").json()["certificates"] == [{"name": "PMP", "detail": ""}]
