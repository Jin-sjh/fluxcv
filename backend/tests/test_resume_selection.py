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


# ---------------------------------------------------------------- 1.2 candidates and aliases

from app.models import ResumeModule, ResumeStructure  # noqa: E402
from app.modules.resume_selection.candidates import build_candidates, number_points  # noqa: E402


def _cand_project(pid, name, ptype="internship", time="2023.06-2023.09"):
    return {"id": pid, "name": name, "organization": "", "role": "", "time": time, "type": ptype}


def _cand_point(pt_id, project_id, line):
    return {"id": pt_id, "project_id": project_id, "line": line, "tags": [], "metric": None,
            "status": "confirmed"}


def _entry(project, *points):
    return {"project": project, "points": list(points)}


def _structure(*modules):
    return ResumeStructure(user_id="u1", scenario="campus_recruit", scenario_source="request",
                           modules=[ResumeModule(key=k, title=t, content=c) for k, t, c in modules])


def _sample_structure():
    return _structure(
        ("basic_info", "基本信息", {"name": "张三"}),
        ("education", "教育背景", [{"school": "某大学"}]),
        ("internship_experience", "实习经历", [
            _entry(_cand_project("id-b", "新实习", time="2024.06-2024.09"),
                   _cand_point("pt-1", "id-b", "清洗数据"), _cand_point("pt-2", "id-b", "搭建看板")),
            _entry(_cand_project("id-a", "旧实习"), _cand_point("pt-3", "id-a", "写周报")),
        ]),
        ("project_experience", "项目经历", [
            _entry(_cand_project("id-c", "课程项目", "project"), _cand_point("pt-4", "id-c", "做推荐")),
        ]),
        ("skills", "专业技能", ["SQL"]),
    )


def test_candidates_aliases_follow_module_then_time_order():
    cands = build_candidates(_sample_structure())
    assert [c.alias for c in cands.projects] == ["p1", "p2", "p3"]
    assert [c.project["id"] for c in cands.projects] == ["id-b", "id-a", "id-c"]
    assert [(c.module_key, c.module_title) for c in cands.projects] == [
        ("internship_experience", "实习经历"), ("internship_experience", "实习经历"),
        ("project_experience", "项目经历")]
    assert [p["id"] for p in cands.projects[0].points] == ["pt-1", "pt-2"]


def test_candidates_ignore_non_experience_modules_and_count_points():
    cands = build_candidates(_sample_structure())
    assert all(c.module_key.endswith("_experience") for c in cands.projects)
    assert cands.total_points == 4


def test_candidates_lookup_by_alias():
    cands = build_candidates(_sample_structure())
    assert cands.by_alias("p2").project["name"] == "旧实习"
    assert cands.by_alias("p9") is None
    assert cands.by_alias("") is None


def test_candidates_empty_structure():
    cands = build_candidates(_structure(("basic_info", "基本信息", {"name": "张三"})))
    assert cands.projects == [] and cands.total_points == 0


def test_candidates_number_points_is_global_and_only_for_selected():
    cands = build_candidates(_sample_structure())
    refs = number_points([cands.by_alias("p1"), cands.by_alias("p3")])
    assert [r.alias for r in refs] == ["q1", "q2", "q3"]
    assert [r.point["id"] for r in refs] == ["pt-1", "pt-2", "pt-4"]
    assert [r.project_alias for r in refs] == ["p1", "p1", "p3"]
    assert number_points([]) == []
