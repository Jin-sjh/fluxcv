"""Each migrated business call goes through the gateway with its own purpose.

The LLM client is stubbed; usage lines show which purpose was used.
"""

import asyncio
import json
import types

import pytest

from app.config import settings
from app.services import llm_service
from db_helpers import usage_rows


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


def test_experience_structuring_uses_its_purpose(usage, monkeypatch):
    from app.modules.data_entry.experience_service import ExperienceService
    _stub_async(monkeypatch, json.dumps({
        "project": {"name": "项目", "organization": "", "role": "", "time": "", "type": "project"},
        "points": [{"line": "完成分析", "tags": ["x"], "metric": None}],
    }))
    result = asyncio.run(ExperienceService.structure_experience("做过分析"))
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
