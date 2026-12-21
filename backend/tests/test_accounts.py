"""Tests for the account store and credential service (change user-auth).

Scenarios from .viberigor/changes/user-auth/specs/user-auth/spec.md,
Requirement: 账号存储与凭据安全 / 账号注册（存储与校验部分）.
"""

import json

import bcrypt
import pytest

from app.config import settings
from app.exceptions import FluxCVException, UsernameTaken
from app.services import accounts


def _write_accounts(data):
    path = settings.DATA_DIR / "accounts.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


@pytest.fixture(autouse=True)
def _clean_accounts():
    """conftest gives the whole session one DATA_DIR; start each test clean."""
    path = settings.DATA_DIR / "accounts.json"
    if path.exists():
        path.unlink()
    yield


def _read_accounts():
    path = settings.DATA_DIR / "accounts.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def test_create_account_stores_original_case_and_lowercase_key():
    account = accounts.create_account("Alice_Dev", "super-secret-1")

    stored = _read_accounts()
    assert list(stored.keys()) == ["alice_dev"]
    assert stored["alice_dev"]["username"] == "Alice_Dev"
    assert stored["alice_dev"]["username_lower"] == "alice_dev"
    assert stored["alice_dev"]["user_id"] == account["user_id"]
    assert account["user_id"].startswith("user_")
    assert account["password_version"] == 1
    assert account["active_sessions"] == []
    assert account["is_demo"] is False
    assert account["created_at"]


def test_create_account_stores_bcrypt_hash_not_plaintext():
    accounts.create_account("bob", "super-secret-1")

    stored = _read_accounts()
    assert "super-secret-1" not in json.dumps(stored)
    password_hash = stored["bob"]["password_hash"]
    assert bcrypt.checkpw(b"super-secret-1", password_hash.encode("utf-8"))


def test_duplicate_username_case_folded_raises_taken():
    accounts.create_account("Alice", "super-secret-1")

    with pytest.raises(UsernameTaken) as exc_info:
        accounts.create_account("alice", "another-secret-1")

    assert exc_info.value.status_code == 409
    assert exc_info.value.code == "USERNAME_TAKEN"
    assert list(_read_accounts().keys()) == ["alice"]


def test_user_ids_are_unique_across_accounts():
    first = accounts.create_account("alice", "super-secret-1")
    second = accounts.create_account("Bob", "super-secret-1")

    assert first["user_id"] != second["user_id"]


def test_custom_user_id_and_demo_flag_are_stored():
    account = accounts.create_account(
        "demo", "super-secret-1", user_id="user_demo_showcase", is_demo=True
    )

    assert account["user_id"] == "user_demo_showcase"
    assert account["is_demo"] is True


@pytest.mark.parametrize("username", ["", "a", "ab", "ab-cd", "中文用户名", "a" * 33])
def test_invalid_username_rejected_with_422(username):
    with pytest.raises(FluxCVException) as exc_info:
        accounts.create_account(username, "super-secret-1")

    assert exc_info.value.status_code == 422
    assert _read_accounts() == {}


@pytest.mark.parametrize("password", ["short1!", "a" * 73])
def test_invalid_password_rejected_with_422(password):
    with pytest.raises(FluxCVException) as exc_info:
        accounts.create_account("alice", password)

    assert exc_info.value.status_code == 422
    assert _read_accounts() == {}


def test_password_boundary_72_bytes_ok_and_75_bytes_rejected():
    accounts.create_account("alice", "密" * 24)  # exactly 72 bytes in UTF-8

    assert accounts.find_account_by_username("alice") is not None

    with pytest.raises(FluxCVException) as exc_info:
        accounts.create_account("bob", "密" * 25)  # 75 bytes in UTF-8

    assert exc_info.value.status_code == 422


def test_verify_password_correct_and_wrong():
    accounts.create_account("alice", "super-secret-1")
    account = accounts.find_account_by_username("Alice")

    assert accounts.verify_password(account, "super-secret-1") is True
    assert accounts.verify_password(account, "wrong-password") is False


def test_find_account_by_username_case_insensitive_and_missing():
    accounts.create_account("Alice_Dev", "super-secret-1")

    assert accounts.find_account_by_username("alice_dev") is not None
    assert accounts.find_account_by_username("ALICE_DEV") is not None
    assert accounts.find_account_by_username("nobody") is None


def test_find_account_by_user_id_existing_and_missing():
    account = accounts.create_account("alice", "super-secret-1")

    assert accounts.find_account_by_user_id(account["user_id"]) is not None
    assert accounts.find_account_by_user_id("user_missing") is None


def test_set_password_bumps_version_and_clears_sessions():
    accounts.create_account("alice", "super-secret-1")
    accounts.record_session("alice", "sid-1")
    accounts.record_session("alice", "sid-2")

    accounts.set_password("alice", "new-secret-22")

    account = accounts.find_account_by_username("alice")
    assert account["password_version"] == 2
    assert account["active_sessions"] == []
    assert accounts.verify_password(account, "new-secret-22") is True
    assert accounts.verify_password(account, "super-secret-1") is False


def test_record_and_remove_session():
    accounts.create_account("alice", "super-secret-1")

    accounts.record_session("alice", "sid-1")
    assert accounts.find_account_by_username("alice")["active_sessions"] == ["sid-1"]

    accounts.remove_session("alice", "sid-1")
    assert accounts.find_account_by_username("alice")["active_sessions"] == []


def test_missing_accounts_file_means_no_accounts():
    assert accounts.find_account_by_username("alice") is None
    assert accounts.find_account_by_user_id("user_x") is None
