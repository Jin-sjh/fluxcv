"""Purpose table: defaults, environment overrides and validation."""

import pytest

from app.services.llm_purposes import PURPOSES, UnknownPurposeError, get_purpose

ALL = [
    "resume_selection", "gap_fill", "point_tagging", "experience_structuring",
    "resume_import", "connection_test",
]
RETIRED = ["jd_analysis", "gap_star", "semantic_match", "resume_tailor", "optimization"]


def test_table_has_exactly_the_five_purposes():
    assert sorted(PURPOSES) == sorted(ALL)


def test_defaults_match_current_behaviour():
    p = get_purpose("resume_selection")
    assert (p.timeout, p.max_attempts, p.model) == (45, 2, "instructor")
    p = get_purpose("gap_fill")
    assert (p.timeout, p.max_attempts) == (45, 2)
    p = get_purpose("connection_test")
    assert (p.timeout, p.max_attempts, p.temperature, p.model) == (30, 1, 0.0, "default")
    assert get_purpose("experience_structuring").max_attempts == 3
    p = get_purpose("resume_import")
    assert (p.timeout, p.max_attempts, p.model, p.temperature) == (240, 3, "instructor", 0.2)


def test_env_override_only_touches_its_purpose(monkeypatch):
    monkeypatch.setenv("LLM_PURPOSE_RESUME_SELECTION_TIMEOUT", "60")
    assert get_purpose("resume_selection").timeout == 60
    assert get_purpose("gap_fill").timeout == 45


@pytest.mark.parametrize("name,value", [
    ("LLM_PURPOSE_RESUME_SELECTION_TIMEOUT", "0"),
    ("LLM_PURPOSE_RESUME_SELECTION_TIMEOUT", "-5"),
    ("LLM_PURPOSE_RESUME_SELECTION_MAX_ATTEMPTS", "0"),
    ("LLM_PURPOSE_RESUME_SELECTION_TIMEOUT", "abc"),
])
def test_invalid_override_is_rejected(monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(ValueError):
        get_purpose("resume_selection")


def test_unknown_purpose_is_rejected():
    with pytest.raises(UnknownPurposeError):
        get_purpose("nope")


@pytest.mark.parametrize("name", RETIRED)
def test_retired_purpose_is_rejected(name):
    with pytest.raises(UnknownPurposeError):
        get_purpose(name)
