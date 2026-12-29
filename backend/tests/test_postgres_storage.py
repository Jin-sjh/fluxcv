"""PostgreSQL storage layer tests and module-boundary checks."""

import asyncio
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import database
from app.config import settings
from app.database import Database
from app.main import app
from app.services import accounts, credits, llm_usage
from app.db.connection import close_database, get_connection
from app.db.documents import PROFILE_EXTRA_KEYS, legacy_profile_document
from app.db.ids import USER_ID_MAX_CHARS, _encoded_user_id, validate_user_id
from app.exceptions import PointLibraryException
from db_helpers import (
    backup_rows,
    business_digest,
    credit_transaction_rows,
    point_library_row,
    profile_documents,
    resume_row,
    usage_rows,
    wallet_rows,
)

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


def test_database_reexports_helpers_and_removed_file_storage_globals():
    assert database.validate_user_id is validate_user_id
    assert database._encoded_user_id is _encoded_user_id
    assert database.USER_ID_MAX_CHARS == USER_ID_MAX_CHARS
    assert database.PROFILE_EXTRA_KEYS == PROFILE_EXTRA_KEYS
    assert database.DATA_DIR == settings.DATA_DIR
    for removed in (
        "_memory_storage",
        "_load_all_data",
        "_save_user_data",
        "_legacy_user_path",
        "_point_library_path",
        "_resumes_path",
        "_atomic_write_json",
        "supabase",
    ):
        assert not hasattr(database, removed), removed
    assert not hasattr(Database, "list_point_library_backups")


def test_profile_document_roundtrips_exact_values():
    uid = "user_exact_roundtrip"
    document = {
        "user_id": uid,
        "name": None,
        "phone": None,
        "email": None,
        "education": [],
        "skills": None,
        "honors": [],
        "created_at": 123,
        "updated_at": {"x": 1},
    }
    assert Database.store_profile_document(uid, document) is True
    assert asyncio.run(Database.get_profile(uid)) == document
    stored = profile_documents()[uid]
    assert stored == document
    assert stored["created_at"] == 123 and stored["updated_at"] == {"x": 1}


@pytest.mark.parametrize("bad_id", ["../evil", "a/b", "bad id", "", "x" * 65])
def test_profile_writes_reject_invalid_user_id_without_writing(bad_id):
    with pytest.raises(PointLibraryException) as info:
        Database.store_profile_document(bad_id, {"name": "x"})
    assert info.value.code == "INVALID_USER_ID"
    with pytest.raises(PointLibraryException) as info:
        asyncio.run(Database.create_or_update_profile(bad_id, {"name": "x"}))
    assert info.value.code == "INVALID_USER_ID"
    assert profile_documents() == {}


def test_get_all_profiles_is_sorted_by_user_id():
    for uid in ("user_c", "user_a", "user_b"):
        assert asyncio.run(
            Database.create_or_update_profile(
                uid,
                {
                    "name": uid,
                    "phone": "",
                    "email": "",
                    "education": [],
                    "skills": [],
                    "honors": [],
                },
            )
        )
    assert asyncio.run(Database.get_all_profiles()) == [
        {"user_id": "user_a"},
        {"user_id": "user_b"},
        {"user_id": "user_c"},
    ]


def test_point_library_crud_and_failed_write_keeps_old_row():
    uid = "user_point_crud"
    assert Database.load_point_library(uid) is None
    Database.save_point_library(uid, {"user_id": uid, "version": 1})
    assert Database.load_point_library(uid) == {"user_id": uid, "version": 1}
    assert point_library_row(uid)["data"] == {"user_id": uid, "version": 1}
    with pytest.raises(Exception):
        Database.save_point_library(uid, {"user_id": uid, "bad": object()})
    assert Database.load_point_library(uid) == {"user_id": uid, "version": 1}
    assert Database.delete_point_library(uid) is True
    assert Database.load_point_library(uid) is None
    assert point_library_row(uid) is None
    assert Database.delete_point_library(uid) is False


