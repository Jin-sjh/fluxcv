"""
Resume snapshot (save, freeze, status, sync, copy, delete), change resume-snapshot.

No test here reaches an LLM: the snapshot code never calls one. All data goes into the
PostgreSQL test database set up by conftest.py, never backend/data.
"""

import pytest
from pydantic import ValidationError

from app.exceptions import ResumeSnapshotException
from app.models.resume_snapshot import (
    ID_MAX_CHARS,
    ResumeCreateRequest,
    ResumeSnapshot,
    ResumeSummary,
    ResumeSyncResult,
    ResumeUpdateRequest,
    SubmitRequest,
    UnsyncedPoint,
    truncate_id,
)

# ---------------------------------------------------------------- 1.1 models and exception


def _create(**overrides):
    body = {"jd": {"company": "字节", "position": "产品实习生", "text": "招聘产品实习生"},
            "selection": [{"project_id": "p-1", "point_ids": ["pt-1"]}]}
    body.update(overrides)
    return body


def test_model_create_accepts_valid_requests():
    request = ResumeCreateRequest(**_create())
    assert request.title is None and request.scenario is None
    assert request.jd.text == "招聘产品实习生"
    assert ResumeCreateRequest(**_create(scenario="campus_recruit", title="  我的简历  ")).title == "我的简历"
    assert ResumeCreateRequest(**_create(scenario=None)).scenario is None


def test_model_create_strips_and_defaults_jd_fields():
    request = ResumeCreateRequest(**_create(jd={"text": "  JD 原文  "}))
    assert (request.jd.company, request.jd.position, request.jd.text) == ("", "", "JD 原文")


@pytest.mark.parametrize("body", [
    _create(jd={"text": "   "}),
    _create(jd={"text": "x" * 10001}),
    _create(jd={"company": "c" * 101, "text": "ok"}),
    _create(jd={"position": "p" * 101, "text": "ok"}),
    _create(title="t" * 101),
    _create(selection=[{"project_id": f"p-{i}", "point_ids": ["a"]} for i in range(51)]),
    _create(selection=[{"project_id": "p-1", "point_ids": []}]),
    _create(selection=[{"project_id": "p-1", "point_ids": [f"pt-{i}" for i in range(201)]}]),
    _create(selection=[{"project_id": "x" * 65, "point_ids": ["a"]}]),
    _create(selection=[{"project_id": "p-1", "point_ids": ["x" * 65]}]),
    _create(scenario="gov"),
    _create(unexpected=1),
    _create(jd={"text": "ok", "extra": 1}),
    _create(selection=[{"project_id": "p-1", "point_ids": ["a"], "extra": 1}]),
    {},
])
def test_model_create_rejects_invalid(body):
    with pytest.raises(ValidationError):
        ResumeCreateRequest(**body)


def test_model_create_limits_are_inclusive():
    ResumeCreateRequest(**_create(
        title="t" * 100, jd={"company": "c" * 100, "position": "p" * 100, "text": "x" * 10000},
        selection=[{"project_id": "x" * 64, "point_ids": ["y" * 64] * 1}]))
    ResumeCreateRequest(**_create(
        selection=[{"project_id": f"p-{i}", "point_ids": [f"pt-{j}" for j in range(200)]} for i in range(50)]))


def test_model_update_fields_are_optional_and_title_cannot_be_blank():
    assert ResumeUpdateRequest().title is None and ResumeUpdateRequest().jd is None
    assert ResumeUpdateRequest(jd={"company": "美团"}).jd.company == "美团"
    assert ResumeUpdateRequest(jd={"company": "美团"}).jd.position is None
    assert ResumeUpdateRequest(title=" 新标题 ").title == "新标题"
    for bad in ({"title": "   "}, {"title": "t" * 101}, {"jd": {"text": "  "}}, {"jd": {"text": "x" * 10001}},
                {"jd": {"company": "c" * 101}}, {"unexpected": 1}, {"jd": {"extra": 1}}):
        with pytest.raises(ValidationError):
            ResumeUpdateRequest(**bad)


def test_model_submit_has_defaults_and_limits():
    request = SubmitRequest()
    assert (request.company, request.position, request.applied_at, request.channel) == (None, None, None, "")
    assert SubmitRequest(company=" 字节 ", position="产品", channel="官网").company == "字节"
    assert SubmitRequest(applied_at="2026-12-14T10:00:00Z").applied_at.year == 2026
    for bad in ({"channel": "c" * 101}, {"company": "c" * 101}, {"position": "p" * 101}, {"unexpected": 1}):
        with pytest.raises(ValidationError):
            SubmitRequest(**bad)


def _snapshot(**overrides):
    body = {
        "id": "r-1", "title": "字节 · 产品实习生", "status": "draft", "scenario": "campus_recruit",
        "jd": {"company": "字节", "position": "产品实习生", "text": "JD"},
        "modules": [
            {"key": "basic_info", "title": "基本信息", "content": {"name": "张三", "phone": "", "email": ""}},
            {"key": "internship_experience", "title": "实习经历",
             "content": [{"project": {"id": "p-1", "name": "某公司", "type": "internship"},
                          "points": [{"id": "pt-1", "line": "做了一件事", "version": 3}]}]},
        ],
        "applied_to": None,
        "created_at": "2026-12-14T10:00:00Z", "updated_at": "2026-12-14T10:00:00Z",
    }
    body.update(overrides)
    return body


def test_model_snapshot_shape():
    snap = ResumeSnapshot(**_snapshot())
    dumped = snap.model_dump(mode="json")
    assert set(dumped) == {"id", "title", "status", "scenario", "jd", "modules", "markup", "applied_to", "created_at", "updated_at"}
    assert dumped["markup"] is None and dumped["applied_to"] is None and dumped["modules"][1]["content"][0]["points"][0]["version"] == 3
    applied = {"company": "字节", "position": "产品实习生", "applied_at": "2026-12-15T09:00:00Z", "channel": ""}
    assert ResumeSnapshot(**_snapshot(status="submitted", applied_to=applied)).applied_to.company == "字节"


def test_model_snapshot_rejects_unknown_status_and_scenario():
    for bad in ({"status": "done"}, {"scenario": "gov"}):
        with pytest.raises(ValidationError):
            ResumeSnapshot(**_snapshot(**bad))


def test_model_summary_has_no_modules():
    summary = ResumeSummary(
        id="r-1", title="t", status="submitted", scenario="internship",
        jd={"company": "字节", "position": "产品"}, applied_to=None,
        created_at="2026-12-14T10:00:00Z", updated_at="2026-12-14T10:00:00Z")
    dumped = summary.model_dump(mode="json")
    assert "modules" not in dumped and dumped["jd"] == {"company": "字节", "position": "产品"}


def test_model_sync_result_shape():
    result = ResumeSyncResult(
        resume=_snapshot(),
        unsynced_points=[UnsyncedPoint(point_id="pt-1", project_id="p-1", line="原文", reason="moved")],
        dropped_modules=["skills"])
    dumped = result.model_dump(mode="json")
    assert set(dumped) == {"resume", "unsynced_points", "dropped_modules"}
    assert dumped["unsynced_points"][0]["reason"] == "moved"
    with pytest.raises(ValidationError):
        UnsyncedPoint(point_id="a", project_id="b", line="c", reason="gone")


def test_truncate_id_limits_length_and_keeps_short_ids():
    assert truncate_id("abc") == "abc"
    assert len(truncate_id("x" * 500)) == ID_MAX_CHARS
    assert truncate_id(None) == "None" and truncate_id(123) == "123"


