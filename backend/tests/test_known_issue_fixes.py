"""回归测试：issues.md 中的 I-011、I-013、I-014。"""

import json
import uuid

import pytest

from app import database
from app.config import settings


def _uid():
    return f"fix_{uuid.uuid4().hex[:10]}"


def _write_payload(uid, payload):
    path = settings.DATA_DIR / f"user_{uid}.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    database._load_all_data()


def _write_profile(uid, profile):
    _write_payload(uid, {"user_id": uid, "user_profile": {"user_id": uid, **profile}})


# ---------------------------------------------------------------- I-011


def test_profile_missing_basic_info_reads_empty_and_structure_ok(client):
    uid = _uid()
    _write_payload(uid, {"user_id": uid, "user_profile": {"skills": ["Python"], "education": []}})
    resp = client.get(f"/api/profile/{uid}")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["basic_info"] == {"name": "", "phone": "", "email": ""}
    assert body["skills"] == ["Python"]
    assert client.get(f"/api/resume-structure/{uid}?scenario=internship").status_code == 200


@pytest.mark.parametrize("basic_info", [
    None,
    "bad",
    42,
    {"name": None, "phone": 123, "email": ["x"]},
])
def test_profile_invalid_basic_info_reads_empty(client, basic_info):
    uid = _uid()
    _write_profile(uid, {"basic_info": basic_info, "self_evaluation": "保留"})
    resp = client.get(f"/api/profile/{uid}")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["basic_info"] == {"name": "", "phone": "", "email": ""}
    assert body["self_evaluation"] == "保留"


@pytest.mark.parametrize("value", ["Python", {"a": 1}, 42])
def test_profile_non_list_skills_and_honors_are_empty(client, value):
    uid = _uid()
    _write_profile(uid, {"basic_info": {"name": "x", "phone": "", "email": ""},
                         "skills": value, "honors": value})
    resp = client.get(f"/api/profile/{uid}")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["skills"] == [] and body["honors"] == []


def test_profile_mixed_skills_and_honors_keep_strings(client):
    uid = _uid()
    _write_profile(uid, {"basic_info": {"name": "x", "phone": "", "email": ""},
                         "skills": ["Python", 3, None, {"a": 1}, "SQL"], "honors": [1, "奖学金"]})
    resp = client.get(f"/api/profile/{uid}")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["skills"] == ["Python", "SQL"] and body["honors"] == ["奖学金"]


def test_profile_education_non_list_reads_empty(client):
    uid = _uid()
    _write_profile(uid, {"basic_info": {"name": "x", "phone": "", "email": ""},
                         "education": {"school": "某大学"}, "skills": ["SQL"]})
    resp = client.get(f"/api/profile/{uid}")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["education"] == [] and body["skills"] == ["SQL"]


def test_user_profile_non_object_still_loaded(client):
    uid = _uid()
    _write_payload(uid, {"user_id": uid, "user_profile": "bad"})
    assert client.get(f"/api/profile/{uid}").status_code == 200
    users = client.get("/api/profiles").json()["users"]
    assert {"user_id": uid} in users
