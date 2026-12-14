"""
Resume selection (two-layer selection by JD), change two-layer-selection.

No test here reaches a real LLM: business tests stub
app.modules.resume_selection.service.call_llm, and call_llm's own path is
tested with a fake async client.
"""

import pytest
from pydantic import ValidationError

from app.exceptions import ResumeSelectionException
from app.models.resume_selection import (
    LLMPointPick,
    LLMPointSelection,
    LLMProjectPick,
    LLMProjectPoints,
    LLMProjectSelection,
    LLMRequirements,
    ResumeSelection,
    ResumeSelectionRequest,
    SelectedPoint,
    SelectedProject,
    SelectedProjectEntry,
    SelectionModule,
    SelectionRequirement,
    SelectionWarning,
)


# ---------------------------------------------------------------- 1.1 models and exception

def test_model_request_accepts_valid_values():
    assert ResumeSelectionRequest(jd_text="招聘数据分析师").scenario is None
    for key in ("internship", "campus_recruit", "social_recruit"):
        assert ResumeSelectionRequest(jd_text="x", scenario=key).scenario == key


def test_model_request_strips_jd_text():
    assert ResumeSelectionRequest(jd_text="  招聘数据分析师\n").jd_text == "招聘数据分析师"


@pytest.mark.parametrize("payload", [
    {"jd_text": "   "},
    {"jd_text": ""},
    {"jd_text": "x" * 10001},
    {"jd_text": "x", "scenario": "gov"},
    {"jd_text": "x", "extra_field": 1},
    {},
])
def test_model_request_rejects_invalid(payload):
    with pytest.raises(ValidationError):
        ResumeSelectionRequest(**payload)


def test_model_request_length_limit_is_inclusive():
    assert len(ResumeSelectionRequest(jd_text="x" * 10000).jd_text) == 10000


def test_model_response_shape():
    point = SelectedPoint(id="p1", line="清洗数据", reason="对应 R1", matched_requirements=["R1"])
    assert point.tags == [] and point.metric is None
    project = SelectedProject(id="j1", name="某公司", time="2023.06-2023.09", type="internship")
    assert project.organization == "" and project.role == ""
    entry = SelectedProjectEntry(project=project, reason="相关", points=[point])
    module = SelectionModule(key="internship_experience", title="实习经历", projects=[entry])
    result = ResumeSelection(
        user_id="u1", scenario="internship", scenario_source="request",
        jd_requirements=[SelectionRequirement(id="R1", text="数据分析")], modules=[module],
    )
    dumped = result.model_dump()
    assert dumped["uncovered_requirements"] == [] and dumped["hints"] == [] and dumped["warnings"] == []
    assert set(dumped) == {"user_id", "scenario", "scenario_source", "jd_requirements", "modules",
                           "uncovered_requirements", "hints", "warnings"}
    assert SelectionWarning(code="UNKNOWN_POINT", message="m").code == "UNKNOWN_POINT"


def test_model_response_rejects_unknown_scenario():
    with pytest.raises(ValidationError):
        ResumeSelection(user_id="u1", scenario="gov", scenario_source="request", jd_requirements=[])


def test_model_llm_tolerates_extra_fields_and_mixed_items():
    parsed = LLMRequirements(requirements=["数据分析", 3, None], note="多说的话")
    assert parsed.requirements == ["数据分析", 3, None]
    assert LLMProjectSelection(selected=[{"project": "p1"}, "oops"], extra=1).selected[1] == "oops"
    assert LLMPointSelection(projects=[1, {"project": "p1", "points": []}]).projects[0] == 1


def test_model_llm_top_level_field_is_required():
    for model in (LLMRequirements, LLMProjectSelection, LLMPointSelection):
        with pytest.raises(ValidationError):
            model()


def test_model_llm_items():
    assert LLMProjectPick(project="p1", reason="相关").reason == "相关"
    pick = LLMPointPick(point="q1", reason="对应 R1", requirements=["R1"])
    assert pick.requirements == ["R1"]
    assert LLMPointPick(point="q1", reason="x").requirements == []
    assert LLMProjectPoints(project="p1", points=[{"point": "q1"}]).points == [{"point": "q1"}]
    for bad in ({"project": "p1"}, {"project": "p1", "reason": 5}, {"reason": "x"}):
        with pytest.raises(ValidationError):
            LLMProjectPick(**bad)
    with pytest.raises(ValidationError):
        LLMPointPick(point="q1", reason=None)


def test_exception_carries_status_code_and_details():
    exc = ResumeSelectionException("no key", code="LLM_NOT_CONFIGURED", status_code=503,
                                   details={"reason": "x"})
    assert (exc.status_code, exc.code, exc.details) == (503, "LLM_NOT_CONFIGURED", {"reason": "x"})
    assert ResumeSelectionException("m", code="C").status_code == 400
    assert exc.to_dict() == {"status": "error", "code": "LLM_NOT_CONFIGURED", "message": "no key",
                             "details": {"reason": "x"}}


def test_exception_is_turned_into_http_response(client):
    from app.main import app

    async def boom():
        raise ResumeSelectionException("upstream down", code="LLM_FAILED", status_code=502,
                                       details={"reason": "timeout"})

    app.add_api_route("/api/__selection_exception_probe__", boom, methods=["GET"])
    try:
        resp = client.get("/api/__selection_exception_probe__")
    finally:
        app.router.routes.pop()
    assert resp.status_code == 502
    assert resp.json()["code"] == "LLM_FAILED" and resp.json()["details"] == {"reason": "timeout"}