def test_exception_carries_status_code_and_details():
    exc = ResumeSnapshotException("nope", code="RESUME_NOT_FOUND", status_code=404, details={"resume_id": "r-1"})
    assert (exc.status_code, exc.code, exc.details) == (404, "RESUME_NOT_FOUND", {"resume_id": "r-1"})
    assert ResumeSnapshotException("x", code="X").status_code == 400
    assert exc.to_dict()["code"] == "RESUME_NOT_FOUND"


def test_exception_is_turned_into_http_response(auth_client, uid):
    from app.main import app

    @app.get("/__probe_snapshot_exception")
    async def _probe():
        raise ResumeSnapshotException("conflict", code="RESUME_STATUS_CONFLICT", status_code=409,
                                      details={"status": "submitted"})

    try:
        response = auth_client.get("/__probe_snapshot_exception")
        assert response.status_code == 409
        body = response.json()
        assert body["code"] == "RESUME_STATUS_CONFLICT" and body["details"] == {"status": "submitted"}
    finally:
        app.router.routes.pop()


# ---------------------------------------------------------------- 1.2 storage

from app import database  # noqa: E402
from app.database import Database  # noqa: E402
from app.exceptions import PointLibraryException  # noqa: E402
from db_helpers import business_digest, profile_documents, resume_row  # noqa: E402


def test_storage_roundtrip_and_location():
    uid = "u_rs_storage_rt"
    assert Database.load_resumes(uid) is None
    data = {"schema_version": 1, "user_id": uid, "resumes": {"r-1": {"title": "简历"}}}
    Database.save_resumes(uid, data)
    row = resume_row(uid)
    assert row is not None and row["data"] == data
    assert not (database.DATA_DIR / "resumes").exists()
    assert Database.load_resumes(uid) == data


def test_storage_delete():
    uid = "u_rs_storage_del"
    Database.save_resumes(uid, {"schema_version": 1, "resumes": {}})
    assert Database.delete_resumes(uid) is True
    assert Database.load_resumes(uid) is None and resume_row(uid) is None
    assert not (database.DATA_DIR / "resumes").exists()
    assert Database.delete_resumes(uid) is False


@pytest.mark.parametrize("bad", ["", "a/b", "..", "a b", "x" * 65, "用户", "a.b"])
def test_storage_invalid_user_id_is_400_and_creates_nothing(bad):
    before = business_digest()
    for call in (lambda: Database.load_resumes(bad), lambda: Database.save_resumes(bad, {}),
                 lambda: Database.delete_resumes(bad)):
        with pytest.raises(PointLibraryException) as info:
            call()
        assert (info.value.status_code, info.value.code) == (400, "INVALID_USER_ID")
    assert business_digest() == before
    assert not (database.DATA_DIR / "resumes").exists()


def test_storage_failed_write_keeps_previous_row(monkeypatch):
    uid = "u_rs_storage_crash"
    Database.save_resumes(uid, {"schema_version": 1, "resumes": {"a": 1}})
    before = resume_row(uid)
    assert before is not None

    def crash(*args, **kwargs):
        raise OSError("database down")

    monkeypatch.setattr(database, "get_connection", crash)
    with pytest.raises(OSError):
        Database.save_resumes(uid, {"schema_version": 1, "resumes": {"b": 2}})
    monkeypatch.undo()
    assert resume_row(uid) == before
    assert Database.load_resumes(uid) == {"schema_version": 1, "resumes": {"a": 1}}


def test_storage_users_do_not_affect_each_other():
    Database.save_resumes("u_rs_a", {"resumes": {"a": 1}})
    Database.save_resumes("u_rs_b", {"resumes": {"b": 2}})
    Database.delete_resumes("u_rs_a")
    assert resume_row("u_rs_a") is None
    assert Database.load_resumes("u_rs_b") == {"resumes": {"b": 2}}


def test_storage_does_not_touch_user_or_point_library_rows():
    uid = "u_rs_storage_iso"
    Database.save_point_library(uid, {"schema_version": 1, "points": {}})
    Database.store_profile_document(uid, {"user_id": uid, "name": "保留"})
    point_before = database.Database.load_point_library(uid)
    profile_before = profile_documents()[uid]
    Database.save_resumes(uid, {"resumes": {}})
    Database.delete_resumes(uid)
    assert Database.load_point_library(uid) == point_before
    assert profile_documents()[uid] == profile_before
    assert not (database.DATA_DIR / "point_library").exists()
    assert not (database.DATA_DIR / f"user_{uid}.json").exists()


def test_storage_folder_is_not_loaded_as_user_files():
    Database.save_resumes("user_rs_ghost", {"user_id": "user_rs_ghost", "resumes": {}})
    assert profile_documents() == {}
    assert not (database.DATA_DIR / "resumes").exists()


# ---------------------------------------------------------------- 1.4 freeze

import copy  # noqa: E402

from app.models import ResumeModule, ResumeStructure, SelectionItem  # noqa: E402
from app.modules.resume_snapshot.freeze import default_title, freeze_selection  # noqa: E402

_TS = "2026-12-14T10:00:00Z"


def _full_point(pid, project_id, line, version=1, status="confirmed"):
    return {"id": pid, "project_id": project_id, "line": line, "tags": ["数据分析"], "metric": None,
            "status": status, "source": "human", "version": version, "updated_by": "human",
            "created_at": _TS, "updated_at": _TS, "archived_from": None}


def _full_entry(project_id, name, ptype, points):
    project = {"id": project_id, "name": name, "organization": "组织", "role": "角色", "time": "2023.06-2023.09",
               "type": ptype, "created_at": _TS, "updated_at": _TS}
    return {"project": project, "points": [_full_point(pid, project_id, f"{pid} 的原文", version=i + 2)
                                            for i, pid in enumerate(points)]}


def _structure():
    return ResumeStructure(user_id="u", scenario="campus_recruit", scenario_source="request", modules=[
        ResumeModule(key="basic_info", title="基本信息", content={"name": "张三", "phone": "", "email": ""}),
        ResumeModule(key="education", title="教育背景", content=[{"school": "某大学"}]),
        ResumeModule(key="internship_experience", title="实习经历", content=[
            _full_entry("p-a", "公司甲", "internship", ["a1", "a2", "a3"]),
            _full_entry("p-b", "公司乙", "internship", ["b1", "b2"]),
        ]),
        ResumeModule(key="project_experience", title="项目经历", content=[
            _full_entry("p-c", "项目丙", "project", ["c1"]),
        ]),
        ResumeModule(key="skills", title="技能", content=["SQL"]),
    ])


def _sel(*items):
    return [SelectionItem(project_id=pid, point_ids=list(points)) for pid, points in items]


def _module_keys(modules):
    return [m.key for m in modules]


def _entries(modules, key):
    return next(m.content for m in modules if m.key == key)


def _reason(selection, structure=None):
    with pytest.raises(ResumeSnapshotException) as info:
        freeze_selection(structure or _structure(), selection)
    exc = info.value
    assert (exc.status_code, exc.code) == (400, "INVALID_SELECTION")
    return exc


def test_freeze_keeps_only_selected_projects_and_points_with_five_fields():
    modules = freeze_selection(_structure(), _sel(("p-a", ["a2", "a1"]), ("p-c", ["c1"])))
    assert _module_keys(modules) == ["basic_info", "education", "internship_experience", "project_experience", "skills"]
    internship = _entries(modules, "internship_experience")
    assert [e["project"]["id"] for e in internship] == ["p-a"]
    assert [p["id"] for p in internship[0]["points"]] == ["a2", "a1"]
    assert set(internship[0]["project"]) == {"id", "name", "organization", "role", "time", "type"}
    assert set(internship[0]["points"][0]) == {"id", "line", "tags", "metric", "version", "expression_id", "direction"}
    assert internship[0]["points"][0] == {"id": "a2", "line": "a2 的原文", "tags": ["数据分析"], "metric": None, "version": 3,
                                          "expression_id": None, "direction": None}


