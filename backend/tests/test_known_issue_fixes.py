"""回归测试：issues.md 中的 I-011、I-013、I-014。"""

import asyncio
import uuid

import pytest

from app import database
from app.db.documents import legacy_profile_document


def _write_payload(uid, payload):
    document = legacy_profile_document(uid, payload)
    database.Database.store_profile_document(uid, document)


def _write_profile(uid, profile):
    _write_payload(uid, {"user_id": uid, "user_profile": {"user_id": uid, **profile}})


# ---------------------------------------------------------------- I-011


def test_profile_missing_basic_info_reads_empty_and_structure_ok(auth_client, uid):
    _write_payload(uid, {"user_id": uid, "user_profile": {"skills": ["Python"], "education": []}})
    resp = auth_client.get(f"/api/profile/{uid}")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["basic_info"] == {"name": "", "phone": "", "email": ""}
    assert body["skills"] == ["Python"]
    assert auth_client.get(f"/api/resume-structure/{uid}?scenario=internship").status_code == 200


@pytest.mark.parametrize("basic_info", [
    None,
    "bad",
    42,
    {"name": None, "phone": 123, "email": ["x"]},
])
def test_profile_invalid_basic_info_reads_empty(auth_client, uid, basic_info):
    _write_profile(uid, {"basic_info": basic_info, "self_evaluation": "保留"})
    resp = auth_client.get(f"/api/profile/{uid}")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["basic_info"] == {"name": "", "phone": "", "email": ""}
    assert body["self_evaluation"] == "保留"


@pytest.mark.parametrize("value", ["Python", {"a": 1}, 42])
def test_profile_non_list_skills_and_honors_are_empty(auth_client, uid, value):
    _write_profile(uid, {"basic_info": {"name": "x", "phone": "", "email": ""},
                         "skills": value, "honors": value})
    resp = auth_client.get(f"/api/profile/{uid}")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["skills"] == [] and body["honors"] == []


def test_profile_mixed_skills_and_honors_keep_strings(auth_client, uid):
    _write_profile(uid, {"basic_info": {"name": "x", "phone": "", "email": ""},
                         "skills": ["Python", 3, None, {"a": 1}, "SQL"], "honors": [1, "奖学金"]})
    resp = auth_client.get(f"/api/profile/{uid}")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["skills"] == ["Python", "SQL"] and body["honors"] == ["奖学金"]


def test_profile_education_non_list_reads_empty(auth_client, uid):
    _write_profile(uid, {"basic_info": {"name": "x", "phone": "", "email": ""},
                         "education": {"school": "某大学"}, "skills": ["SQL"]})
    resp = auth_client.get(f"/api/profile/{uid}")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["education"] == [] and body["skills"] == ["SQL"]


def test_user_profile_non_object_still_loaded(auth_client, uid):
    _write_payload(uid, {"user_id": uid, "user_profile": "bad"})
    assert auth_client.get(f"/api/profile/{uid}").status_code == 200
    users = asyncio.run(database.Database.get_all_profiles())
    assert {"user_id": uid} in users


def test_profile_can_be_saved_after_malformed_existing_file(auth_client, uid):
    _write_payload(uid, {"user_id": uid, "user_profile": "bad"})
    payload = {"user_id": uid, "basic_info": {"name": "修复", "phone": "", "email": ""},
               "education": [], "skills": [], "honors": []}
    resp = auth_client.post(f"/api/profile/{uid}", json=payload)
    assert resp.status_code == 200, resp.text
    assert auth_client.get(f"/api/profile/{uid}").json()["basic_info"]["name"] == "修复"
    assert asyncio.run(database.Database.get_profile(uid))["name"] == "修复"
    assert auth_client.get(f"/api/profile/{uid}").json()["basic_info"]["name"] == "修复"


def test_profile_non_object_root_reads_empty(auth_client, uid):
    database.Database.store_profile_document(uid, ["not", "an", "object"])
    resp = auth_client.get(f"/api/profile/{uid}")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["user_id"] == uid
    assert body["basic_info"] == {"name": "", "phone": "", "email": ""}
    assert body["education"] == [] and body["skills"] == [] and body["honors"] == []


def test_save_after_non_object_root_file(auth_client, uid):
    database.Database.store_profile_document(uid, ["not", "an", "object"])
    payload = {"user_id": uid, "basic_info": {"name": "根", "phone": "", "email": ""},
               "education": [], "skills": [], "honors": []}
    resp = auth_client.post(f"/api/profile/{uid}", json=payload)
    assert resp.status_code == 200, resp.text
    assert asyncio.run(database.Database.get_profile(uid))["name"] == "根"
    assert auth_client.get(f"/api/profile/{uid}").json()["basic_info"]["name"] == "根"


