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