# ------------------------------------------------- 3.4 freeze selected expression (D10)

def _expr(pt_id, expr_id, line, is_default, created, direction=None):
    return {"id": expr_id, "line": line, "tags": ["数据分析"], "metric": None, "direction": direction,
            "is_default": is_default, "source": "ai", "created_at": created}


def _structure_with_expressions():
    point = {**_full_point("a1", "p-a", "默认写法", version=2),
             "expressions": [
                 _expr("a1", "ex1", "默认写法", True, "2026-01-01T00:00:00Z"),
                 _expr("a1", "ex2", "备选写法", False, "2026-02-01T00:00:00Z", direction="AI 应用"),
             ]}
    entry = {**_full_entry("p-a", "公司甲", "internship", ["a1"]),
             "points": [point]}
    return ResumeStructure(user_id="u", scenario="campus_recruit", scenario_source="request", modules=[
        ResumeModule(key="internship_experience", title="实习经历", content=[entry]),
    ])


def test_freeze_selected_expression_content_and_id():
    structure = _structure_with_expressions()
    sel = [SelectionItem(project_id="p-a", point_ids=["a1"],
                         expressions={"a1": "ex2"})]
    modules = freeze_selection(structure, sel)
    point = modules[0].content[0]["points"][0]
    assert point["expression_id"] == "ex2"
    assert point["line"] == "备选写法"
    assert point["direction"] == "AI 应用"


def test_freeze_without_expression_selection_reads_default():
    structure = _structure_with_expressions()
    sel = [SelectionItem(project_id="p-a", point_ids=["a1"])]
    modules = freeze_selection(structure, sel)
    point = modules[0].content[0]["points"][0]
    assert point["expression_id"] == "ex1"
    assert point["line"] == "默认写法"
    assert point["direction"] is None


def test_freeze_unknown_expression_id_rejected():
    """delta：expression_id 给出时 MUST 是该点的表达之一，否则按无效选择处理。"""
    structure = _structure_with_expressions()
    sel = [SelectionItem(project_id="p-a", point_ids=["a1"],
                         expressions={"a1": "ex-nope"})]
    with pytest.raises(ResumeSnapshotException) as info:
        freeze_selection(structure, sel)
    exc = info.value
    assert (exc.status_code, exc.code) == (400, "INVALID_SELECTION")
    assert exc.details["reason"] == "unknown_expression"


def test_freeze_expression_beyond_prompt_candidate_limit_is_kept():
    """冻结按全量 expressions 查找：第 6+ 条表达（prompt 候选截断之外）不被静默回退。"""
    exprs = [_expr("a1", f"ex{i}", f"表达{i}", i == 0, f"2026-01-0{i + 1}T00:00:00Z")
             for i in range(8)]
    point = {**_full_point("a1", "p-a", "表达0", version=2), "expressions": exprs}
    entry = {**_full_entry("p-a", "公司甲", "internship", ["a1"]), "points": [point]}
    structure = ResumeStructure(user_id="u", scenario="campus_recruit", scenario_source="request", modules=[
        ResumeModule(key="internship_experience", title="实习经历", content=[entry]),
    ])
    sel = [SelectionItem(project_id="p-a", point_ids=["a1"],
                         expressions={"a1": "ex6"})]
    modules = freeze_selection(structure, sel)
    point_frozen = modules[0].content[0]["points"][0]
    assert point_frozen["expression_id"] == "ex6"
    assert point_frozen["line"] == "表达6"


def test_freeze_legacy_point_without_expressions_has_none_expression_id():
    structure = _structure()
    sel = [SelectionItem(project_id="p-a", point_ids=["a1"])]
    modules = freeze_selection(structure, sel)
    entry = _entries(modules, "internship_experience")
    point = entry[0]["points"][0]
    assert point["expression_id"] is None
    assert point["line"] == "a1 的原文"


def test_freeze_profile_modules_are_copied_and_modules_keep_structure_order():
    structure = _structure()
    modules = freeze_selection(structure, _sel(("p-b", ["b1"])))
    assert _module_keys(modules) == ["basic_info", "education", "internship_experience", "skills"]
    assert _entries(modules, "education") == [{"school": "某大学"}]
    assert _entries(modules, "basic_info") == {"name": "张三", "phone": "", "email": ""}


def test_freeze_modules_without_a_selected_project_are_dropped():
    modules = freeze_selection(_structure(), _sel(("p-c", ["c1"])))
    assert "internship_experience" not in _module_keys(modules)
    assert "project_experience" in _module_keys(modules)


def test_freeze_request_order_wins_inside_a_module_and_across_modules_template_order_wins():
    modules = freeze_selection(_structure(), _sel(("p-c", ["c1"]), ("p-b", ["b2", "b1"]), ("p-a", ["a3"])))
    internship = _entries(modules, "internship_experience")
    assert [e["project"]["id"] for e in internship] == ["p-b", "p-a"]
    assert [p["id"] for p in internship[0]["points"]] == ["b2", "b1"]
    assert _module_keys(modules).index("internship_experience") < _module_keys(modules).index("project_experience")


def test_freeze_result_is_a_deep_copy():
    structure = _structure()
    modules = freeze_selection(structure, _sel(("p-a", ["a1"])))
    structure.modules[0].content["name"] = "改了"
    structure.modules[2].content[0]["points"][0]["line"] = "改了"
    assert _entries(modules, "basic_info")["name"] == "张三"
    assert _entries(modules, "internship_experience")[0]["points"][0]["line"] == "a1 的原文"
    modules[0].content["name"] = "又改了"
    assert structure.modules[0].content["name"] == "改了"


def test_freeze_does_not_modify_its_input():
    structure = _structure()
    before = copy.deepcopy(structure.model_dump())
    freeze_selection(structure, _sel(("p-a", ["a1"])))
    assert structure.model_dump() == before


def test_freeze_invalid_selection_reasons():
    assert _reason(_sel(("p-a", ["a1"]), ("p-a", ["a2"]))).details["reason"] == "duplicate_project"
    assert _reason(_sel(("p-zzz", ["a1"]))).details["reason"] == "unknown_project"
    assert _reason(_sel(("p-a", ["a1", "a1"]))).details["reason"] == "duplicate_point"
    assert _reason(_sel(("p-a", ["a1"]), ("p-b", ["a1"]))).details["reason"] == "duplicate_point"
    assert _reason(_sel(("p-a", ["zzz"]))).details["reason"] == "unknown_point"
    exc = _reason(_sel(("p-a", ["b1"])))
    assert exc.details == {"reason": "point_not_in_project", "project_id": "p-a", "point_id": "b1"}


def test_freeze_checks_run_in_a_fixed_order():
    # project problems come before point problems, duplicates before availability
    assert _reason(_sel(("p-zzz", ["a1", "a1"]))).details["reason"] == "unknown_project"
    assert _reason(_sel(("p-a", ["a1"]), ("p-a", ["zzz"]))).details["reason"] == "duplicate_project"
    assert _reason(_sel(("p-a", ["zzz", "zzz"]))).details["reason"] == "unknown_point"  # first the unknown one is met
    assert _reason(_sel(("p-a", ["a1", "a1", "zzz"]))).details["reason"] == "duplicate_point"
    assert _reason(_sel(("p-a", ["b1", "zzz"]))).details["reason"] == "point_not_in_project"


