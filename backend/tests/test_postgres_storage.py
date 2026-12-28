"""PostgreSQL storage layer tests and module-boundary checks."""

import re
from pathlib import Path

import pytest

from app.db.documents import PROFILE_EXTRA_KEYS, legacy_profile_document
from app.db.ids import USER_ID_MAX_CHARS, _encoded_user_id, validate_user_id
from app.exceptions import PointLibraryException

BACKEND_DIR = Path(__file__).resolve().parent.parent
APP_DIR = BACKEND_DIR / "app"
DB_DIR = APP_DIR / "db"


def test_db_package_init_has_no_imports():
    content = (DB_DIR / "__init__.py").read_text(encoding="utf-8").strip()
    assert content == ""


def test_db_modules_do_not_depend_on_upper_layers():
    forbidden = re.compile(
        r"^\s*(?:from|import)\s+(?:app\.)?(?:database|services|modules|routes)\b",
        re.MULTILINE,
    )
    for path in sorted(DB_DIR.glob("*.py")):
        if path.name == "__init__.py":
            continue
        assert not forbidden.search(path.read_text(encoding="utf-8")), path.name


def test_psycopg_imports_only_in_connection_module():
    pattern = re.compile(r"^\s*(?:from|import)\s+psycopg(?:_pool|\.|\s|$)", re.MULTILINE)
    offenders = {
        path.relative_to(APP_DIR).as_posix()
        for path in sorted(APP_DIR.rglob("*.py"))
        if pattern.search(path.read_text(encoding="utf-8"))
    }
    assert offenders <= {"db/connection.py"}


@pytest.mark.parametrize("user_id", ["a", "user_demo_001", "A-b_9", "x" * USER_ID_MAX_CHARS])
def test_validate_user_id_accepts_safe_ids(user_id):
    assert validate_user_id(user_id) == user_id


@pytest.mark.parametrize(
    "user_id",
    [None, 123, "", " ", "bad id", "../evil", "a/b", "é", "x" * (USER_ID_MAX_CHARS + 1)],
)
def test_validate_user_id_rejects_unsafe_ids(user_id):
    with pytest.raises(PointLibraryException) as info:
        validate_user_id(user_id)
    assert info.value.code == "INVALID_USER_ID"
    assert info.value.status_code == 400
    assert len(info.value.details["user_id"]) <= USER_ID_MAX_CHARS


def test_encoded_user_id_escapes_uppercase_letters_only():
    assert _encoded_user_id("Alice_01") == "%41lice_01"
    assert _encoded_user_id("user_demo_001") == "user_demo_001"
    with pytest.raises(PointLibraryException):
        _encoded_user_id("bad id")


def test_legacy_profile_document_converts_nested_payload():
    payload = {
        "user_id": "ignored_top_level",
        "created_at": "root-time",
        "user_profile": {
            "user_id": "ignored_nested",
            "basic_info": {"name": "Alice", "phone": "123", "email": "a@example.com"},
            "education": [{"school": "X"}],
            "skills": ["Python"],
            "honors": ["Award"],
            "job_intention": {"role": "Engineer"},
            "certificates": [],
            "updated_at": "profile-time",
        },
    }
    doc = legacy_profile_document("alice", payload)
    assert doc == {
        "user_id": "alice",
        "name": "Alice",
        "phone": "123",
        "email": "a@example.com",
        "education": [{"school": "X"}],
        "skills": ["Python"],
        "honors": ["Award"],
        "job_intention": {"role": "Engineer"},
        "certificates": [],
    }
    assert "created_at" not in doc and "updated_at" not in doc
    assert set(PROFILE_EXTRA_KEYS) == {
        "job_intention",
        "certificates",
        "self_evaluation",
        "default_scenario",
    }


def test_legacy_profile_document_tolerates_missing_or_non_object_sections():
    assert legacy_profile_document("u1", {}) == {
        "user_id": "u1",
        "name": None,
        "phone": None,
        "email": None,
        "education": [],
        "skills": [],
        "honors": [],
    }
    assert legacy_profile_document("u2", {"user_profile": "bad"})["education"] == []
    doc = legacy_profile_document(
        "u3",
        {"user_profile": {"basic_info": "bad", "skills": None, "self_evaluation": None}},
    )
    assert doc["name"] is None and doc["phone"] is None and doc["email"] is None
    assert doc["skills"] is None
    assert doc["self_evaluation"] is None
    assert "education" in doc and doc["education"] == []
    non_dict = legacy_profile_document("u4", ["not", "a", "dict"])
    assert non_dict["user_id"] == "u4" and non_dict["honors"] == []
