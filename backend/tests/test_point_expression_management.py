"""经历点表达式管理：add/set_default/set_direction/delete 四个服务方法的行为测试。

约定与 test_point_library.py 相同：
- `svc` 无状态，`uid` 每个测试隔离（conftest 清理数据库）；
- 错误断言用 (status_code, code) 二元组。
"""

import pytest

from app.exceptions import PointLibraryException
from app.models.point import PointCreate, ProjectCreate
from app.modules.point_library import PointLibraryService
from app.modules.tag_vocabulary.vocabulary import get_vocabulary


@pytest.fixture
def svc():
    return PointLibraryService()

# 运行时取词表内第一个标准标签名作为"词表内方向"，避免硬编码依赖词表数据。
IN_VOCAB_DIRECTION = get_vocabulary().tags[0].name
OUT_OF_VOCAB_DIRECTION = "一个词表里不存在的方向"


def _project(id="p1", name="Project One"):
    return {"id": id, "name": name}


def _point(**overrides):
    base = {
        "id": "pt1",
        "project_id": "p1",
        "line": "AI 应用",
        "tags": ["机器学习"],
        "metric": "90%",
        "status": "confirmed",
        "source": "ai",
        "version": 1,
        "created_at": "2026-01-01T00:00:00Z",
        "updated_at": "2026-01-01T00:00:00Z",
    }
    base.update(overrides)
    return base


def _expr(id="ex1", direction=None, created="2026-01-01T00:00:00Z", **overrides):
    base = {
        "id": id,
        "line": "AI 应用",
        "tags": ["机器学习"],
        "metric": "90%",
        "direction": direction,
        "is_default": True,
        "source": "ai",
        "created_at": created,
    }
    base.update(overrides)
    return base


def _seed(svc, uid, point_overrides=None, expressions=None):
    """建真实项目/点后直改库：把点改名为 pt1/p1、套用 overrides、按需注入多表达式。

    绕过 PointCreate（它会无条件派生并覆盖 expressions，无法注入多条表达）。
    """
    project = svc.create_project(uid, ProjectCreate(name="Project One"))
    base = _point(**(point_overrides or {}))
    created = svc.create_point(
        uid,
        PointCreate(project_id=project.id, line=base["line"], tags=base["tags"], metric=base["metric"]),
    )
    data = svc._load(uid)
    stored = data["points"].pop(created.id)
    stored["id"] = "pt1"
    stored["project_id"] = "p1"
    if expressions is None:
        # 无显式表达式时，把唯一默认表达的 id 规约为 "ex1"（测试按 ex1 引用默认表达）
        stored["expressions"][0]["id"] = "ex1"
    for key, value in base.items():
        if key != "expressions":
            stored[key] = value
    for key, value in (point_overrides or {}).items():
        stored[key] = value
    if expressions is not None:
        stored["expressions"] = expressions
    data["points"]["pt1"] = stored
    svc._save(uid, data)
    return svc.get_point(uid, "pt1")


def _error(fn):
    with pytest.raises(PointLibraryException) as exc:
        fn()
    return exc.value


# ------------------------------------------------------------------ add

def test_add_expression_appends_non_default_and_bumps_version(svc, uid):
    point = _seed(svc, uid)
    base_version = point.version

    updated = svc.add_expression(
        uid,
        "pt1",
        {"line": "后端·全栈", "tags": ["Go"], "metric": "60%", "direction": IN_VOCAB_DIRECTION},
        actor="ai",
    )

    assert len(updated.expressions) == 2
    added = [e for e in updated.expressions if not e.is_default]
    assert len(added) == 1
    added = added[0]
    assert added.line == "后端·全栈"
    # tags 经标签归一："Go" 不在词表 → 不保存到表达上、进待归位
    assert added.tags == []
    assert added.metric == "60%"
    assert added.direction == IN_VOCAB_DIRECTION
    pending = svc._load(uid)["pending_tags"]
    assert "Go" in {entry["raw"] for entry in pending.values()}
    assert added.source == "ai"
    default = [e for e in updated.expressions if e.is_default]
    assert len(default) == 1
    assert default[0].id != added.id
    assert updated.version == base_version + 1

    # 历史快照必须包含全部表达式
    data = svc._load(uid)
    assert len(data["history"]["pt1"][-1]["snapshot"]["expressions"]) == 2


def test_add_expression_in_vocab_direction_stays_clean(svc, uid):
    _seed(svc, uid)
    updated = svc.add_expression(
        uid,
        "pt1",
        {"line": "后端·全栈", "tags": ["数据分析"], "metric": "60%", "direction": IN_VOCAB_DIRECTION},
        "ai",
    )
    added = [e for e in updated.expressions if not e.is_default][0]
    assert added.direction == IN_VOCAB_DIRECTION
    assert added.tags == ["数据分析"]
    assert svc._load(uid)["pending_tags"] == {}