def test_freeze_unavailable_points_and_hidden_projects_are_not_in_the_structure():
    # a draft or archived point, or a project hidden by the scenario, is simply absent from build_structure's output
    structure = _structure()
    structure.modules[2].content[0]["points"] = [p for p in structure.modules[2].content[0]["points"] if p["id"] != "a2"]
    assert _reason(_sel(("p-a", ["a2"])), structure).details["reason"] == "unknown_point"
    structure.modules = [m for m in structure.modules if m.key != "project_experience"]
    assert _reason(_sel(("p-c", ["c1"])), structure).details["reason"] == "unknown_project"


def test_freeze_error_details_truncate_ids():
    long_id = "x" * 500
    exc = _reason([SelectionItem.model_construct(project_id=long_id, point_ids=["a"])])
    assert len(exc.details["project_id"]) == 64
    exc = _reason([SelectionItem.model_construct(project_id="p-a", point_ids=[long_id])])
    assert len(exc.details["point_id"]) == 64


def test_default_title():
    assert default_title("字节", "产品实习生") == "字节 · 产品实习生"
    assert default_title("字节", "") == "字节"
    assert default_title("", "产品实习生") == "产品实习生"
    assert default_title("", "") == "未命名简历"
    assert len(default_title("c" * 100, "p" * 100)) == 100


# ---------------------------------------------------------------- 1.5 service: create, list, get

import asyncio  # noqa: E402
import uuid  # noqa: E402

from app.models import JDInput, ResumeCreateRequest as CreateRequest  # noqa: E402,F401
from app.modules.resume_snapshot import service as snapshot_service  # noqa: E402


def _uid():
    return f"u_{uuid.uuid4().hex[:12]}"


def _run(coro):
    return asyncio.run(coro)


def _digest():
    return business_digest()


def _non_resume_digest():
    return business_digest(exclude=("resume_snapshots",))


def _user(auth_client, uid, projects, default_scenario=None, skills=None):
    """projects: [(name, type, time, [lines])] -> [{"id": project_id, "points": [point_id, ...]}]"""
    profile = {"user_id": uid, "basic_info": {"name": "张三", "phone": "", "email": ""},
               "education": [{"school": "某大学"}], "honors": [], "skills": skills or []}
    if default_scenario:
        profile["default_scenario"] = default_scenario
    assert auth_client.post(f"/api/profile/{uid}", json=profile).status_code == 200
    made = []
    for name, ptype, time, lines in projects:
        project = auth_client.post(f"/api/points/{uid}/projects", json={"name": name, "type": ptype, "time": time}).json()
        ids = []
        for line in lines:
            point = auth_client.post(f"/api/points/{uid}", json={"project_id": project["id"], "line": line})
            assert point.status_code == 200, point.text
            ids.append(point.json()["id"])
        made.append({"id": project["id"], "points": ids})
    return made


_PROJECTS = [("新实习", "internship", "2024.06-2024.09", ["清洗数据", "搭建看板", "写周报"]),
             ("旧实习", "internship", "2023.06-2023.09", ["做调研"]),
             ("课程项目", "project", "2022.09-2023.06", ["做推荐", "写论文"])]


def _request(made, picks, **overrides):
    """picks: [(project index, [point indexes])]"""
    body = {"jd": {"company": "字节", "position": "产品实习生", "text": "招聘产品实习生"},
            "selection": [{"project_id": made[i]["id"], "point_ids": [made[i]["points"][j] for j in js]}
                          for i, js in picks]}
    body.update(overrides)
    return ResumeCreateRequest(**body)


def _create_resume(auth_client, uid=None, made=None, scenario="campus_recruit", **overrides):
    uid = uid or _uid()
    made = made or _user(auth_client, uid, _PROJECTS)
    snap = _run(snapshot_service.create(uid, _request(made, [(0, [0, 1]), (2, [1])], scenario=scenario, **overrides)))
    return uid, made, snap


def _lines(snapshot, key):
    module = next(m for m in snapshot.modules if m.key == key)
    return [[p["line"] for p in e["points"]] for e in module.content]


def test_create_returns_a_draft_snapshot(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid)
    assert snap.status == "draft" and snap.applied_to is None and snap.scenario == "campus_recruit"
    assert snap.id and snap.created_at == snap.updated_at
    assert (snap.jd.company, snap.jd.position, snap.jd.text) == ("字节", "产品实习生", "招聘产品实习生")
    assert snap.title == "字节 · 产品实习生"
    assert [m.key for m in snap.modules] == ["basic_info", "education", "internship_experience", "project_experience"]
    assert _lines(snap, "internship_experience") == [["清洗数据", "搭建看板"]]
    assert _lines(snap, "project_experience") == [["写论文"]]
    row = resume_row(uid)
    assert row is not None and snap.id in row["data"]["resumes"]


def test_create_assigns_new_ids_and_uses_given_title(auth_client, uid):
    uid, made, first = _create_resume(auth_client, uid)
    second = _run(snapshot_service.create(uid, _request(made, [(1, [0])], scenario="campus_recruit", title="我的简历")))
    assert first.id != second.id and second.title == "我的简历"


def test_create_scenario_comes_from_request_then_default_then_error(auth_client, uid, make_user):
    made = _user(auth_client, uid, _PROJECTS, default_scenario="campus_recruit")
    assert _run(snapshot_service.create(uid, _request(made, [(0, [0])]))).scenario == "campus_recruit"
    assert _run(snapshot_service.create(uid, _request(made, [(0, [0])], scenario="internship"))).scenario == "internship"
    other, other_client = make_user()
    uid2 = other["user_id"]
    made2 = _user(other_client, uid2, _PROJECTS)
    with pytest.raises(Exception) as err:
        _run(snapshot_service.create(uid2, _request(made2, [(0, [0])])))
    assert getattr(err.value, "code", None) == "SCENARIO_REQUIRED"
    assert resume_row(uid2) is None


def test_create_invalid_user_id_is_400_and_writes_nothing():
    before = _digest()
    req = ResumeCreateRequest(jd={"text": "jd"}, selection=[{"project_id": "p", "point_ids": ["q"]}], scenario="internship")
    with pytest.raises(Exception) as err:
        _run(snapshot_service.create("bad.id", req))
    assert (err.value.status_code, err.value.code) == (400, "INVALID_USER_ID")
    assert _digest() == before


def test_create_invalid_selection_saves_nothing(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid)
    before = resume_row(uid)
    assert before is not None
    bad = _request(made, [(0, [0])], scenario="campus_recruit")
    bad.selection[0].point_ids = [made[1]["points"][0]]
    with pytest.raises(ResumeSnapshotException) as err:
        _run(snapshot_service.create(uid, bad))
    assert err.value.details["reason"] == "point_not_in_project"
    assert resume_row(uid) == before


def test_create_hidden_type_and_draft_points_are_rejected(auth_client, uid):
    made = _user(auth_client, uid, [("学生会", "campus", "2021.09-2022.06", ["组织活动"]),
                               ("某实习", "internship", "2023.06-2023.09", ["一条"])])
    with pytest.raises(ResumeSnapshotException) as err:
        _run(snapshot_service.create(uid, _request(made, [(0, [0])], scenario="social_recruit")))
    assert err.value.details["reason"] == "unknown_project"
    draft = auth_client.post(f"/api/points/{uid}", json={"project_id": made[1]["id"], "line": "草稿", "status": "draft"}).json()
    req = _request(made, [(1, [0])], scenario="internship")
    req.selection[0].point_ids = [draft["id"]]
    with pytest.raises(ResumeSnapshotException) as err:
        _run(snapshot_service.create(uid, req))
    assert err.value.details["reason"] == "unknown_point"


