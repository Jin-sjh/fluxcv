"""Each migrated business call goes through the gateway with its own purpose.

The LLM client is stubbed; usage lines show which purpose was used.
"""

import asyncio
import json
import types

import pytest

from app.config import settings
from app.services import llm_service
from db_helpers import credit_transaction_rows, usage_rows, wallet_rows


@pytest.fixture
def usage(monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", "test-key-abcdef")

    def purposes():
        return [row["purpose"] for row in usage_rows()]

    return purposes


def _stub_async(monkeypatch, content):
    async def create(**kwargs):
        msg = types.SimpleNamespace(content=content)
        return types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)])

    client = types.SimpleNamespace(chat=types.SimpleNamespace(completions=types.SimpleNamespace(create=create)))
    monkeypatch.setattr(llm_service, "get_async_openai_client", lambda: client)


def test_experience_structuring_uses_its_purpose(usage, monkeypatch, auth_user):
    from app.modules.data_entry.experience_service import ExperienceService
    _stub_async(monkeypatch, json.dumps({
        "project": {"name": "项目", "organization": "", "role": "", "time": "", "type": "project"},
        "points": [{"line": "完成分析", "tags": ["x"], "metric": None}],
    }))
    result = asyncio.run(
        ExperienceService.structure_experience(
            "做过分析", user_id=auth_user["user_id"]
        )
    )
    assert result.project.name == "项目"
    assert result.points[0].line == "完成分析"
    assert usage() == ["experience_structuring"]


def test_gap_fill_call_llm_uses_gap_fill_purpose(usage, monkeypatch):
    from pydantic import BaseModel
    from app.modules.resume_selection.llm import call_llm

    class M(BaseModel):
        value: int

    _stub_async(monkeypatch, '{"value": 3}')
    out = asyncio.run(call_llm(M, [{"role": "user", "content": "x"}], purpose="gap_fill"))
    assert out.value == 3
    assert usage() == ["gap_fill"]


def test_gap_fill_call_llm_with_account_user_charges(usage, monkeypatch, auth_user):
    from pydantic import BaseModel
    from app.modules.resume_selection.llm import call_llm

    class M(BaseModel):
        value: int

    async def create(**kwargs):
        msg = types.SimpleNamespace(content='{"value": 3}')
        u = types.SimpleNamespace(
            prompt_tokens=100,
            completion_tokens=50,
            total_tokens=150,
            completion_details=None,
            prompt_tokens_details=None,
        )
        return types.SimpleNamespace(
            choices=[types.SimpleNamespace(message=msg)], usage=u
        )

    client = types.SimpleNamespace(
        chat=types.SimpleNamespace(completions=types.SimpleNamespace(create=create))
    )
    monkeypatch.setattr(llm_service, "get_async_openai_client", lambda: client)
    out = asyncio.run(
        call_llm(
            M,
            [{"role": "user", "content": "x"}],
            purpose="gap_fill",
            user_id=auth_user["user_id"],
        )
    )
    assert out.value == 3
    assert usage() == ["gap_fill"]
    assert wallet_rows()[0]["balance"] == 99
    transactions = credit_transaction_rows(auth_user["user_id"])
    assert [row["action"] for row in transactions] == ["signup", "usage"]
    assert transactions[1]["delta"] == -1
    assert transactions[1]["purpose"] == "gap_fill"


def test_call_llm_forwards_user_id_and_reraises_insufficient_credits(monkeypatch):
    from pydantic import BaseModel
    from app.exceptions import InsufficientCredits
    from app.modules.resume_selection import llm as selection_llm

    class M(BaseModel):
        value: int

    seen = {}

    async def boom(**kwargs):
        seen.update(kwargs)
        raise InsufficientCredits(0)

    monkeypatch.setattr(
        selection_llm, "create_instructor_response_async", boom
    )
    with pytest.raises(InsufficientCredits) as info:
        asyncio.run(
            selection_llm.call_llm(
                M,
                [{"role": "user", "content": "x"}],
                purpose="gap_fill",
                user_id="u1",
            )
        )
    assert seen["user_id"] == "u1"
    assert info.value.status_code == 402
    assert info.value.code == "INSUFFICIENT_CREDITS"
    assert info.value.details == {"balance": 0, "required": 1}


