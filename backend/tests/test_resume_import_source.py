"""
Resume import: source save endpoint tests (task 1.2)

POST /api/import/{user_id}/source — saves text as a draft snapshot's markup.
"""

import pytest

from db_helpers import business_digest, resume_row


# --- helpers -----------------------------------------------------------------


def _set_default_scenario(auth_client, uid, scenario: str):
    """Set the profile's default_scenario."""
    resp = auth_client.post(
        f"/api/profile/{uid}",
        json={"user_id": uid, "default_scenario": scenario},
    )
    assert resp.status_code == 200, resp.text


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
        row = resume_row(uid)
        assert row is not None and row["data"]["resumes"][resume_id]["markup"] == text

        # GET source returns markup verbatim
        src = auth_client.get(f"/api/resumes/{uid}/{resume_id}/source")
        assert src.status_code == 200
        assert src.json()["content"] == text

        # GET export?format=markup returns markup verbatim
        exp = auth_client.get(f"/api/resumes/{uid}/{resume_id}/export", params={"format": "markup"})
        assert exp.status_code == 200
        assert exp.json()["content"] == text

    def test_source_with_postgres_illegal_codepoints(self, auth_client, uid):
        """Uploaded resume text containing NUL or lone surrogates must save, not 500."""
        text_json = '{"text": "选 Eos Editors\\u0000 其他内容", "scenario": "campus_recruit", "title": "孙建昊-南京大学-A"}'
        resp = auth_client.post(
            f"/api/import/{uid}/source",
            content=text_json.encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        assert resp.status_code == 200, resp.text
        resume_id = resp.json()["id"]
        src = auth_client.get(f"/api/resumes/{uid}/{resume_id}/source")
        assert src.status_code == 200
        assert src.json()["content"] == "选 Eos Editors 其他内容"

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
        before = business_digest()
        resp = auth_client.post(
            f"/api/import/{uid}/source",
            json={"text": "ok", "scenario": "internship", "title": "t" * 101},
        )
        assert resp.status_code == 422
        assert business_digest() == before
        assert resume_row(uid) is None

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
        """Validation failure must not write any business row."""
        before = business_digest()
        # Empty text
        auth_client.post(
            f"/api/import/{uid}/source",
            json={"text": "", "scenario": "internship"},
        )
        assert business_digest() == before
        assert resume_row(uid) is None

    def test_failure_no_data_change(self, auth_client, uid):
        """Invalid title must not create any new row."""
        before = business_digest()
        auth_client.post(
            f"/api/import/{uid}/source",
            json={"text": "x", "scenario": "internship", "title": "x" * 200},
        )
        assert business_digest() == before
        assert resume_row(uid) is None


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
