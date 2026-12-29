"""Tests for the account store and credential service (change user-auth).

Scenarios from .viberigor/changes/user-auth/specs/user-auth/spec.md,
Requirement: 账号存储与凭据安全 / 账号注册（存储与校验部分）.
Storage moved to PostgreSQL in change postgres-storage (task 2.2).
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import threading

import bcrypt
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.db.connection import get_connection
from app.exceptions import FluxCVException, UsernameTaken
from app.main import app
from app.services import accounts, credits
from db_helpers import account_rows, credit_transaction_rows, wallet_rows

PASSWORD = "super-secret-1"


def test_accounts_module_has_no_file_storage_helpers():
    for name in (
        "ACCOUNTS_FILENAME",
        "_accounts_path",
        "_load_accounts",
        "_save_accounts",
    ):
        assert not hasattr(accounts, name), name


def test_create_account_stores_original_case_and_lowercase_key():
    account = accounts.create_account("Alice_Dev", PASSWORD)

    rows = account_rows()
    assert len(rows) == 1
    row = rows[0]
    assert row["username_lower"] == "alice_dev"
    assert row["username"] == "Alice_Dev"
    assert row["user_id"] == account["user_id"]
    assert row["username"] == account["username"]
    assert row["password_version"] == 1 == account["password_version"]
    assert row["active_sessions"] == [] == account["active_sessions"]
    assert row["is_demo"] is False is account["is_demo"]
    assert row["status"] == "active" == account["status"]
    assert row["disabled_at"] is None
    assert account["disabled_at"] is None
    assert row["disabled_reason"] is None
    assert account["disabled_reason"] is None
    assert account["user_id"].startswith("user_")
    assert isinstance(row["created_at"], datetime)
    assert datetime.fromisoformat(account["created_at"]).tzinfo is not None


def test_create_account_stores_bcrypt_hash_not_plaintext():
    accounts.create_account("bob", PASSWORD)

    row = account_rows()[0]
    assert PASSWORD not in str(row)
    assert row["password_hash"] != PASSWORD
    assert bcrypt.checkpw(PASSWORD.encode("utf-8"), row["password_hash"].encode("utf-8"))


def test_duplicate_username_case_folded_raises_taken():
    first = accounts.create_account("Alice", PASSWORD)

    with pytest.raises(UsernameTaken) as exc_info:
        accounts.create_account("alice", "another-secret-1")

    assert exc_info.value.status_code == 409
    assert exc_info.value.code == "USERNAME_TAKEN"
    rows = account_rows()
    assert [row["username_lower"] for row in rows] == ["alice"]
    assert rows[0]["user_id"] == first["user_id"]


def test_user_ids_are_unique_across_accounts():
    first = accounts.create_account("alice", PASSWORD)
    second = accounts.create_account("Bob", PASSWORD)

    assert first["user_id"] != second["user_id"]
    assert {row["user_id"] for row in account_rows()} == {
        first["user_id"],
        second["user_id"],
    }


def test_custom_user_id_and_demo_flag_are_stored():
    account = accounts.create_account(
        "demo", PASSWORD, user_id="user_demo_showcase", is_demo=True
    )

    assert account["user_id"] == "user_demo_showcase"
    assert account["is_demo"] is True
    row = account_rows()[0]
    assert row["user_id"] == "user_demo_showcase"
    assert row["is_demo"] is True


def test_explicit_user_id_collision_raises_internal_error_not_409():
    first = accounts.create_account("alice", PASSWORD, user_id="user_fixed")

    with pytest.raises(RuntimeError) as exc_info:
        accounts.create_account("Bob", PASSWORD, user_id="user_fixed")

    assert not isinstance(exc_info.value, UsernameTaken)
    assert not isinstance(exc_info.value, FluxCVException)
    rows = account_rows()
    assert [row["username_lower"] for row in rows] == ["alice"]
    assert rows[0]["user_id"] == first["user_id"]


def test_generated_user_id_collision_retries_once_and_succeeds(monkeypatch):
    accounts.create_account("alice", PASSWORD, user_id="user_collision")
    generated = iter(["user_collision", "user_fresh"])
    monkeypatch.setattr(accounts, "_generate_user_id", lambda: next(generated))

    second = accounts.create_account("Bob", PASSWORD)

    assert second["user_id"] == "user_fresh"
    assert len(account_rows()) == 2
    assert {row["user_id"] for row in account_rows()} == {
        "user_collision",
        "user_fresh",
    }


def test_generated_user_id_collision_twice_raises_internal_error(monkeypatch):
    accounts.create_account("alice", PASSWORD, user_id="user_collision")
    monkeypatch.setattr(accounts, "_generate_user_id", lambda: "user_collision")

    with pytest.raises(RuntimeError) as exc_info:
        accounts.create_account("Bob", PASSWORD)

    assert not isinstance(exc_info.value, UsernameTaken)
    rows = account_rows()
    assert [row["username_lower"] for row in rows] == ["alice"]


@pytest.mark.parametrize("username", ["", "a", "ab", "ab-cd", "中文用户名", "a" * 33])
def test_invalid_username_rejected_with_422(username):
    with pytest.raises(FluxCVException) as exc_info:
        accounts.create_account(username, PASSWORD)

    assert exc_info.value.status_code == 422
    assert account_rows() == []


@pytest.mark.parametrize("password", ["short1!", "a" * 73])
def test_invalid_password_rejected_with_422(password):
    with pytest.raises(FluxCVException) as exc_info:
        accounts.create_account("alice", password)

    assert exc_info.value.status_code == 422
    assert account_rows() == []


def test_password_boundary_72_bytes_ok_and_75_bytes_rejected():
    accounts.create_account("alice", "密" * 24)  # exactly 72 bytes in UTF-8

    assert accounts.find_account_by_username("alice") is not None

    with pytest.raises(FluxCVException) as exc_info:
        accounts.create_account("bob", "密" * 25)  # 75 bytes in UTF-8

    assert exc_info.value.status_code == 422
    assert [row["username_lower"] for row in account_rows()] == ["alice"]


def test_verify_password_correct_and_wrong():
    accounts.create_account("alice", PASSWORD)
    account = accounts.find_account_by_username("Alice")

    assert accounts.verify_password(account, PASSWORD) is True
    assert accounts.verify_password(account, "wrong-password") is False


def test_find_account_by_username_case_insensitive_and_missing():
    accounts.create_account("Alice_Dev", PASSWORD)

    assert accounts.find_account_by_username("alice_dev") is not None
    assert accounts.find_account_by_username("ALICE_DEV") is not None
    assert accounts.find_account_by_username("nobody") is None
    assert accounts.find_account_by_username(None) is None


def test_find_account_by_user_id_existing_and_missing():
    account = accounts.create_account("alice", PASSWORD)

    assert accounts.find_account_by_user_id(account["user_id"]) is not None
    assert accounts.find_account_by_user_id("user_missing") is None
    assert accounts.find_account_by_user_id(None) is None


def test_set_password_bumps_version_and_clears_sessions():
    accounts.create_account("alice", PASSWORD)
    accounts.record_session("alice", "sid-1")
    accounts.record_session("alice", "sid-2")

    accounts.set_password("alice", "new-secret-22")

    account = accounts.find_account_by_username("alice")
    assert account["password_version"] == 2
    assert account["active_sessions"] == []
    assert accounts.verify_password(account, "new-secret-22") is True
    assert accounts.verify_password(account, PASSWORD) is False
    row = account_rows()[0]
    assert row["password_version"] == 2
    assert row["active_sessions"] == []


def test_set_password_missing_account_returns_none():
    assert accounts.set_password("nobody", "new-secret-22") is None
    assert account_rows() == []


def test_record_and_remove_session():
    accounts.create_account("alice", PASSWORD)

    accounts.record_session("alice", "sid-1")
    accounts.record_session("alice", "sid-1")
    accounts.record_session("nobody", "sid-x")
    assert accounts.find_account_by_username("alice")["active_sessions"] == ["sid-1"]
    assert account_rows()[0]["active_sessions"] == ["sid-1"]

    accounts.record_session("alice", "sid-2")
    assert accounts.find_account_by_username("alice")["active_sessions"] == [
        "sid-1",
        "sid-2",
    ]

    accounts.remove_session("alice", "sid-1")
    accounts.remove_session("alice", "sid-1")
    accounts.remove_session("nobody", "sid-2")
    assert accounts.find_account_by_username("alice")["active_sessions"] == ["sid-2"]
    assert account_rows()[0]["active_sessions"] == ["sid-2"]


def test_empty_accounts_table_means_no_accounts():
    assert accounts.find_account_by_username("alice") is None
    assert accounts.find_account_by_user_id("user_x") is None


def test_ensure_demo_account_idempotent_syncs_only_demo_flag_and_hash(monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_DEMO_ACCOUNT_ENABLED", True)
    monkeypatch.setattr(settings, "FLUXCV_DEMO_ACCOUNT_PASSWORD", "demo-pass-1")
    accounts.ensure_demo_account()
    accounts.ensure_demo_account()

    row = account_rows()[0]
    assert row["username_lower"] == "demo"
    assert row["username"] == "demo"
    assert row["user_id"] == accounts.DEMO_USER_ID
    assert row["is_demo"] is True
    original_hash = row["password_hash"]
    assert accounts.verify_password(
        accounts.find_account_by_username("demo"), "demo-pass-1"
    )

    accounts.record_session("demo", "sid-keep")
    with get_connection() as connection:
        connection.execute(
            "UPDATE accounts SET is_demo = false WHERE username_lower = 'demo'"
        )
    accounts.ensure_demo_account()
    row = account_rows()[0]
    assert row["is_demo"] is True
    assert row["password_hash"] == original_hash
    assert row["user_id"] == accounts.DEMO_USER_ID
    assert row["password_version"] == 1
    assert row["active_sessions"] == ["sid-keep"]

    monkeypatch.setattr(settings, "FLUXCV_DEMO_ACCOUNT_PASSWORD", "demo-pass-2")
    accounts.ensure_demo_account()
    row = account_rows()[0]
    assert row["password_hash"] != original_hash
    assert row["user_id"] == accounts.DEMO_USER_ID
    assert row["username_lower"] == "demo"
    assert row["password_version"] == 1
    assert row["active_sessions"] == ["sid-keep"]
    account = accounts.find_account_by_username("demo")
    assert accounts.verify_password(account, "demo-pass-2") is True
    assert accounts.verify_password(account, "demo-pass-1") is False


def test_ensure_demo_account_concurrent_startups_insert_once(monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_DEMO_ACCOUNT_ENABLED", True)
    monkeypatch.setattr(settings, "FLUXCV_DEMO_ACCOUNT_PASSWORD", "demo-pass-1")
    barrier = threading.Barrier(2)
    original_hashpw = accounts.bcrypt.hashpw

    def hashpw_after_both_selected(password, salt):
        barrier.wait(timeout=10)
        return original_hashpw(password, salt)

    monkeypatch.setattr(accounts.bcrypt, "hashpw", hashpw_after_both_selected)
    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(accounts.ensure_demo_account) for _ in range(2)]
        for future in futures:
            future.result(timeout=20)

    rows = account_rows()
    assert len(rows) == 1
    assert rows[0]["username_lower"] == "demo" and rows[0]["is_demo"] is True
    assert accounts.verify_password(
        accounts.find_account_by_username("demo"), "demo-pass-1"
    )


def test_legacy_profile_delete_route_does_not_touch_credits(auth_user):
    uid = auth_user["user_id"]
    token = auth_user["token"]
    credits.get_balance(uid)
    with get_connection() as connection:
        connection.execute(
            "INSERT INTO user_profiles (user_id, profile) "
            "VALUES (%s, '{\"name\": \"keep\"}'::jsonb)",
            (uid,),
        )

    raw_client = TestClient(app, headers={"Authorization": f"Bearer {token}"})
    response = raw_client.delete(f"/api/profile/{uid}")

    assert response.status_code == 200
    assert response.json() == {"success": True, "user_id": uid}
    with get_connection() as connection:
        assert connection.execute(
            "SELECT count(*) AS count FROM user_profiles WHERE user_id = %s",
            (uid,),
        ).fetchone()["count"] == 0
    assert [(row["user_id"], row["balance"]) for row in wallet_rows()] == [
        (uid, 100)
    ]
    assert [row["action"] for row in credit_transaction_rows(uid)] == [
        "signup"
    ]