def test_snapshot_is_frozen_against_later_library_and_profile_changes(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid)
    before = snapshot_service.get(uid, snap.id).model_dump(mode="json")
    first_point = made[0]["points"][0]
    assert auth_client.patch(f"/api/points/{uid}/{first_point}", json={"line": "改过的原文"}).status_code == 200
    assert auth_client.post(f"/api/points/{uid}/{made[0]['points'][1]}/status", json={"action": "archive"}).status_code == 200
    assert auth_client.post(f"/api/profile/{uid}", json={"user_id": uid, "basic_info": {"name": "李四"}}).status_code == 200
    after = snapshot_service.get(uid, snap.id).model_dump(mode="json")
    assert after == before
    assert _lines(snapshot_service.get(uid, snap.id), "internship_experience") == [["清洗数据", "搭建看板"]]


def test_get_reads_only_the_snapshot_file_not_the_library(auth_client, uid, monkeypatch):
    uid, made, snap = _create_resume(auth_client, uid)

    def boom(*args, **kwargs):
        raise AssertionError("get must not read the point library or the profile")

    monkeypatch.setattr(database.Database, "load_point_library", staticmethod(boom))
    monkeypatch.setattr(database.Database, "get_profile", staticmethod(boom))
    monkeypatch.setattr(snapshot_service, "build_structure", boom)
    assert snapshot_service.get(uid, snap.id).id == snap.id


def test_list_is_newest_first_filters_by_status_and_has_summaries(auth_client, uid):
    uid, made, first = _create_resume(auth_client, uid)
    second = _run(snapshot_service.create(uid, _request(made, [(1, [0])], scenario="internship", title="第二份")))
    listed = _run_list(uid)
    assert [r.id for r in listed] == [second.id, first.id]
    dumped = listed[0].model_dump(mode="json")
    assert "modules" not in dumped
    assert set(dumped) == {"id", "title", "status", "scenario", "jd", "applied_to", "created_at", "updated_at"}
    assert [r.id for r in _run_list(uid, "draft")] == [second.id, first.id]
    assert _run_list(uid, "submitted") == [] and _run_list(uid, "archived") == []


def _run_list(uid, status=None):
    return snapshot_service.list_resumes(uid, status)


def test_list_for_a_user_without_resumes_is_empty():
    assert snapshot_service.list_resumes(_uid()) == []


def test_get_unknown_resume_is_404_with_truncated_id(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid)
    with pytest.raises(ResumeSnapshotException) as err:
        snapshot_service.get(uid, "x" * 300)
    assert (err.value.status_code, err.value.code) == (404, "RESUME_NOT_FOUND")
    assert len(err.value.details["resume_id"]) == 64


def test_users_cannot_see_each_others_resumes(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid)
    other = _uid()
    with pytest.raises(ResumeSnapshotException) as err:
        snapshot_service.get(other, snap.id)
    assert err.value.code == "RESUME_NOT_FOUND"
    assert snapshot_service.list_resumes(other) == []


def test_list_and_get_write_nothing(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid)
    before = _digest()
    snapshot_service.list_resumes(uid)
    snapshot_service.list_resumes(uid, "draft")
    snapshot_service.get(uid, snap.id)
    assert _digest() == before


def test_create_does_not_touch_user_or_point_library_rows(auth_client, uid):
    made = _user(auth_client, uid, _PROJECTS)
    before = _non_resume_digest()
    _run(snapshot_service.create(uid, _request(made, [(0, [0])], scenario="campus_recruit")))
    assert _non_resume_digest() == before


# ---------------------------------------------------------------- 2.1 update, submit, archive

from datetime import datetime, timezone  # noqa: E402

from app.models import ResumeUpdateRequest as UpdateRequest, SubmitRequest as SubmitReq  # noqa: E402


def _conflict(call, status, action):
    with pytest.raises(ResumeSnapshotException) as err:
        call()
    assert (err.value.status_code, err.value.code) == (409, "RESUME_STATUS_CONFLICT")
    assert err.value.details == {"status": status, "action": action}


def test_update_changes_only_given_fields_and_keeps_modules(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid)
    out = snapshot_service.update(uid, snap.id, UpdateRequest(jd={"company": "美团"}))
    assert (out.jd.company, out.jd.position, out.jd.text) == ("美团", "产品实习生", "招聘产品实习生")
    assert out.title == snap.title and out.modules == snap.modules and out.status == "draft"
    assert out.created_at == snap.created_at and out.updated_at > snap.updated_at
    out = snapshot_service.update(uid, snap.id, UpdateRequest(title="新标题", jd={"text": "新 JD"}))
    assert (out.title, out.jd.text, out.jd.company) == ("新标题", "新 JD", "美团")
    assert snapshot_service.get(uid, snap.id) == out


def test_update_empty_body_is_not_a_write(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid)
    out = snapshot_service.update(uid, snap.id, UpdateRequest())
    assert out.updated_at == snap.updated_at


def test_update_unknown_and_non_draft(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid)
    with pytest.raises(ResumeSnapshotException) as err:
        snapshot_service.update(uid, "nope", UpdateRequest(title="x"))
    assert err.value.code == "RESUME_NOT_FOUND"
    snapshot_service.submit(uid, snap.id, SubmitReq())
    _conflict(lambda: snapshot_service.update(uid, snap.id, UpdateRequest(title="x")), "submitted", "update")


def test_submit_defaults_from_jd_and_records_application(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid)
    out = snapshot_service.submit(uid, snap.id, SubmitReq())
    assert out.status == "submitted" and out.applied_to.company == "字节" and out.applied_to.position == "产品实习生"
    assert out.applied_to.channel == "" and out.applied_to.applied_at.tzinfo is not None
    assert out.modules == snap.modules and out.updated_at > snap.updated_at


def test_submit_uses_given_values_and_treats_naive_time_as_utc(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid)
    out = snapshot_service.submit(uid, snap.id, SubmitReq(
        company="腾讯", position="运营", channel="官网", applied_at=datetime(2026, 12, 20, 9, 0)))
    assert (out.applied_to.company, out.applied_to.position, out.applied_to.channel) == ("腾讯", "运营", "官网")
    assert out.applied_to.applied_at == datetime(2026, 12, 20, 9, 0, tzinfo=timezone.utc)
    # JD itself is unchanged
    assert out.jd.company == "字节"


def test_submit_without_company_or_position_is_422_and_stays_draft(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid, jd={"text": "只有 JD 原文"})
    with pytest.raises(ResumeSnapshotException) as err:
        snapshot_service.submit(uid, snap.id, SubmitReq(company="腾讯"))
    assert (err.value.status_code, err.value.code) == (422, "APPLICATION_INCOMPLETE")
    assert snapshot_service.get(uid, snap.id).status == "draft"
    out = snapshot_service.submit(uid, snap.id, SubmitReq(company="腾讯", position="运营"))
    assert out.status == "submitted"


def test_submit_only_from_draft(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid)
    snapshot_service.submit(uid, snap.id, SubmitReq())
    _conflict(lambda: snapshot_service.submit(uid, snap.id, SubmitReq()), "submitted", "submit")
    other = _run(snapshot_service.create(uid, _request(made, [(1, [0])], scenario="internship")))
    snapshot_service.archive(uid, other.id)
    _conflict(lambda: snapshot_service.submit(uid, other.id, SubmitReq()), "archived", "submit")


