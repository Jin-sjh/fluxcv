"""修复 I-010（存储键校验）、自定义标签清理待归位。"""

import asyncio
import uuid

import pytest

from app.database import Database
from app.exceptions import PointLibraryException
from app.models import PointCreate, ProjectCreate
from app.modules.point_library import PointLibraryService
from db_helpers import profile_documents


# ---------------------------------------------------------------- I-010

@pytest.mark.parametrize("bad_id", ["../evil", "a/b", "a\\b", "x..y/z"])
def test_profile_writes_reject_invalid_user_id_and_write_no_row(bad_id):
    with pytest.raises(PointLibraryException) as info:
        Database.store_profile_document(bad_id, {"name": "x"})
    assert info.value.code == "INVALID_USER_ID"
    with pytest.raises(PointLibraryException) as info:
        asyncio.run(Database.create_or_update_profile(bad_id, {"name": "x"}))
    assert info.value.code == "INVALID_USER_ID"
    assert profile_documents() == {}


# ---------------------------------------------------------------- 自定义标签清理待归位

def test_adding_custom_tag_resolves_existing_pending_of_same_name():
    svc = PointLibraryService()
    uid = f"tagfix_{uuid.uuid4().hex[:10]}"
    project = svc.create_project(uid, ProjectCreate(name="项目甲")).id
    point = svc.create_point(uid, PointCreate(project_id=project, line="做一件事", tags=["内部工具"]))
    assert Database.load_point_library(uid)["pending_tags"]["内部工具"]["point_ids"] == [point.id]
    svc.add_custom_tag(uid, "内部工具", "tech")
    assert svc.get_point(uid, point.id).tags == ["内部工具"]
    assert "内部工具" not in Database.load_point_library(uid)["pending_tags"]