def test_add_expression_out_of_vocab_direction_goes_pending(svc, uid):
    _seed(svc, uid)
    updated = svc.add_expression(
        uid,
        "pt1",
        {"line": "后端·全栈", "tags": ["Go"], "metric": "60%", "direction": OUT_OF_VOCAB_DIRECTION},
        "ai",
    )
    added = [e for e in updated.expressions if not e.is_default][0]
    # 方向是自由标签、不要求命中词表即可写入：词表外保留原文到表达上 + 进待归位（AC4）
    assert added.direction == OUT_OF_VOCAB_DIRECTION
    pending = svc._load(uid)["pending_tags"]
    assert OUT_OF_VOCAB_DIRECTION in {entry["raw"] for entry in pending.values()}


def test_direction_normalizes_reference_and_custom_forms(svc, uid):
    """delta 场景「方向按同一规则归一」：软参考方向取规范写法；自定义标签保持原名；均不进待归位。"""
    _seed(svc, uid)
    data = svc._load(uid)
    data["custom_tags"] = {"Agent 开发": "ai"}
    svc._save(uid, data)

    updated = svc.add_expression(
        uid,
        "pt1",
        {"line": "后端·全栈", "tags": ["数据分析"], "metric": "60%", "direction": " ai 应用 "},
        "ai",
    )
    added = [e for e in updated.expressions if not e.is_default][0]
    assert added.direction == "AI 应用"

    updated = svc.add_expression(
        uid,
        "pt1",
        {"line": "Agent 开发写法", "tags": ["数据分析"], "metric": "60%", "direction": "Agent 开发"},
        "ai",
    )
    added = [e for e in updated.expressions if not e.is_default and e.line == "Agent 开发写法"][0]
    assert added.direction == "Agent 开发"

    updated = svc.set_expression_direction(uid, "pt1", "ex1", " 前端·web ", "human")
    assert updated.expressions[0].direction == "前端·Web"
    assert svc._load(uid)["pending_tags"] == {}


def test_add_expression_rejects_unknown_point(svc, uid):
    err = _error(lambda: svc.add_expression(uid, "nope", {"line": "x", "tags": [], "metric": "1", "direction": None}, "ai"))
    assert (err.status_code, err.code) == (404, "POINT_NOT_FOUND")


def test_add_expression_rejects_human_source_point(svc, uid):
    _seed(svc, uid, point_overrides={"source": "human"})
    err = _error(lambda: svc.add_expression(uid, "pt1", {"line": "x", "tags": [], "metric": "1", "direction": None}, "ai"))
    assert (err.status_code, err.code) == (409, "POINT_PROTECTED")


@pytest.mark.parametrize("status", ["locked", "archived"])
def test_add_expression_rejects_locked_or_archived(svc, uid, status):
    _seed(svc, uid, point_overrides={"status": status})
    err = _error(lambda: svc.add_expression(uid, "pt1", {"line": "x", "tags": [], "metric": "1", "direction": None}, "human"))
    assert (err.status_code, err.code) == (409, "POINT_LOCKED")


# --------------------------------------------------------- set_default

def test_set_default_expression_switches_point_level_mirror(svc, uid):
    _seed(
        svc,
        uid,
        expressions=[
            _expr(id="ex1", line="AI 应用", tags=["机器学习"], metric="90%"),
            _expr(id="ex2", line="后端·全栈", tags=["Go"], metric="60%", is_default=False, created="2026-02-01T00:00:00Z"),
        ],
    )
    base_version = svc.get_point(uid, "pt1").version

    updated = svc.set_default_expression(uid, "pt1", "ex2", "human")

    assert updated.line == "后端·全栈"
    assert updated.tags == ["Go"]
    assert updated.metric == "60%"
    by_id = {e.id: e for e in updated.expressions}
    assert by_id["ex2"].is_default is True
    assert by_id["ex1"].is_default is False
    assert updated.version == base_version + 1
    assert svc._load(uid)["history"]["pt1"][-1]["action"] == "set_default"


def test_set_default_expression_unknown_expression(svc, uid):
    _seed(svc, uid)
    err = _error(lambda: svc.set_default_expression(uid, "pt1", "nope", "human"))
    assert (err.status_code, err.code) == (404, "EXPRESSION_NOT_FOUND")


def test_set_default_expression_unknown_point(svc, uid):
    svc.create_project(uid, ProjectCreate(name="Project One"))
    err = _error(lambda: svc.set_default_expression(uid, "nope", "ex1", "human"))
    assert (err.status_code, err.code) == (404, "POINT_NOT_FOUND")


def test_set_default_on_already_default_still_bumps_version(svc, uid):
    _seed(svc, uid)
    base_version = svc.get_point(uid, "pt1").version
    updated = svc.set_default_expression(uid, "pt1", "ex1", "human")
    assert updated.version == base_version + 1
    assert updated.expressions[0].is_default is True
    assert svc._load(uid)["history"]["pt1"][-1]["action"] == "set_default"


# --------------------------------------------------- set_direction