def test_resume_snapshot_crud_and_failed_write_keeps_old_row():
    uid = "user_resume_crud"
    assert Database.load_resumes(uid) is None
    Database.save_resumes(uid, {"user_id": uid, "schema_version": 1, "resumes": {}})
    assert Database.load_resumes(uid) == {
        "user_id": uid,
        "schema_version": 1,
        "resumes": {},
    }
    assert resume_row(uid)["data"]["schema_version"] == 1
    with pytest.raises(Exception):
        Database.save_resumes(uid, {"user_id": uid, "bad": object()})
    assert Database.load_resumes(uid) == {
        "user_id": uid,
        "schema_version": 1,
        "resumes": {},
    }
    assert Database.delete_resumes(uid) is True
    assert Database.load_resumes(uid) is None
    assert resume_row(uid) is None
    assert Database.delete_resumes(uid) is False


@pytest.mark.parametrize(
    "operation",
    [
        lambda uid: Database.load_point_library(uid),
        lambda uid: Database.save_point_library(uid, {}),
        lambda uid: Database.backup_point_library(uid),
        lambda uid: Database.delete_point_library(uid),
        lambda uid: Database.load_resumes(uid),
        lambda uid: Database.save_resumes(uid, {}),
        lambda uid: Database.delete_resumes(uid),
    ],
)
def test_storage_operations_reject_invalid_user_id(operation):
    with pytest.raises(PointLibraryException) as info:
        operation("../escape")
    assert info.value.code == "INVALID_USER_ID"


def test_case_variant_point_libraries_are_isolated():
    upper = "UserCasePoint"
    lower = upper.lower()
    Database.save_point_library(upper, {"user_id": upper, "marker": "upper"})
    assert Database.load_point_library(lower) is None
    Database.save_point_library(lower, {"user_id": lower, "marker": "lower"})
    assert Database.load_point_library(upper)["marker"] == "upper"
    assert Database.load_point_library(lower)["marker"] == "lower"
    assert Database.delete_point_library(upper) is True
    assert Database.load_point_library(upper) is None
    assert Database.load_point_library(lower)["marker"] == "lower"


def test_backup_point_library_uses_encoded_name_and_retries_collisions(monkeypatch):
    uid = "UserAliceBackup"
    encoded = _encoded_user_id(uid)
    stamp = "20260101T000000000000Z"
    monkeypatch.setattr(database, "_backup_stamp", lambda: stamp)

    assert Database.backup_point_library(uid) is None
    Database.save_point_library(uid, {"user_id": uid, "marker": "snapshot"})

    names = [Database.backup_point_library(uid) for _ in range(5)]
    assert names == [
        f"{encoded}-{stamp}.json",
        f"{encoded}-{stamp}-2.json",
        f"{encoded}-{stamp}-3.json",
        f"{encoded}-{stamp}-4.json",
        f"{encoded}-{stamp}-5.json",
    ]
    rows = backup_rows(uid)
    assert len(rows) == 5
    assert {row["name"] for row in rows} == set(names)
    assert all(row["data"] == {"user_id": uid, "marker": "snapshot"} for row in rows)

    with pytest.raises(OSError):
        Database.backup_point_library(uid)
    assert len(backup_rows(uid)) == 5


def test_backup_point_library_converts_database_errors_to_oserror_without_insert(monkeypatch):
    uid = "user_backup_fail"
    Database.save_point_library(uid, {"user_id": uid})
    original_jsonb = database.jsonb

    def failing_jsonb(value):
        raise RuntimeError("serialize failed")

    monkeypatch.setattr(database, "jsonb", failing_jsonb)
    with pytest.raises(OSError) as info:
        Database.backup_point_library(uid)
    assert "serialize failed" in str(info.value)
    assert backup_rows(uid) == []
    monkeypatch.setattr(database, "jsonb", original_jsonb)

    def failing_connection():
        raise RuntimeError("database unavailable")

    monkeypatch.setattr(database, "get_connection", failing_connection)
    with pytest.raises(OSError) as info:
        Database.backup_point_library(uid)
    assert "database unavailable" in str(info.value)
    assert backup_rows(uid) == []