def test_resume_import_extract_forwards_user_id_and_purpose(monkeypatch, auth_user):
    from app.models.resume_import import (
        ImportExtractRequest,
        LLMResumeImport,
    )
    from app.modules.resume_import import service as import_service

    captured = {}

    async def fake_structured(purpose, response_model, messages, **kwargs):
        captured["purpose"] = purpose
        captured["model"] = response_model
        captured["user_id"] = kwargs.get("user_id")
        return LLMResumeImport(projects=[], suggested_updates=[])

    monkeypatch.setattr(import_service.llm_gateway, "structured", fake_structured)
    uid = auth_user["user_id"]
    result = asyncio.run(
        import_service.extract_experience(uid, ImportExtractRequest(text="简历原文"))
    )
    assert result.projects == []
    assert captured["purpose"] == "resume_import"
    assert captured["model"] is LLMResumeImport
    assert captured["user_id"] == uid


def test_resume_import_suggestions_forward_user_id_and_purpose(monkeypatch, auth_user):
    from app.models.point import PointCreate, ProjectCreate
    from app.models.resume_import import (
        LLMResumeImportSuggestions,
        SuggestedUpdate,
    )
    from app.modules.point_library.service import PointLibraryService
    from app.modules.resume_import import service as import_service

    uid = auth_user["user_id"]
    svc = PointLibraryService()
    project = svc.create_project(uid, ProjectCreate(name="项目", type="project"))
    svc.create_point(
        uid,
        PointCreate(project_id=project.id, line="旧描述", tags=["Python"], actor="ai"),
    )
    captured = {}

    async def fake_structured(purpose, response_model, messages, **kwargs):
        captured["purpose"] = purpose
        captured["model"] = response_model
        captured["user_id"] = kwargs.get("user_id")
        return LLMResumeImportSuggestions(suggested_updates=[])

    monkeypatch.setattr(import_service.llm_gateway, "structured", fake_structured)
    result = asyncio.run(import_service.analyze_suggested_updates(uid, "简历原文"))
    assert result == []
    assert captured == {
        "purpose": "resume_import_suggestions",
        "model": LLMResumeImportSuggestions,
        "user_id": uid,
    }


def test_resume_import_extract_reraises_insufficient_credits(monkeypatch):
    from app.exceptions import InsufficientCredits
    from app.models.resume_import import ImportExtractRequest
    from app.modules.resume_import import service as import_service

    async def boom(purpose, response_model, messages, **kwargs):
        raise InsufficientCredits(0)

    monkeypatch.setattr(import_service.llm_gateway, "structured", boom)
    with pytest.raises(InsufficientCredits) as info:
        asyncio.run(
            import_service.extract_experience(
                "u1", ImportExtractRequest(text="简历原文")
            )
        )
    assert info.value.status_code == 402
    assert info.value.code == "INSUFFICIENT_CREDITS"
    assert info.value.details == {"balance": 0, "required": 1}


def test_resume_selection_timeout_is_recorded_as_timeout(usage, monkeypatch):
    """The gateway owns the budget, so a timed-out call is recorded as timeout."""
    import pytest as _pt
    from pydantic import BaseModel
    from app.exceptions import ResumeSelectionException
    from app.modules.resume_selection.llm import call_llm

    class M(BaseModel):
        value: int

    async def create(**kwargs):
        await asyncio.sleep(10)

    client = types.SimpleNamespace(chat=types.SimpleNamespace(
        completions=types.SimpleNamespace(create=create)))
    monkeypatch.setattr(llm_service, "get_async_openai_client", lambda: client)
    with _pt.raises(ResumeSelectionException) as err:
        asyncio.run(call_llm(M, [{"role": "user", "content": "x"}], timeout=0.05))
    assert err.value.details == {"reason": "timeout"}
    assert usage() == ["resume_selection"]
    assert usage_rows()[-1]["outcome"] == "timeout"
