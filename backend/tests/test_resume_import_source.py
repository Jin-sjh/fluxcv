"""
Resume import: source save endpoint tests (task 1.2)

POST /api/import/{user_id}/source — saves text as a draft snapshot's markup.
"""

import os
from pathlib import Path

import pytest


# --- helpers -----------------------------------------------------------------


def _set_default_scenario(auth_client, uid, scenario: str):
    """Set the profile's default_scenario."""
    resp = auth_client.post(
        f"/api/profile/{uid}",
        json={"user_id": uid, "default_scenario": scenario},
    )
    assert resp.status_code == 200, resp.text


def _data_dir_files() -> set:
    """Snapshot the DATA_DIR file tree for before/after comparison."""
    data_dir = Path(os.environ["DATA_DIR"])
    if not data_dir.exists():
        return set()
    return {str(p.relative_to(data_dir)) for p in data_dir.rglob("*") if p.is_file()}


# --- successful save ----------------------------------------------------------


class TestSourceSaveSuccess:
    def test_explicit_scenario(self, auth_client, uid):
        """POST with explicit scenario creates a draft snapshot with markup set."""
        text = "  我的简历内容\n包含\t制表符和\n混合换行\r\nWindows换行  "
        resp = auth_client.post(
            f"/api/import/{uid}/source",
            json={"text": text, "scenario": "campus_recruit", "title": "我的简历"},
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["status"] == "draft"
        assert body["scenario"] == "campus_recruit"
        assert body["title"] == "我的简历"
        assert body["id"]
        resume_id = body["id"]

        # GET source returns markup verbatim
        src = auth_client.get(f"/api/resumes/{uid}/{resume_id}/source")
        assert src.status_code == 200
        assert src.json()["content"] == text

        # GET export?format=markup returns markup verbatim
        exp = auth_client.get(f"/api/resumes/{uid}/{resume_id}/export", params={"format": "markup"})
        assert exp.status_code == 200
        assert exp.json()["content"] == text

    def test_profile_default_scenario(self, auth_client, uid):
        """POST without scenario uses the profile's default_scenario."""
        _set_default_scenario(auth_client, uid, "social_recruit")
        text = "Hello World"
        resp = auth_client.post(
            f"/api/import/{uid}/source",
            json={"text": text},
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["scenario"] == "social_recruit"

    def test_title_stripped(self, auth_client, uid):
        """Title is used as-is (stripped by model validator)."""
        resp = auth_client.post(
            f"/api/import/{uid}/source",
            json={"text": "x", "scenario": "internship", "title": "  我的标题  "},
        )
        assert resp.status_code == 200
        assert resp.json()["title"] == "我的标题"

    def test_no_title_uses_default(self, auth_client, uid):
        """Without title and without JD, a default title is generated."""
        resp = auth_client.post(
            f"/api/import/{uid}/source",
            json={"text": "content here", "scenario": "internship"},
        )
        assert resp.status_code == 200
        assert resp.json()["title"]  # non-empty


# --- validation failures ------------------------------------------------------


class TestSourceSaveValidation:
    def test_empty_text(self, auth_client, uid):
        resp = auth_client.post(
            f"/api/import/{uid}/source",
            json={"text": "", "scenario": "internship"},
        )
        assert resp.status_code == 422
        assert resp.json()["status"] == "error"

    def test_whitespace_only_text(self, auth_client, uid):
        resp = auth_client.post(
            f"/api/import/{uid}/source",
            json={"text": "   \n\t  ", "scenario": "internship"},
        )
        assert resp.status_code == 422

    def test_text_too_long(self, auth_client, uid):
        resp = auth_client.post(
            f"/api/import/{uid}/source",
            json={"text": "a" * 100_001, "scenario": "internship"},
        )
        assert resp.status_code == 422

    def test_title_too_long(self, auth_client, uid):
        """Title stripped > 100 chars → 422, no snapshot created."""
        before = _data_dir_files()
        resp = auth_client.post(
            f"/api/import/{uid}/source",
            json={"text": "ok", "scenario": "internship", "title": "t" * 101},
        )
        assert resp.status_code == 422
        assert _data_dir_files() == before

    def test_title_100_chars_ok(self, auth_client, uid):
        """Title stripped exactly 100 chars → allowed."""
        resp = auth_client.post(
            f"/api/import/{uid}/source",
            json={"text": "ok", "scenario": "internship", "title": "t" * 100},
        )
        assert resp.status_code == 200

    def test_no_scenario_no_default(self, auth_client, uid):
        """No scenario in request + no profile default → 400 SCENARIO_REQUIRED."""
        resp = auth_client.post(
            f"/api/import/{uid}/source",
            json={"text": "hello"},
        )
        assert resp.status_code == 400
        body = resp.json()
        assert body["status"] == "error"
        assert "SCENARIO_REQUIRED" in body.get("code", "")

    def test_invalid_scenario(self, auth_client, uid):
        """Invalid scenario → 422 INVALID_IMPORT_INPUT via _ImportRoute."""
        resp = auth_client.post(
            f"/api/import/{uid}/source",
            json={"text": "hello", "scenario": "invalid_value"},
        )
        assert resp.status_code == 422
        body = resp.json()
        assert body["code"] == "INVALID_IMPORT_INPUT"
        # Must not echo the invalid value
        assert "invalid_value" not in body["message"]

    def test_extra_field_rejected(self, auth_client, uid):
        """Extra fields → 422 INVALID_IMPORT_INPUT via _ImportRoute."""
        resp = auth_client.post(
            f"/api/import/{uid}/source",
            json={"text": "hello", "scenario": "internship", "unexpected_field": 123},
        )
        assert resp.status_code == 422
        body = resp.json()
        assert body["code"] == "INVALID_IMPORT_INPUT"
        assert "unexpected_field" not in body["message"]

    def test_wrong_type_text(self, auth_client, uid):
        """text is not a string → 422 INVALID_IMPORT_INPUT."""
        resp = auth_client.post(
            f"/api/import/{uid}/source",
            json={"text": 12345, "scenario": "internship"},
        )
        assert resp.status_code == 422
        assert resp.json()["code"] == "INVALID_IMPORT_INPUT"


# --- data integrity -----------------------------------------------------------


class TestSourceSaveDataIntegrity:
    def test_failure_no_snapshot_created(self, auth_client, uid):
        """Validation failure must not create any file in DATA_DIR."""
        before = _data_dir_files()
        # Empty text
        auth_client.post(
            f"/api/import/{uid}/source",
            json={"text": "", "scenario": "internship"},
        )
        assert _data_dir_files() == before

    def test_failure_no_data_change(self, auth_client, uid):
        """Invalid title must not create any new files."""
        before = _data_dir_files()
        auth_client.post(
            f"/api/import/{uid}/source",
            json={"text": "x", "scenario": "internship", "title": "x" * 200},
        )
        assert _data_dir_files() == before


# --- auth ---------------------------------------------------------------------


class TestSourceSaveAuth:
    def test_unauthenticated(self, client, uid):
        """No Bearer token → 401."""
        resp = client.post(
            f"/api/import/{uid}/source",
            json={"text": "hello", "scenario": "internship"},
        )
        assert resp.status_code == 401

    def test_cross_user(self, client, make_user, uid):
        """Another user's session cannot save to uid's import → 403."""
        other_user, other_client = make_user()
        other_uid = other_user["user_id"]
        resp = other_client.post(
            f"/api/import/{uid}/source",
            json={"text": "hello", "scenario": "internship"},
        )
        assert resp.status_code == 403