def _store_user_rows(uid: str):
    Database.store_profile_document(
        uid,
        {
            "user_id": uid,
            "name": "N",
            "phone": "",
            "email": "",
            "education": [],
            "skills": [],
            "honors": [],
        },
    )
    Database.save_point_library(uid, {"user_id": uid})
    Database.save_resumes(uid, {"schema_version": 1, "user_id": uid, "resumes": {}})


def _insert_account(username: str, user_id: str):
    with get_connection() as connection:
        connection.execute(
            "INSERT INTO accounts (username_lower, username, user_id, password_hash, "
            "created_at) VALUES (%s, %s, %s, %s, now())",
            (username.lower(), username, user_id, "hash"),
        )


def test_delete_user_invalid_id_warns_returns_true_and_changes_nothing(caplog):
    uid = "user_delete_keep"
    _store_user_rows(uid)
    before = business_digest()
    with caplog.at_level("WARNING"):
        result = asyncio.run(Database.delete_user("../evil"))
    assert result is True
    assert "ignored invalid user id" in caplog.text
    assert business_digest() == before


def test_delete_user_removes_owned_rows_but_keeps_backups_and_accounts():
    uid = "user_delete_owned"
    _store_user_rows(uid)
    Database.backup_point_library(uid)
    _insert_account("DeleteOwned", uid)
    assert len(backup_rows(uid)) == 1

    result = asyncio.run(Database.delete_user(uid))

    assert result is True
    assert profile_documents() == {}
    assert point_library_row(uid) is None
    assert resume_row(uid) is None
    assert len(backup_rows(uid)) == 1
    with get_connection() as connection:
        account = connection.execute(
            "SELECT user_id FROM accounts WHERE user_id = %s", (uid,)
        ).fetchone()
    assert account is not None and account["user_id"] == uid


@pytest.mark.parametrize(
    "failing_table", ["user_profiles", "point_libraries", "resume_snapshots"]
)
def test_delete_user_isolates_single_table_failure(monkeypatch, failing_table):
    uid = f"user_delete_{failing_table}"
    _store_user_rows(uid)
    original = database._delete_json_document

    def maybe_fail(table, key_column, key):
        if table == failing_table:
            raise RuntimeError(f"{table} failed")
        return original(table, key_column, key)

    monkeypatch.setattr(database, "_delete_json_document", maybe_fail)
    assert asyncio.run(Database.delete_user(uid)) is True

    assert (profile_documents() == {}) is (failing_table != "user_profiles")
    assert (point_library_row(uid) is None) is (failing_table != "point_libraries")
    assert (resume_row(uid) is None) is (failing_table != "resume_snapshots")


def test_chat_session_upserts_by_session_id():
    session_id = "user_chat_upsert"
    assert asyncio.run(Database.get_chat_session(session_id)) is None
    assert asyncio.run(
        Database.save_chat_session(session_id, [{"role": "user", "content": "hi"}])
    ) is True
    assert asyncio.run(Database.get_chat_session(session_id)) == [
        {"role": "user", "content": "hi"}
    ]
    assert asyncio.run(
        Database.save_chat_session(session_id, [{"role": "user", "content": "updated"}])
    ) is True
    assert asyncio.run(Database.get_chat_session(session_id)) == [
        {"role": "user", "content": "updated"}
    ]
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT session_id FROM chat_sessions WHERE session_id = %s", (session_id,)
        ).fetchall()
    assert len(rows) == 1


def _usage_row(**overrides):
    row = {
        "time": datetime.now(timezone.utc),
        "purpose": "chat",
        "model": "model-a",
        "attempts": 1,
        "outcome": "success",
        "prompt_tokens": 10,
        "completion_tokens": 5,
        "tokens_estimated": False,
        "total_tokens": 15,
        "reasoning_tokens": 0,
        "cached_tokens": 0,
        "latency_ms": 120,
        "provider": "provider-a",
        "outcome_reason": None,
        "cost": 0.01,
        "currency": "USD",
    }
    row.update(overrides)
    return row