def test_profile_non_string_timestamps_read_as_null(auth_client, uid):
    document = legacy_profile_document(
        uid,
        {"user_id": uid, "user_profile": {
            "basic_info": {"name": "x", "phone": "", "email": ""},
        }},
    )
    document["created_at"] = 123
    document["updated_at"] = {"x": 1}
    database.Database.store_profile_document(uid, document)
    resp = auth_client.get(f"/api/profile/{uid}")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["created_at"] is None and body["updated_at"] is None


# ---------------------------------------------------------------- I-014


def test_user_id_max_chars_constant_matches_resume_snapshot():
    from app.models.resume_snapshot import ID_MAX_CHARS

    assert database.USER_ID_MAX_CHARS == 64 == ID_MAX_CHARS


def test_invalid_user_id_details_truncate_to_64():
    from app.exceptions import PointLibraryException

    with pytest.raises(PointLibraryException) as info:
        database.validate_user_id("a" * 5000)
    assert len(info.value.details["user_id"]) == 64


def test_validate_user_id_truncates_details():
    from app.exceptions import PointLibraryException

    with pytest.raises(PointLibraryException) as info:
        database.validate_user_id("b" * 70 + ".bad")
    assert len(info.value.details["user_id"]) == 64


# ---------------------------------------------------------------- I-013


def _case_pair():
    upper = f"Alice{uuid.uuid4().hex[:8]}"
    return upper, upper.lower()


def test_lowercase_encoded_ids_unchanged():
    assert database._encoded_user_id("alice") == "alice"
    assert database._encoded_user_id("user_alice") == "user_alice"


def test_case_variant_point_libraries_are_separate():
    upper, lower = _case_pair()
    database.Database.save_point_library(upper, {"user_id": upper, "marker": "upper"})
    assert database.Database.load_point_library(lower) is None
    database.Database.save_point_library(lower, {"user_id": lower, "marker": "lower"})
    assert database.Database.load_point_library(upper)["marker"] == "upper"
    assert database.Database.load_point_library(lower)["marker"] == "lower"
    assert database._encoded_user_id(upper).startswith("%41lice")
    assert database._encoded_user_id(lower) == f"{lower}"


def test_case_variant_profiles_api_isolated():
    upper, lower = _case_pair()
    base = {"education": [], "honors": [], "skills": []}
    assert asyncio.run(database.Database.create_or_update_profile(upper, {
        **base, "name": "甲", "phone": "", "email": ""}))
    assert asyncio.run(database.Database.get_profile(lower)) is None
    assert asyncio.run(database.Database.create_or_update_profile(lower, {
        **base, "name": "乙", "phone": "", "email": ""}))
    assert asyncio.run(database.Database.get_profile(upper))["name"] == "甲"
    assert asyncio.run(database.Database.get_profile(lower))["name"] == "乙"
    assert database._encoded_user_id(upper).startswith("%41lice")


def test_uppercase_profile_is_stored_by_exact_id():
    upper, lower = _case_pair()
    assert asyncio.run(database.Database.create_or_update_profile(upper, {
        "name": "甲", "phone": "", "email": "",
        "education": [], "honors": [], "skills": []}))
    assert asyncio.run(database.Database.get_profile(upper))["name"] == "甲"
    assert asyncio.run(database.Database.get_profile(lower)) is None


def test_case_variant_profiles_do_not_shadow_each_other():
    upper, lower = _case_pair()
    _write_payload(lower, {"user_id": lower, "user_profile": {
        "basic_info": {"name": "旧", "phone": "", "email": ""}}})
    assert asyncio.run(database.Database.get_profile(upper)) is None
    assert asyncio.run(database.Database.create_or_update_profile(upper, {
        "name": "新", "phone": "", "email": "",
        "education": [], "honors": [], "skills": []}))
    assert asyncio.run(database.Database.get_profile(upper))["name"] == "新"
    assert asyncio.run(database.Database.get_profile(lower))["name"] == "旧"


def test_case_variant_resumes_are_separate():
    upper, lower = _case_pair()
    database.Database.save_resumes(upper, {"schema_version": 1, "user_id": upper, "resumes": {}})
    assert database.Database.load_resumes(lower) is None
    database.Database.save_resumes(lower, {"schema_version": 1, "user_id": lower, "resumes": {}})
    assert database.Database.load_resumes(upper)["user_id"] == upper
    assert database.Database.load_resumes(lower)["user_id"] == lower
    assert database._encoded_user_id(upper).startswith("%41lice")
    assert database.Database.delete_resumes(upper) is True
    assert database.Database.load_resumes(upper) is None
    assert database.Database.load_resumes(lower)["user_id"] == lower


def test_case_variant_backup_name_is_encoded():
    upper, _ = _case_pair()
    database.Database.save_point_library(upper, {"user_id": upper})
    name = database.Database.backup_point_library(upper)
    assert name is not None and name.startswith("%41lice")
    database.Database.delete_point_library(upper)