def test_archive_from_draft_or_submitted_keeps_application_and_is_terminal(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid)
    sub = snapshot_service.submit(uid, snap.id, SubmitReq(channel="官网"))
    out = snapshot_service.archive(uid, snap.id)
    assert out.status == "archived" and out.applied_to == sub.applied_to and out.updated_at > sub.updated_at
    _conflict(lambda: snapshot_service.archive(uid, snap.id), "archived", "archive")
    _conflict(lambda: snapshot_service.update(uid, snap.id, UpdateRequest(title="x")), "archived", "update")
    draft = _run(snapshot_service.create(uid, _request(made, [(1, [0])], scenario="internship")))
    assert snapshot_service.archive(uid, draft.id).applied_to is None


def test_status_filter_after_transitions(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid)
    snapshot_service.submit(uid, snap.id, SubmitReq())
    assert [r.id for r in snapshot_service.list_resumes(uid, "submitted")] == [snap.id]
    assert snapshot_service.list_resumes(uid, "draft") == []


def test_other_resumes_are_untouched_by_a_transition(auth_client, uid):
    uid, made, a = _create_resume(auth_client, uid)
    b = _run(snapshot_service.create(uid, _request(made, [(1, [0])], scenario="internship")))
    before = snapshot_service.get(uid, b.id)
    snapshot_service.submit(uid, a.id, SubmitReq())
    assert snapshot_service.get(uid, b.id) == before


# ---------------------------------------------------------------- 2.2 sync

def _sync(uid, rid):
    return _run(snapshot_service.sync(uid, rid))


def _pt(snapshot, point_id):
    for m in snapshot.modules:
        if m.key.endswith("_experience"):
            for e in m.content:
                for p in e["points"]:
                    if p["id"] == point_id:
                        return p
    return None


def test_sync_refreshes_changed_points_and_project_fields(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid)
    p0 = made[0]["points"][0]
    assert auth_client.patch(f"/api/points/{uid}/{p0}", json={"line": "新的原文", "tags": ["Python"]}).status_code == 200
    assert auth_client.patch(f"/api/points/{uid}/projects/{made[0]['id']}", json={"name": "改名公司", "role": "新角色"}).status_code == 200
    result = _sync(uid, snap.id)
    assert result.unsynced_points == [] and result.dropped_modules == []
    point = _pt(result.resume, p0)
    assert (point["line"], point["tags"], point["version"]) == ("新的原文", ["Python"], 2)
    project = next(m for m in result.resume.modules if m.key == "internship_experience").content[0]["project"]
    assert (project["name"], project["role"], project["type"]) == ("改名公司", "新角色", "internship")
    assert result.resume.updated_at > snap.updated_at and result.resume.status == "draft"
    assert snapshot_service.get(uid, snap.id) == result.resume


def test_sync_keeps_selection_and_order_and_does_not_add_new_points(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid)
    new = auth_client.post(f"/api/points/{uid}", json={"project_id": made[0]["id"], "line": "新增的点"}).json()
    result = _sync(uid, snap.id)
    assert _lines(result.resume, "internship_experience") == _lines(snap, "internship_experience")
    assert _pt(result.resume, new["id"]) is None
    assert [m.key for m in result.resume.modules] == [m.key for m in snap.modules]


def test_sync_unavailable_point_keeps_original_text(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid)
    p1 = made[0]["points"][1]
    assert auth_client.post(f"/api/points/{uid}/{p1}/status", json={"action": "archive"}).status_code == 200
    result = _sync(uid, snap.id)
    assert [(u.point_id, u.project_id, u.line, u.reason) for u in result.unsynced_points] == \
        [(p1, made[0]["id"], "搭建看板", "unavailable")]
    assert _pt(result.resume, p1)["line"] == "搭建看板"


def test_sync_moved_point_is_not_pulled_into_the_other_project(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid)
    p0 = made[0]["points"][0]
    assert auth_client.patch(f"/api/points/{uid}/{p0}", json={"project_id": made[1]["id"], "line": "挪走后改的"}).status_code == 200
    result = _sync(uid, snap.id)
    assert [(u.point_id, u.reason) for u in result.unsynced_points] == [(p0, "moved")]
    assert _pt(result.resume, p0)["line"] == "清洗数据"
    assert _lines(result.resume, "internship_experience") == [["清洗数据", "搭建看板"]]


def test_sync_deleted_point_and_project_are_unavailable(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid)
    p = made[2]["points"][1]
    assert auth_client.delete(f"/api/points/{uid}/{p}").status_code == 200
    result = _sync(uid, snap.id)
    assert [(u.point_id, u.reason) for u in result.unsynced_points] == [(p, "unavailable")]
    assert _lines(result.resume, "project_experience") == [["写论文"]]


def test_sync_profile_modules_follow_the_current_profile_and_report_dropped(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid)
    assert auth_client.post(f"/api/profile/{uid}", json={"user_id": uid, "basic_info": {"name": "李四"}, "skills": ["SQL"], "education": []}).status_code == 200
    result = _sync(uid, snap.id)
    basic = next(m for m in result.resume.modules if m.key == "basic_info").content
    assert basic["name"] == "李四"
    assert "skills" in [m.key for m in result.resume.modules]
    assert "education" in result.dropped_modules and "education" not in [m.key for m in result.resume.modules]


def test_sync_is_idempotent_apart_from_updated_at(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid)
    a = _sync(uid, snap.id).resume
    b = _sync(uid, snap.id).resume
    assert a.model_dump(exclude={"updated_at"}) == b.model_dump(exclude={"updated_at"})


def test_sync_only_drafts_and_unknown(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid)
    snapshot_service.submit(uid, snap.id, SubmitReq())
    with pytest.raises(ResumeSnapshotException) as err:
        _sync(uid, snap.id)
    assert (err.value.code, err.value.details) == ("RESUME_STATUS_CONFLICT", {"status": "submitted", "action": "sync"})
    with pytest.raises(ResumeSnapshotException) as err:
        _sync(uid, "nope")
    assert err.value.code == "RESUME_NOT_FOUND"


def test_sync_uses_the_snapshot_scenario_not_the_default(auth_client, uid):
    made = _user(auth_client, uid, _PROJECTS, default_scenario="social_recruit")
    snap = _run(snapshot_service.create(uid, _request(made, [(0, [0])], scenario="campus_recruit")))
    assert _sync(uid, snap.id).resume.scenario == "campus_recruit"


def test_sync_concurrent_with_submit_never_loses_a_write(auth_client, uid, monkeypatch):
    uid, made, snap = _create_resume(auth_client, uid)
    real = snapshot_service.build_structure

    async def slow(user_id, scenario):
        await asyncio.sleep(0.05)  # really yields the event loop
        return await real(user_id, scenario)

    monkeypatch.setattr(snapshot_service, "build_structure", slow)

    async def both():
        async def submit_soon():
            await asyncio.sleep(0.01)
            return snapshot_service.submit(uid, snap.id, SubmitReq())

        return await asyncio.gather(snapshot_service.sync(uid, snap.id), submit_soon(), return_exceptions=True)

    sync_out, submit_out = _run(both())
    final = snapshot_service.get(uid, snap.id)
    assert submit_out.status == "submitted" and final.status == "submitted" and final.applied_to is not None
    assert isinstance(sync_out, ResumeSnapshotException) and sync_out.code == "RESUME_STATUS_CONFLICT"
    assert sync_out.details["status"] == "submitted"


# ---------------------------------------------------------------- 2.3 copy, delete