def test_insert_and_summarize_llm_usage(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "DATA_DIR", tmp_path)
    (tmp_path / "llm_usage.jsonl").write_text(
        '{"purpose":"chat","prompt_tokens":999,"completion_tokens":999}\n',
        encoding="utf-8",
    )
    database.insert_llm_usage(_usage_row())
    database.insert_llm_usage(_usage_row(prompt_tokens=20, completion_tokens=7))
    database.insert_llm_usage(
        _usage_row(
            purpose="gap_fill",
            prompt_tokens=4,
            completion_tokens=2,
            outcome="failure",
            outcome_reason="timeout",
            tokens_estimated=True,
        )
    )
    rows = usage_rows()
    assert len(rows) == 3
    assert rows[0]["purpose"] == "chat" and rows[0]["prompt_tokens"] == 10
    assert rows[2]["outcome"] == "failure" and rows[2]["outcome_reason"] == "timeout"
    assert rows[2]["tokens_estimated"] is True

    assert Database.summarize_llm_usage() == {
        "calls": 3,
        "prompt_tokens": 34,
        "completion_tokens": 14,
    }
    assert Database.summarize_llm_usage("chat") == {
        "calls": 2,
        "prompt_tokens": 30,
        "completion_tokens": 12,
    }
    assert Database.summarize_llm_usage("missing") == {
        "calls": 0,
        "prompt_tokens": 0,
        "completion_tokens": 0,
    }


def test_insert_and_summarize_llm_usage_empty_table():
    assert database.summarize_llm_usage() == {
        "calls": 0,
        "prompt_tokens": 0,
        "completion_tokens": 0,
    }
    assert Database.summarize_llm_usage("chat") == {
        "calls": 0,
        "prompt_tokens": 0,
        "completion_tokens": 0,
    }


def _data_tree(root: Path):
    if not root.exists():
        return []
    return sorted(
        (path.relative_to(root).as_posix(), path.read_bytes())
        for path in root.rglob("*")
        if path.is_file()
    )


def test_runtime_storage_writes_no_legacy_files():
    uid = "user_no_legacy_files"
    data_dir = Path(settings.DATA_DIR)
    before = _data_tree(data_dir)

    _store_user_rows(uid)
    asyncio.run(Database.save_chat_session("user_no_legacy_files", []))
    Database.backup_point_library(uid)
    database.insert_llm_usage(_usage_row())
    _insert_account("NoLegacyCredit", uid)
    credits.ensure_can_call(uid)
    credits.adjust_user_credits(uid, 5, "legacy file check")
    assert wallet_rows()[0]["balance"] == 105
    assert [row["action"] for row in credit_transaction_rows(uid)] == [
        "signup",
        "admin_adjust",
    ]
    asyncio.run(Database.delete_user(uid))

    assert _data_tree(data_dir) == before
    assert not (data_dir / "user_no_legacy_files.json").exists()
    assert not (data_dir / "point_library" / "user_no_legacy_files.json").exists()
    assert not (data_dir / "resumes" / "user_no_legacy_files.json").exists()
    if "llm_usage.jsonl" not in {name for name, _ in before}:
        assert not (data_dir / "llm_usage.jsonl").exists()


