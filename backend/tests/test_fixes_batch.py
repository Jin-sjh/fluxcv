"""修复 I-002（语义匹配 prompt）、I-010（旧存储路径校验）、自定义标签清理待归位。"""

import uuid

import pytest

from app.database import Database
from app.models import PointCreate, ProjectCreate
from app.modules.point_library import PointLibraryService


# ---------------------------------------------------------------- I-002

def test_semantic_prompt_builds_and_calls_gateway(monkeypatch):
    from app.modules.resume_gen import enhanced_matcher as em
    from app.services import llm_gateway

    captured = {}

    def fake_text_sync(name, messages, **kwargs):
        captured["name"] = name
        captured["messages"] = messages
        return '{"score": 72, "matches": ["数据分析"]}'

    monkeypatch.setattr(llm_gateway, "text_sync", fake_text_sync)

    class Star:
        situation, task, action, result = "情境", "任务", "行动", "结果"

    class Exp:
        company, role, raw_input, star = "某公司", "分析师", "做了数据分析", Star()

    class Jd:
        hard_skills = ["SQL"]
        soft_skills = ["沟通"]
        keywords = ["数据"]

    score, matches = em.EnhancedMatcher._calculate_semantic_score(Exp(), Jd())
    assert score == 72.0 and matches == ["数据分析"]
    assert captured["name"] == "semantic_match"
    prompt = captured["messages"][1]["content"]
    assert '{"score": 0-100, "matches": ["匹配项1", "匹配项2"]}' in prompt


# ---------------------------------------------------------------- I-010

@pytest.mark.parametrize("bad_id", ["../evil", "a/b", "a\\b", "x..y/z"])
def test_legacy_save_rejects_path_like_user_id(bad_id):
    from app.database import _save_user_data
    from app.exceptions import PointLibraryException

    with pytest.raises(PointLibraryException) as info:
        _save_user_data(bad_id, {"name": "x"})
    assert info.value.code == "INVALID_USER_ID"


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
