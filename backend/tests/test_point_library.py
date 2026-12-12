"""
Point library (change experience-point-library): models, storage and service rules.
"""

import asyncio
import json

import pytest

from app.exceptions import PointLibraryException, ProfileNotFoundException
from app.main import fluxcv_exception_handler


# ---------------------------------------------------------------- 1.1 status code

def _handle(exc):
    response = asyncio.run(fluxcv_exception_handler(None, exc))
    return response.status_code, json.loads(response.body)


def test_status_code_point_library_exception_uses_its_status():
    status, body = _handle(
        PointLibraryException("busy", code="VERSION_CONFLICT", status_code=409, details={"x": 1})
    )
    assert status == 409
    assert body == {"status": "error", "code": "VERSION_CONFLICT", "message": "busy", "details": {"x": 1}}


def test_status_code_existing_exceptions_still_400():
    status, body = _handle(ProfileNotFoundException("u1"))
    assert status == 400
    assert body["code"] == "PROFILE_NOT_FOUND"


# ---------------------------------------------------------------- 1.2 models

from pydantic import ValidationError  # noqa: E402

from app.models import (  # noqa: E402
    PointCreate,
    PointUpdate,
    ProjectCreate,
    StatusChange,
)


def test_model_line_must_not_be_blank():
    with pytest.raises(ValidationError):
        PointCreate(project_id="p1", line="   ")
    assert PointCreate(project_id="p1", line="  清洗数据  ").line == "清洗数据"
    with pytest.raises(ValidationError):
        PointUpdate(line="\n")


def test_model_tags_deduplicated_in_order():
    point = PointCreate(project_id="p1", line="x", tags=["SQL", "数据分析", "SQL", " 数据分析 ", ""])
    assert point.tags == ["SQL", "数据分析"]
    assert PointUpdate(tags=["a", "a"]).tags == ["a"]


def test_model_enumerations_are_closed():
    with pytest.raises(ValidationError):
        ProjectCreate(name="p", type="job")
    with pytest.raises(ValidationError):
        PointCreate(project_id="p1", line="x", status="archived")
    with pytest.raises(ValidationError):
        PointCreate(project_id="p1", line="x", actor="robot")
    with pytest.raises(ValidationError):
        StatusChange(action="delete")
    assert PointCreate(project_id="p1", line="x").actor == "human"


def test_model_project_name_required():
    with pytest.raises(ValidationError):
        ProjectCreate(name=" ")
    assert ProjectCreate(name="平台").type == "project"