def test_copy_makes_a_new_draft_in_any_status(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid)
    snapshot_service.submit(uid, snap.id, SubmitReq(channel="官网"))
    snapshot_service.archive(uid, snap.id)
    original = snapshot_service.get(uid, snap.id)
    new = snapshot_service.copy(uid, snap.id)
    assert new.id != snap.id and new.status == "draft" and new.applied_to is None
    assert new.title == snap.title + "（副本）"
    assert new.modules == snap.modules and new.jd == snap.jd and new.scenario == snap.scenario
    assert new.created_at == new.updated_at and new.created_at >= original.created_at
    assert snapshot_service.get(uid, snap.id) == original
    assert [r.id for r in snapshot_service.list_resumes(uid)][0] == new.id


def test_copy_is_independent_of_the_original(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid)
    new = snapshot_service.copy(uid, snap.id)
    snapshot_service.update(uid, new.id, UpdateRequest(jd={"company": "别家"}))
    assert snapshot_service.get(uid, snap.id).jd.company == "字节"


def test_copy_title_is_truncated_to_100(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid, title="t" * 96)
    assert len(snapshot_service.copy(uid, snap.id).title) == 100
    assert snapshot_service.copy(uid, snap.id).title.endswith("（副本）")
    uid2, made2, snap2 = _create_resume(auth_client, uid, title="t" * 100)
    new = snapshot_service.copy(uid2, snap2.id)
    assert len(new.title) == 100 and new.title.endswith("（副本）")


def test_copy_unknown_is_404(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid)
    with pytest.raises(ResumeSnapshotException) as err:
        snapshot_service.copy(uid, "nope")
    assert err.value.code == "RESUME_NOT_FOUND"


def test_delete_removes_in_any_status_and_leaves_others(auth_client, uid):
    uid, made, a = _create_resume(auth_client, uid)
    b = _run(snapshot_service.create(uid, _request(made, [(1, [0])], scenario="internship")))
    snapshot_service.submit(uid, a.id, SubmitReq())
    assert snapshot_service.delete(uid, a.id) is None
    with pytest.raises(ResumeSnapshotException) as err:
        snapshot_service.get(uid, a.id)
    assert err.value.code == "RESUME_NOT_FOUND"
    assert [r.id for r in snapshot_service.list_resumes(uid)] == [b.id]
    with pytest.raises(ResumeSnapshotException) as err:
        snapshot_service.delete(uid, a.id)
    assert err.value.code == "RESUME_NOT_FOUND"


def test_delete_does_not_touch_library_or_profile(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid)
    before = _non_resume_digest()
    snapshot_service.copy(uid, snap.id)
    snapshot_service.delete(uid, snap.id)
    assert _non_resume_digest() == before


# ---------------------------------------------------------------- 2.4 HTTP

def _http_body(made, picks, **overrides):
    return _request(made, picks, **overrides).model_dump(mode="json", exclude_none=True)


def _http_create(auth_client, uid=None, made=None):
    uid = uid or _uid()
    made = made or _user(auth_client, uid, _PROJECTS)
    resp = auth_client.post(f"/api/resumes/{uid}", json=_http_body(made, [(0, [0, 1]), (2, [1])], scenario="campus_recruit"))
    assert resp.status_code == 201, resp.text
    return uid, made, resp.json()


def test_http_full_flow(auth_client, uid):
    uid, made, snap = _http_create(auth_client, uid)
    base = f"/api/resumes/{uid}"
    assert snap["status"] == "draft" and snap["title"] == "字节 · 产品实习生"
    assert auth_client.get(f"{base}/{snap['id']}").json() == snap
    listed = auth_client.get(base).json()
    assert [r["id"] for r in listed] == [snap["id"]] and "modules" not in listed[0]
    patched = auth_client.patch(f"{base}/{snap['id']}", json={"title": "改名"}).json()
    assert patched["title"] == "改名"
    synced = auth_client.post(f"{base}/{snap['id']}/sync")
    assert synced.status_code == 200 and set(synced.json()) == {"resume", "unsynced_points", "dropped_modules"}
    submitted = auth_client.post(f"{base}/{snap['id']}/submit")
    assert submitted.status_code == 200 and submitted.json()["status"] == "submitted"
    assert auth_client.post(f"{base}/{snap['id']}/submit", json={"channel": "x"}).status_code == 409
    copied = auth_client.post(f"{base}/{snap['id']}/copy")
    assert copied.status_code == 201 and copied.json()["status"] == "draft"
    assert auth_client.post(f"{base}/{snap['id']}/archive").json()["status"] == "archived"
    assert [r["id"] for r in auth_client.get(base, params={"status": "archived"}).json()] == [snap["id"]]
    deleted = auth_client.delete(f"{base}/{snap['id']}")
    assert deleted.status_code == 200 and deleted.json() == {"success": True, "id": snap["id"]}
    assert auth_client.get(f"{base}/{snap['id']}").status_code == 404


def test_http_error_bodies_and_codes(auth_client, uid):
    uid, made, snap = _http_create(auth_client, uid)
    base = f"/api/resumes/{uid}"
    gone = auth_client.get(f"{base}/nope")
    assert gone.status_code == 404 and gone.json()["code"] == "RESUME_NOT_FOUND"
    assert auth_client.get("/api/resumes/bad.id").status_code == 403
    assert auth_client.get("/api/resumes/bad.id").json()["code"] == "ACCESS_DENIED"
    assert auth_client.get(f"{base}", params={"status": "weird"}).status_code == 422
    assert auth_client.post(base, json={}).status_code == 422
    assert auth_client.post(base, json={**_http_body(made, [(0, [0])], scenario="campus_recruit"), "x": 1}).status_code == 422
    resp = auth_client.post(base, json=_http_body(made, [(0, [0])]))
    assert resp.status_code == 400 and resp.json()["code"] == "SCENARIO_REQUIRED"
    bad = _http_body(made, [(0, [0])], scenario="campus_recruit")
    bad["selection"][0]["point_ids"] = [made[1]["points"][0]]
    resp = auth_client.post(base, json=bad)
    assert resp.status_code == 400 and resp.json()["code"] == "INVALID_SELECTION"
    assert resp.json()["details"]["reason"] == "point_not_in_project"
    noname = auth_client.post(base, json=_http_body(made, [(0, [0])], scenario="campus_recruit", jd={"text": "x"})).json()
    resp = auth_client.post(f"{base}/{noname['id']}/submit")
    assert resp.status_code == 422 and resp.json()["code"] == "APPLICATION_INCOMPLETE"
    assert auth_client.patch(f"{base}/{snap['id']}", json={"title": " "}).status_code == 422


def test_http_does_not_break_existing_resume_routes(auth_client, uid):
    paths = set(auth_client.get("/openapi.json").json()["paths"])
    assert "/api/resumes/{user_id}" in paths
    assert "/api/resume-selection/{user_id}" in paths
    assert not any(p.startswith("/api/resume/") for p in paths)


def test_http_routes_never_write_the_library_or_profile(auth_client, uid):
    uid, made, snap = _http_create(auth_client, uid)
    base = f"/api/resumes/{uid}"
    before = _non_resume_digest()
    for call in (lambda: auth_client.get(base), lambda: auth_client.get(f"{base}/{snap['id']}"),
                 lambda: auth_client.patch(f"{base}/{snap['id']}", json={"title": "t"}),
                 lambda: auth_client.post(f"{base}/{snap['id']}/sync"), lambda: auth_client.post(f"{base}/{snap['id']}/copy"),
                 lambda: auth_client.post(f"{base}/{snap['id']}/submit"), lambda: auth_client.post(f"{base}/{snap['id']}/archive"),
                 lambda: auth_client.delete(f"{base}/{snap['id']}")):
        call()
    assert _non_resume_digest() == before


