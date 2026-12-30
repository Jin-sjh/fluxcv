"""
JSONB sanitization for PostgreSQL writes.

PostgreSQL's jsonb type rejects NUL (\\u0000) and lone UTF-16 surrogates inside
JSON strings. Both can appear in uploaded resume text (.pdf/.docx/.txt/.md),
user profile fields, chat messages, etc. Sanitize at the single jsonb()
boundary in app/db/connection.py so every JSONB write is covered.
"""

import pytest

from app.db.connection import get_connection, jsonb


def _rejects(value: str) -> bool:
    """Return True if PostgreSQL rejects this string inside a JSONB parameter."""
    try:
        with get_connection() as conn:
            conn.execute("SELECT %s::jsonb", (jsonb({"v": value}),)).fetchone()
        return False
    except Exception:
        return True


def test_jsonb_accepts_real_resume_nul_text():
    text = "选 Eos Editors\u0000 其他内容"
    assert _rejects(text) is False
    with get_connection() as conn:
        row = conn.execute(
            "SELECT (%s::jsonb)->>'v' AS v", (jsonb({"v": text}),)
        ).fetchone()
    assert row["v"] == "选 Eos Editors 其他内容"


def test_jsonb_sanitizes_nested_structures():
    payload = {
        "text": "A\u0000B",
        "items": [{"line": "C\ud800D", "ok": "正常"}, None, 42, True],
        "meta": {"key\u0000": "value\udfff"},
    }
    with get_connection() as conn:
        row = conn.execute(
            "SELECT %s::jsonb AS data", (jsonb(payload),)
        ).fetchone()
    data = row["data"]
    assert data["text"] == "AB"
    assert data["items"][0]["line"] == "CD"
    assert data["items"][0]["ok"] == "正常"
    assert data["items"][2:] == [42, True]
    assert data["meta"] == {"key": "value"}
