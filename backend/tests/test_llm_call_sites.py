"""Each migrated business call goes through the gateway with its own purpose.

The LLM client is stubbed; usage lines show which purpose was used.
"""

import asyncio
import json
import types

import pytest

from app.config import settings
from app.services import llm_service


@pytest.fixture
def usage(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "FLUXCV_API_KEY", "test-key-abcdef")
    monkeypatch.setattr(settings, "DATA_DIR", tmp_path / "data")

    def purposes():
        p = tmp_path / "data" / "llm_usage.jsonl"
        if not p.exists():
            return []
        return [json.loads(x)["purpose"] for x in p.read_text(encoding="utf-8").splitlines()]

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


def test_gap_star_uses_its_purpose(usage, monkeypatch):
    from app.modules.resume_gen.gap_filler import GapFiller
    _stub_async(monkeypatch, json.dumps({"situation": "s", "task": "t", "action": "a",
                                         "result": "r", "tags": ["x"]}))
    asyncio.run(GapFiller.fill_gap("u1", "SQL", "用过 SQL"))
    assert usage() == ["gap_star"]


def test_jd_analysis_uses_its_purpose(usage, monkeypatch):
    from app.modules.resume_gen.jd_parser import JDParser
    _stub_async(monkeypatch, json.dumps({"keywords": ["a"], "hard_skills": [], "soft_skills": [],
                                         "core_responsibilities": []}))
    asyncio.run(JDParser.parse_async("招聘数据分析师"))
    assert usage() == ["jd_analysis"]


# semantic_match: the sync path is covered by test_llm_gateway. The matcher's own
# prompt f-string raises before any request is sent (issue I-002), so it is not tested here.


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
    import json as _j
    p = settings.DATA_DIR / "llm_usage.jsonl"
    assert _j.loads(p.read_text(encoding="utf-8").splitlines()[-1])["outcome"] == "timeout"
