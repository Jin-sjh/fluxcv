"""
Resume import: deterministic matching pure-function tests (task 2.1)

No I/O, no LLM, no DATA_DIR access.
"""

from datetime import datetime, timezone

from app.models.point import ExperiencePoint, Project
from app.modules.resume_import import matching


def _project(proj_id: str, name: str, org="", role="", time="", ptype="project") -> Project:
    now = datetime.now(timezone.utc)
    return Project(id=proj_id, name=name, organization=org, role=role, time=time, type=ptype, created_at=now, updated_at=now)


def _point(point_id: str, project_id: str, line: str, status="confirmed", source="human", version=1, tags=None, metric=None) -> ExperiencePoint:
    now = datetime.now(timezone.utc)
    return ExperiencePoint(
        id=point_id, project_id=project_id, line=line, tags=tags or [], metric=metric,
        status=status, source=source, version=version, updated_by="human",
        created_at=now, updated_at=now,
    )


class TestNormalizeAndSimilarity:
    def test_norm(self):
        assert matching.norm("  Python 开发！ ") == "python开发"
        assert matching.norm("A-B_C") == "abc"
        assert matching.norm("") == ""

    def test_similarity(self):
        assert matching.similarity("ABC", "abc") == 1.0
        assert matching.similarity("完全无关", "abcdefg") < 0.3


class TestMatchProject:
    def test_existing_same_name(self):
        projects = [_project("p1", "腾讯实习")]
        m = matching.match_project({"name": "腾讯实习", "organization": "腾讯", "role": "", "time": ""}, projects)
        assert m["kind"] == "existing"
        assert m["candidates"][0]["project_id"] == "p1"
        assert "same_name" in m["candidates"][0]["reasons"]

    def test_existing_same_org_role_time(self):
        projects = [_project("p1", "其他名字", org="腾讯科技", role="后端开发", time="2024.06-2024.09")]
        m = matching.match_project({"name": "新名字", "organization": "腾讯科技", "role": "后端开发", "time": "2024.06-2024.09"}, projects)
        assert m["kind"] == "existing"
        assert "same_org_role_time" in m["candidates"][0]["reasons"]

    def test_possible_duplicate_similar_name(self):
        projects = [_project("p1", "腾讯实习生项目经历")]
        m = matching.match_project({"name": "腾讯实习生项目", "organization": "", "role": "", "time": ""}, projects)
        assert m["kind"] == "possible_duplicate"
        assert "similar_name" in m["candidates"][0]["reasons"]

    def test_new_project(self):
        projects = [_project("p1", "腾讯实习")]
        m = matching.match_project({"name": "独立科研", "organization": "某实验室", "role": "助理", "time": "2023"}, projects)
        assert m["kind"] == "new"
        assert m["candidates"] == []

    def test_candidates_max_three_ordered(self):
        projects = [
            _project("p1", "腾讯实习A"),
            _project("p2", "腾讯实习AB"),
            _project("p3", "腾讯实习ABC"),
            _project("p4", "腾讯实习ABCD"),
        ]
        m = matching.match_project({"name": "腾讯实习", "organization": "", "role": "", "time": ""}, projects)
        assert len(m["candidates"]) <= 3
        sims = [c["_sim"] for c in m["candidates"]] if "_sim" in m["candidates"][0] else None
        assert m["candidates"][0]["name"] in {"腾讯实习A"}

    def test_same_org_role_time_requires_org_nonempty(self):
        projects = [_project("p1", "名字不同", org="", role="开发", time="2024")]
        m = matching.match_project({"name": "完全不同", "organization": "", "role": "开发", "time": "2024"}, projects)
        assert m["kind"] == "new"


class TestMatchPoint:
    def test_existing_in_target_project(self):
        points = [_point("pt1", "p1", "搭建了数据看板")]
        d = matching.match_point({"line": "搭建了 数据看板"}, "p1", points)
        assert d["kind"] == "existing"
        assert d["existing_point_id"] == "pt1"

    def test_existing_includes_archived(self):
        points = [_point("pt1", "p1", "搭建了数据看板", status="archived")]
        d = matching.match_point({"line": "搭建了数据看板"}, "p1", points)
        assert d["kind"] == "existing"

    def test_possible_duplicate_similar(self):
        points = [_point("pt1", "p1", "搭建了数据看板并优化查询")]
        d = matching.match_point({"line": "搭建了数据看板并优化了查询"}, "p1", points)
        assert d["kind"] == "possible_duplicate"
        assert d["existing_point_id"] == "pt1"

    def test_no_duplicate_in_other_project(self):
        points = [_point("pt1", "p2", "搭建了数据看板")]
        d = matching.match_point({"line": "搭建了数据看板"}, "p1", points)
        assert d["kind"] == "none"

    def test_in_batch_duplicate(self):
        seen_in_batch = {"搭建了 数据看板"}
        d = matching.match_point({"line": "搭建了数据看板"}, "p1", [], seen_in_batch=seen_in_batch)
        assert d["kind"] == "existing"


class TestSuggestedUpdateEligibility:
    def test_eligible_update(self):
        point = _point("pt1", "p1", "搭建数据看板", status="draft", source="ai", version=3, tags=["Python"], metric=None)
        candidate = {
            "point_id": "pt1", "line": "搭建数据看板", "new_line": "搭建数据看板并优化",
            "new_tags": None, "new_metric": None,
        }
        res = matching.eligible_suggested_update(candidate, [point], {"p1": "项目A"})
        assert res is not None
        assert res["old"]["line"] == "搭建数据看板"
        assert res["new"]["line"] == "搭建数据看板并优化"
        assert res["expected_version"] == 3
        assert res["project_id"] == "p1"
        assert res["project_name"] == "项目A"

    def test_no_change_dropped(self):
        point = _point("pt1", "p1", "搭建数据看板", status="draft", source="ai", version=1)
        candidate = {"point_id": "pt1", "line": "搭建数据看板", "new_line": "搭建数据看板", "new_tags": None, "new_metric": None}
        assert matching.eligible_suggested_update(candidate, [point], {"p1": "项目A"}) is None

    def test_human_source_dropped(self):
        point = _point("pt1", "p1", "搭建数据看板", status="confirmed", source="human", version=1)
        candidate = {"point_id": "pt1", "line": "搭建数据看板", "new_line": "搭建新看板", "new_tags": None, "new_metric": None}
        assert matching.eligible_suggested_update(candidate, [point], {"p1": "项目A"}) is None

    def test_locked_or_archived_dropped(self):
        for status in ("locked", "archived"):
            point = _point("pt1", "p1", "搭建数据看板", status=status, source="ai", version=1)
            candidate = {"point_id": "pt1", "line": "搭建数据看板", "new_line": "搭建新看板", "new_tags": None, "new_metric": None}
            assert matching.eligible_suggested_update(candidate, [point], {"p1": "项目A"}) is None

    def test_missing_point_dropped(self):
        candidate = {"point_id": "unknown", "line": "x", "new_line": "y", "new_tags": None, "new_metric": None}
        assert matching.eligible_suggested_update(candidate, [], {}) is None

    def test_new_contains_only_changed_fields(self):
        point = _point("pt1", "p1", "搭建数据看板", status="draft", source="ai", version=2, tags=["Python"], metric="30%")
        candidate = {
            "point_id": "pt1", "line": "搭建数据看板", "new_line": None,
            "new_tags": ["Python", "SQL"], "new_metric": None,
        }
        res = matching.eligible_suggested_update(candidate, [point], {"p1": "项目A"})
        assert "line" not in res["new"]
        assert "tags" in res["new"]
        assert "metric" not in res["new"]