def test_api_writes_store_only_in_database_not_legacy_files(client):
    data_dir = Path(settings.DATA_DIR)
    raw_client = TestClient(app)
    registered = raw_client.post(
        "/api/auth/register",
        json={"username": "api_legacy_check", "password": "super-secret-1"},
    )
    assert registered.status_code == 201, registered.text
    uid = registered.json()["user_id"]
    auth_client = TestClient(
        app, headers={"Authorization": f"Bearer {registered.json()['token']}"}
    )
    before = _data_tree(data_dir)

    profile = auth_client.post(
        f"/api/profile/{uid}",
        json={
            "user_id": uid,
            "basic_info": {"name": "接口", "phone": "", "email": ""},
            "education": [],
            "skills": ["Python"],
            "honors": [],
        },
    )
    assert profile.status_code == 200, profile.text
    project = auth_client.post(
        f"/api/points/{uid}/projects", json={"name": "接口项目"}
    )
    assert project.status_code == 200, project.text
    project_id = project.json()["id"]
    point = auth_client.post(
        f"/api/points/{uid}",
        json={"project_id": project_id, "line": "整理需求", "tags": ["Python"]},
    )
    assert point.status_code == 200, point.text
    legacy = Database.load_point_library(uid)
    point_id = point.json()["id"]
    legacy["points"][point_id]["tags"] = ["数据驱动"]
    legacy["history"][point_id][0]["snapshot"]["tags"] = ["数据驱动"]
    Database.save_point_library(uid, legacy)
    preview = auth_client.post(f"/api/tags/{uid}/migration/preview")
    assert preview.status_code == 200, preview.text
    confirmed = auth_client.post(
        f"/api/tags/{uid}/migration/confirm",
        json={"fingerprint": preview.json()["fingerprint"]},
    )
    assert confirmed.status_code == 200, confirmed.text
    snapshot = auth_client.post(
        f"/api/resumes/{uid}",
        json={"title": "接口简历", "scenario": "campus_recruit", "selection": []},
    )
    assert snapshot.status_code == 201, snapshot.text
    asyncio.run(
        Database.save_chat_session(
            "api-chat-session", {"user_id": uid, "messages": []}
        )
    )
    llm_usage.record(
        purpose="resume_selection",
        model="gpt-4o-mini",
        attempts=1,
        outcome="ok",
        prompt_tokens=1,
        completion_tokens=1,
    )
    balance = auth_client.get("/api/credits/balance")
    assert balance.status_code == 200, balance.text
    assert balance.json() == {"balance": 100, "exempt": False}
    adjusted = client.post(
        "/api/admin/credits/adjust",
        json={"user_id": uid, "delta": 5, "reason": "legacy file check"},
    )
    assert adjusted.status_code == 200, adjusted.text

    assert profile_documents()[uid]["name"] == "接口"
    assert point_library_row(uid) is not None
    assert backup_rows(uid) and backup_rows(uid)[0]["name"].endswith(".json")
    assert resume_row(uid) is not None
    assert usage_rows()
    assert [(row["user_id"], row["balance"]) for row in wallet_rows()] == [
        (uid, 105)
    ]
    assert [row["action"] for row in credit_transaction_rows(uid)] == [
        "signup",
        "admin_adjust",
    ]
    assert _data_tree(data_dir) == before
    for forbidden in ("accounts.json", f"{uid}.json", "llm_usage.jsonl"):
        assert not (data_dir / forbidden).exists(), forbidden
    assert not (data_dir / "point_library").exists()
    assert not (data_dir / "resumes").exists()
    if data_dir.exists():
        assert list(data_dir.glob("user_*.json")) == []