def test_set_expression_direction_updates_and_bumps_version(svc, uid):
    point = _seed(svc, uid)
    base_version = point.version
    updated = svc.set_expression_direction(uid, "pt1", "ex1", IN_VOCAB_DIRECTION, "human")
    assert updated.expressions[0].direction == IN_VOCAB_DIRECTION
    assert updated.version == base_version + 1
    assert svc._load(uid)["history"]["pt1"][-1]["action"] == "set_direction"


def test_set_expression_direction_out_of_vocab_goes_pending(svc, uid):
    _seed(svc, uid)
    updated = svc.set_expression_direction(uid, "pt1", "ex1", OUT_OF_VOCAB_DIRECTION, "human")
    # 词表外方向保留原文到表达上（AC4：不要求命中词表即可写入）+ 进待归位
    assert updated.expressions[0].direction == OUT_OF_VOCAB_DIRECTION
    pending = svc._load(uid)["pending_tags"]
    assert OUT_OF_VOCAB_DIRECTION in {entry["raw"] for entry in pending.values()}


def test_set_expression_direction_unknown_expression(svc, uid):
    _seed(svc, uid)
    err = _error(lambda: svc.set_expression_direction(uid, "pt1", "nope", IN_VOCAB_DIRECTION, "human"))
    assert (err.status_code, err.code) == (404, "EXPRESSION_NOT_FOUND")


# ----------------------------------------------------------- delete

def test_delete_non_default_expression(svc, uid):
    _seed(
        svc,
        uid,
        expressions=[
            _expr(id="ex1"),
            _expr(id="ex2", is_default=False, created="2026-02-01T00:00:00Z"),
            _expr(id="ex3", is_default=False, created="2026-03-01T00:00:00Z"),
        ],
    )
    base_version = svc.get_point(uid, "pt1").version
    updated = svc.delete_expression(uid, "pt1", "ex2", "human")
    ids = {e.id for e in updated.expressions}
    assert ids == {"ex1", "ex3"}
    assert [e for e in updated.expressions if e.is_default][0].id == "ex1"
    assert updated.version == base_version + 1
    assert svc._load(uid)["history"]["pt1"][-1]["action"] == "delete_expression"


def test_delete_last_expression_rejected(svc, uid):
    _seed(svc, uid)
    err = _error(lambda: svc.delete_expression(uid, "pt1", "ex1", "human"))
    assert (err.status_code, err.code) == (409, "LAST_EXPRESSION")


def test_delete_default_promotes_earliest_created_at(svc, uid):
    _seed(
        svc,
        uid,
        expressions=[
            _expr(id="ex1", line="AI 应用", metric="90%"),
            _expr(id="ex2", line="后端·全栈", metric="60%", is_default=False, created="2026-02-01T00:00:00Z"),
            _expr(id="ex3", line="数据·算法", metric="70%", is_default=False, created="2026-03-01T00:00:00Z"),
        ],
    )
    updated = svc.delete_expression(uid, "pt1", "ex1", "human")
    promoted = [e for e in updated.expressions if e.is_default]
    assert len(promoted) == 1
    assert promoted[0].id == "ex2"
    # 点级镜像换到新默认表达式
    assert updated.line == "后端·全栈"
    assert updated.metric == "60%"


def test_delete_default_promotes_id_tiebreak_when_created_at_equal(svc, uid):
    _seed(
        svc,
        uid,
        expressions=[
            _expr(id="ex1", created="2026-01-01T00:00:00Z"),
            _expr(id="exb", is_default=False, created="2026-02-01T00:00:00Z"),
            _expr(id="exa", is_default=False, created="2026-02-01T00:00:00Z"),
        ],
    )
    updated = svc.delete_expression(uid, "pt1", "ex1", "human")
    promoted = [e for e in updated.expressions if e.is_default]
    assert len(promoted) == 1
    # created_at 相同 → 取 id 最小
    assert promoted[0].id == "exa"


def test_delete_expression_unknown_expression(svc, uid):
    _seed(svc, uid)
    err = _error(lambda: svc.delete_expression(uid, "pt1", "nope", "human"))
    assert (err.status_code, err.code) == (404, "EXPRESSION_NOT_FOUND")


def test_delete_expression_rejects_locked_point(svc, uid):
    _seed(svc, uid, point_overrides={"status": "locked"})
    err = _error(lambda: svc.delete_expression(uid, "pt1", "ex1", "human"))
    assert (err.status_code, err.code) == (409, "POINT_LOCKED")


def test_delete_expression_ai_actor_rejected(svc, uid):
    _seed(
        svc,
        uid,
        expressions=[
            _expr(id="ex1"),
            _expr(id="ex2", is_default=False, created="2026-02-01T00:00:00Z"),
        ],
    )
    err = _error(lambda: svc.delete_expression(uid, "pt1", "ex2", "ai"))
    assert (err.status_code, err.code) == (409, "POINT_PROTECTED")