# ---------------------------------------------------------------- review fix: malformed document is never overwritten

def test_malformed_top_level_file_is_not_treated_as_empty_or_overwritten(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid)
    Database.save_resumes(uid, [])
    with pytest.raises(Exception):
        _run(snapshot_service.create(uid, _request(made, [(1, [0])], scenario="internship")))
    assert resume_row(uid)["data"] == []


# ---------------------------------------------------------------- 无 JD 保存（change core-workspace）


def test_model_create_accepts_missing_jd():
    request = ResumeCreateRequest(selection=[{"project_id": "p-1", "point_ids": ["pt-1"]}])
    assert request.jd is None


def test_create_without_jd_returns_201_with_empty_jd_fields(auth_client, uid):
    made = _user(auth_client, uid, _PROJECTS)
    picks = [(0, [0, 1]), (2, [1])]
    with_jd = auth_client.post(f"/api/resumes/{uid}", json=_http_body(made, picks, scenario="campus_recruit"))
    assert with_jd.status_code == 201, with_jd.text
    body = _http_body(made, picks, scenario="campus_recruit", title="无 JD 简历")
    body.pop("jd")
    resp = auth_client.post(f"/api/resumes/{uid}", json=body)
    assert resp.status_code == 201, resp.text
    snap = resp.json()
    assert snap["status"] == "draft"
    assert (snap["jd"]["company"], snap["jd"]["position"], snap["jd"]["text"]) == ("", "", "")
    assert snap["modules"] == with_jd.json()["modules"]


def test_create_without_jd_or_title_uses_default_title(auth_client, uid):
    made = _user(auth_client, uid, _PROJECTS)
    body = _http_body(made, [(0, [0])], scenario="campus_recruit")
    body.pop("jd")
    resp = auth_client.post(f"/api/resumes/{uid}", json=body)
    assert resp.status_code == 201, resp.text
    assert resp.json()["title"] == "未命名简历"


# ---------------------------------------------------------------- 空白草稿与改场景（change workspace-editor-first）


def test_model_create_accepts_empty_selection_but_still_requires_the_field():
    assert ResumeCreateRequest(selection=[]).selection == []
    for bad in ({}, {"selection": [{"project_id": "p-1", "point_ids": []}]}):
        with pytest.raises(ValidationError):
            ResumeCreateRequest(**bad)


def test_model_update_rejects_unknown_scenario():
    assert UpdateRequest(scenario="internship").scenario == "internship"
    with pytest.raises(ValidationError):
        UpdateRequest(scenario="gov")


def test_create_blank_draft_keeps_only_profile_modules(auth_client, uid):
    _user(auth_client, uid, _PROJECTS)
    resp = auth_client.post(f"/api/resumes/{uid}", json={"title": "空白草稿", "scenario": "campus_recruit", "selection": []})
    assert resp.status_code == 201, resp.text
    snap = resp.json()
    assert snap["status"] == "draft" and snap["title"] == "空白草稿" and snap["markup"] is None
    assert [m["key"] for m in snap["modules"]] == ["basic_info", "education"]
    assert snap["jd"] == {"company": "", "position": "", "text": ""}


def test_create_blank_draft_still_follows_the_scenario_rules(auth_client, uid, make_user):
    _user(auth_client, uid, _PROJECTS, default_scenario="internship")
    resp = auth_client.post(f"/api/resumes/{uid}", json={"selection": []})
    assert resp.status_code == 201 and resp.json()["scenario"] == "internship"
    other, other_client = make_user()
    uid2 = other["user_id"]
    _user(other_client, uid2, _PROJECTS)
    resp = other_client.post(f"/api/resumes/{uid2}", json={"selection": []})
    assert resp.status_code == 400 and resp.json()["code"] == "SCENARIO_REQUIRED"
    assert resume_row(uid2) is None


def _blank_draft(auth_client, uid=None, scenario="campus_recruit"):
    uid = uid or _uid()
    _user(auth_client, uid, _PROJECTS)
    snap = _run(snapshot_service.create(uid, CreateRequest(title="空白草稿", scenario=scenario, selection=[])))
    return uid, snap


def test_update_scenario_on_a_blank_draft_changes_only_the_scenario(auth_client, uid):
    uid, blank = _blank_draft(auth_client, uid)
    saved = snapshot_service.save_source(uid, blank.id, "@[name](姓名: 张三)\n")
    out = snapshot_service.update(uid, blank.id, UpdateRequest(scenario="social_recruit"))
    assert out.scenario == "social_recruit" and out.status == "draft"
    assert out.modules == saved.modules and out.markup == saved.markup == "@[name](姓名: 张三)\n"
    assert out.jd == saved.jd and out.title == saved.title
    assert out.updated_at > saved.updated_at
    assert snapshot_service.get(uid, blank.id) == out


def test_update_scenario_to_the_same_value_is_not_a_write(auth_client, uid):
    uid, blank = _blank_draft(auth_client, uid)
    out = snapshot_service.update(uid, blank.id, UpdateRequest(scenario="campus_recruit"))
    assert out.updated_at == blank.updated_at


def test_update_scenario_to_the_same_value_on_a_draft_with_points_is_not_a_write(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid)
    out = snapshot_service.update(uid, snap.id, UpdateRequest(scenario=snap.scenario))
    assert out.scenario == snap.scenario and out.updated_at == snap.updated_at


def test_update_scenario_on_a_draft_with_points_is_409_and_writes_nothing(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid)
    before = resume_row(uid)
    assert before is not None
    with pytest.raises(ResumeSnapshotException) as err:
        snapshot_service.update(uid, snap.id, UpdateRequest(scenario="social_recruit", title="不该写进去"))
    assert (err.value.status_code, err.value.code) == (409, "SCENARIO_NOT_CHANGEABLE")
    assert err.value.details == {"status": "draft", "action": "scenario", "reason": "has_selection"}
    assert resume_row(uid) == before
    assert snapshot_service.get(uid, snap.id).title == snap.title


def test_update_scenario_on_a_non_draft_is_a_status_conflict(auth_client, uid):
    uid, made, snap = _create_resume(auth_client, uid)
    snapshot_service.submit(uid, snap.id, SubmitReq())
    _conflict(lambda: snapshot_service.update(uid, snap.id, UpdateRequest(scenario="social_recruit")),
              "submitted", "update")


def test_http_blank_draft_scenario_patch(auth_client, uid, make_user):
    _user(auth_client, uid, _PROJECTS)
    created = auth_client.post(f"/api/resumes/{uid}", json={"title": "空白草稿", "scenario": "campus_recruit", "selection": []})
    assert created.status_code == 201, created.text
    ok = auth_client.patch(f"/api/resumes/{uid}/{created.json()['id']}", json={"scenario": "social_recruit"})
    assert ok.status_code == 200 and ok.json()["scenario"] == "social_recruit"
    assert auth_client.patch(f"/api/resumes/{uid}/{created.json()['id']}", json={"scenario": "gov"}).status_code == 422
    other, other_client = make_user()
    uid2 = other["user_id"]
    made2 = _user(other_client, uid2, _PROJECTS)
    created2 = other_client.post(f"/api/resumes/{uid2}", json=_http_body(made2, [(0, [0, 1]), (2, [1])], scenario="campus_recruit"))
    assert created2.status_code == 201, created2.text
    refused = other_client.patch(f"/api/resumes/{uid2}/{created2.json()['id']}", json={"scenario": "internship"})
    assert refused.status_code == 409 and refused.json()["code"] == "SCENARIO_NOT_CHANGEABLE"