def test_api_data_persists_after_pool_restart(auth_client, uid):
    profile_payload = {
        "user_id": uid,
        "basic_info": {"name": "重启用户", "phone": "13800000000", "email": "r@example.com"},
        "education": [{"school": "某大学", "major": "计算机"}],
        "skills": ["Python", "SQL"],
        "honors": ["一等奖"],
    }
    assert auth_client.post(f"/api/profile/{uid}", json=profile_payload).status_code == 200
    project = auth_client.post(
        f"/api/points/{uid}/projects", json={"name": "重启项目", "type": "campus"}
    )
    assert project.status_code == 200, project.text
    project_id = project.json()["id"]
    point = auth_client.post(
        f"/api/points/{uid}",
        json={"project_id": project_id, "line": "实现持久化", "tags": ["PostgreSQL"]},
    )
    assert point.status_code == 200, point.text
    snapshot = auth_client.post(
        f"/api/resumes/{uid}",
        json={"title": "重启简历", "scenario": "campus_recruit", "selection": []},
    )
    assert snapshot.status_code == 201, snapshot.text
    chat_id = "restart-chat-session"
    chat_payload = {"user_id": uid, "messages": [{"role": "user", "content": "hello"}]}
    assert asyncio.run(Database.save_chat_session(chat_id, chat_payload)) is True

    profile_before = auth_client.get(f"/api/profile/{uid}").json()
    points_before = auth_client.get(f"/api/points/{uid}").json()
    resumes_before = auth_client.get(f"/api/resumes/{uid}").json()
    chat_before = asyncio.run(Database.get_chat_session(chat_id))
    assert points_before and resumes_before and chat_before == chat_payload

    close_database()

    assert auth_client.get(f"/api/profile/{uid}").json() == profile_before
    assert auth_client.get(f"/api/points/{uid}").json() == points_before
    assert auth_client.get(f"/api/resumes/{uid}").json() == resumes_before
    assert asyncio.run(Database.get_chat_session(chat_id)) == chat_before
    assert profile_documents()[uid]["name"] == "重启用户"
    assert point_library_row(uid) is not None
    assert resume_row(uid) is not None


def test_account_governance_persists_after_pool_restart():
    held = accounts.create_account("held_acct", "super-secret-1")
    gone = accounts.create_account("gone_acct", "super-secret-1")
    accounts.record_session("held_acct", "sid-held")
    disabled = accounts.disable_account(held["user_id"], "policy hold")
    deleted = accounts.delete_account(gone["user_id"], "user request")
    assert disabled["changed"] is True
    assert deleted["changed"] is True

    close_database()

    reloaded = accounts.find_account_by_username("held_acct")
    assert reloaded["user_id"] == held["user_id"]
    assert reloaded["status"] == "disabled"
    assert reloaded["disabled_at"] == disabled["account"]["disabled_at"]
    assert reloaded["disabled_reason"] == "policy hold"
    assert reloaded["active_sessions"] == []
    assert accounts.find_account_by_username("gone_acct") is None
    assert accounts.find_account_by_user_id(gone["user_id"]) is None
    events = accounts.list_account_events(limit=50)
    triples = [(event["user_id"], event["action"], event["reason"]) for event in events]
    assert (held["user_id"], "disable", "policy hold") in triples
    assert (gone["user_id"], "delete", "user request") in triples


def test_credit_data_persists_after_pool_restart():
    user = accounts.create_account("credit_restart", "super-secret-1")
    uid = user["user_id"]
    assert credits.get_balance(uid) == {"balance": 100, "exempt": False}
    credits.record_usage_and_charge(
        user_id=uid,
        usage_row=_usage_row(
            purpose="resume_selection",
            outcome="ok",
            prompt_tokens=1200,
            completion_tokens=1300,
            total_tokens=2500,
        ),
    )
    usage_id = usage_rows()[0]["id"]
    before_balance = credits.get_balance(uid)
    before_transactions = credits.list_credit_transactions(user_id=uid, limit=200)
    assert before_balance == {"balance": 97, "exempt": False}
    usage_tx = next(
        tx for tx in before_transactions["transactions"] if tx["action"] == "usage"
    )
    assert usage_tx["delta"] == -3
    assert usage_tx["balance_after"] == 97
    assert usage_tx["purpose"] == "resume_selection"
    assert usage_tx["model"] == "model-a"
    assert usage_tx["total_tokens"] == 2500
    assert usage_tx["usage_event_id"] == usage_id

    close_database()

    assert credits.get_balance(uid) == before_balance
    assert credits.list_credit_transactions(user_id=uid, limit=200) == before_transactions
    assert [(row["user_id"], row["balance"]) for row in wallet_rows()] == [(uid, 97)]
    raw_rows = credit_transaction_rows(uid)
    assert [row["action"] for row in raw_rows] == ["signup", "usage"]
    assert raw_rows[1]["usage_event_id"] == usage_id
