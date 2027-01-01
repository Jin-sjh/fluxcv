"""
Background suggested-updates tasks: manager lifecycle, service validation,
HTTP contract, auth isolation, expiry, shutdown and usage logging.
"""

import asyncio
import json
import time
import types
import uuid

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.database import Database
from app.exceptions import InsufficientCredits
from app.main import app
from app.models.point import PointCreate, ProjectCreate
from app.models.resume_import import (
    LLMResumeImportSuggestions,
    SuggestedUpdate,
    SuggestedUpdateNew,
    SuggestedUpdateOld,
)
from app.modules.point_library.service import PointLibraryService
from app.modules.resume_import import service as import_service
from app.modules.resume_import.suggestion_tasks import (
    SUGGESTION_TASK_TTL_SECONDS,
    SuggestionTaskManager,
    suggestion_task_manager,
)
from app.services import credits, llm_gateway, llm_service
from app.services.llm_errors import GatewayError
from db_helpers import (
    business_digest,
    credit_transaction_rows,
    ensure_wallet,
    usage_rows,
    wallet_rows,
)

ADMIN_TOKEN = "test-admin-token-fixture"
PASSWORD = "super-secret-1"


# --------------------------------------------------------------------- helpers


def _update(point_id: str, line: str) -> SuggestedUpdate:
    return SuggestedUpdate(
        point_id=point_id,
        project_id="proj1",
        project_name="项目甲",
        old=SuggestedUpdateOld(line="旧描述", tags=["Python"], metric=None),
        new=SuggestedUpdateNew(line=line),
        expected_version=1,
    )


async def _wait_terminal(manager: SuggestionTaskManager, user_id: str, task_id: str):
    for _ in range(200):
        result = manager.get(user_id, task_id)
        if result is not None and result.status in ("succeeded", "failed"):
            return result
        await asyncio.sleep(0.01)
    raise AssertionError("task did not reach a terminal state")


def _seed_ai_point(client, uid, headers, line="旧描述"):
    resp = client.post(
        f"/api/points/{uid}/projects",
        json={"name": "项目甲", "type": "project"},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    project = resp.json()
    resp = client.post(
        f"/api/points/{uid}",
        json={"project_id": project["id"], "line": line, "actor": "ai", "tags": ["Python"]},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    return project, resp.json()


def _usage_rows():
    return usage_rows()


# ----------------------------------------------------------------- unit tests


class TestSuggestionTaskManager:
    def test_lifecycle_succeeded_and_compact_response(self):
        async def scenario():
            started = asyncio.Event()
            release = asyncio.Event()
            result = _update("pt1", "新描述")

            async def runner(user_id, text):
                started.set()
                await release.wait()
                return [result]

            manager = SuggestionTaskManager(
                runner=runner, ensure_can_call=lambda user_id: None,
            )
            created = manager.create("u1", "secret resume text")
            assert created.status == "pending"
            await started.wait()

            running = manager.get("u1", created.task_id)
            assert running.status == "running"
            assert running.model_dump(exclude_unset=True) == {
                "task_id": created.task_id,
                "status": "running",
            }
            # Other user cannot see the task.
            assert manager.get("u2", created.task_id) is None

            release.set()
            done = await _wait_terminal(manager, "u1", created.task_id)
            assert done.status == "succeeded"
            dumped = done.model_dump(exclude_unset=True)
            assert set(dumped) == {"task_id", "status", "suggested_updates"}
            assert dumped["suggested_updates"][0]["point_id"] == "pt1"
            assert dumped["suggested_updates"][0]["new"]["line"] == "新描述"
            assert "secret resume text" not in repr(manager._records[created.task_id])

        asyncio.run(scenario())

    @pytest.mark.parametrize("kind", [
        "not_configured", "timeout", "upstream_error", "invalid_output",
    ])
    def test_gateway_error_reason_mapping(self, kind, caplog):
        async def scenario():
            secret = "sk-SUGGESTSECRET999999"

            async def runner(user_id, text):
                raise GatewayError(kind, f"raw upstream {secret} model-x")

            manager = SuggestionTaskManager(
                runner=runner, ensure_can_call=lambda user_id: None,
            )
            created = manager.create("u1", "resume text")
            done = await _wait_terminal(manager, "u1", created.task_id)
            assert done.status == "failed"
            assert done.reason == kind
            assert done.model_dump(exclude_unset=True) == {
                "task_id": created.task_id,
                "status": "failed",
                "reason": kind,
            }
            assert secret not in caplog.text
            assert "raw upstream" not in caplog.text

        asyncio.run(scenario())

    def test_unknown_gateway_kind_and_unexpected_error_map_to_upstream(self, caplog):
        async def scenario():
            async def bad_kind(user_id, text):
                raise GatewayError("weird_kind")

            manager = SuggestionTaskManager(
                runner=bad_kind, ensure_can_call=lambda user_id: None,
            )
            c1 = manager.create("u1", "text")
            d1 = await _wait_terminal(manager, "u1", c1.task_id)
            assert (d1.status, d1.reason) == ("failed", "upstream_error")

            async def boom(user_id, text):
                raise RuntimeError("boom sk-LEAK123456 model-name resume-raw-text")

            manager2 = SuggestionTaskManager(
                runner=boom, ensure_can_call=lambda user_id: None,
            )
            c2 = manager2.create("u1", "text")
            d2 = await _wait_terminal(manager2, "u1", c2.task_id)
            assert (d2.status, d2.reason) == ("failed", "upstream_error")

        asyncio.run(scenario())
        assert "sk-LEAK123456" not in caplog.text
        assert "model-name" not in caplog.text
        assert "resume-raw-text" not in caplog.text
        assert "RuntimeError" in caplog.text

    def test_create_insufficient_credits_raises_before_record_or_runner(self):
        seen = []
        runner_calls = []

        def deny(user_id):
            seen.append(user_id)
            raise InsufficientCredits(0)

        async def runner(user_id, text):
            runner_calls.append((user_id, text))
            return []

        manager = SuggestionTaskManager(runner=runner, ensure_can_call=deny)
        with pytest.raises(InsufficientCredits) as info:
            manager.create("u1", "secret resume text")
        assert seen == ["u1"]
        assert info.value.status_code == 402
        assert info.value.code == "INSUFFICIENT_CREDITS"
        assert info.value.details == {"balance": 0, "required": 1}
        assert manager._records == {}
        assert manager._handles == {}
        assert runner_calls == []

    def test_runner_insufficient_credits_maps_to_fixed_reason(self, caplog):
        async def scenario():
            async def runner(user_id, text):
                raise InsufficientCredits(0)

            manager = SuggestionTaskManager(
                runner=runner, ensure_can_call=lambda user_id: None,
            )
            created = manager.create("u1", "resume-raw-text")
            done = await _wait_terminal(manager, "u1", created.task_id)
            assert done.status == "failed"
            assert done.reason == "insufficient_credits"
            assert done.model_dump(exclude_unset=True) == {
                "task_id": created.task_id,
                "status": "failed",
                "reason": "insufficient_credits",
            }

        asyncio.run(scenario())
        assert "resume-raw-text" not in caplog.text

    def test_terminal_record_expires_after_ttl_but_running_does_not(self):
        async def scenario():
            now = [100.0]

            async def runner(user_id, text):
                return [_update("pt1", "新描述")]

            manager = SuggestionTaskManager(
                runner=runner,
                ensure_can_call=lambda user_id: None,
                clock=lambda: now[0],
                ttl_seconds=10,
            )
            created = manager.create("u1", "text")
            done = await _wait_terminal(manager, "u1", created.task_id)
            assert done.status == "succeeded"

            now[0] += 11
            assert manager.get("u1", created.task_id) is None

            started = asyncio.Event()
            release = asyncio.Event()

            async def slow(user_id, text):
                started.set()
                await release.wait()
                return []

            manager2 = SuggestionTaskManager(
                runner=slow,
                ensure_can_call=lambda user_id: None,
                clock=lambda: now[0],
                ttl_seconds=10,
            )
            c2 = manager2.create("u1", "text")
            await started.wait()
            now[0] += 10000
            assert manager2.get("u1", c2.task_id).status == "running"
            release.set()
            await _wait_terminal(manager2, "u1", c2.task_id)

        asyncio.run(scenario())

    def test_ttl_default_is_1800_seconds(self):
        assert SUGGESTION_TASK_TTL_SECONDS == 1800

    def test_shutdown_cancels_waits_and_clears(self):
        async def scenario():
            started = asyncio.Event()
            cancelled = asyncio.Event()

            async def runner(user_id, text):
                started.set()
                try:
                    await asyncio.sleep(60)
                except asyncio.CancelledError:
                    await asyncio.sleep(0)
                    cancelled.set()
                    raise

            manager = SuggestionTaskManager(
                runner=runner, ensure_can_call=lambda user_id: None,
            )
            created = manager.create("u1", "text")
            await started.wait()
            await manager.shutdown()
            assert cancelled.is_set()
            assert manager._records == {}
            assert manager._handles == {}
            assert manager.get("u1", created.task_id) is None

        asyncio.run(scenario())

    def test_shutdown_rejects_new_tasks(self):
        async def scenario():
            started = asyncio.Event()
            release = asyncio.Event()
            cancelled = asyncio.Event()

            async def runner(user_id, text):
                started.set()
                try:
                    await asyncio.sleep(60)
                except asyncio.CancelledError:
                    cancelled.set()
                    await release.wait()
                    raise

            manager = SuggestionTaskManager(
                runner=runner, ensure_can_call=lambda user_id: None,
            )
            created = manager.create("u1", "text")
            await started.wait()
            shutdown_task = asyncio.create_task(manager.shutdown())
            await cancelled.wait()
            with pytest.raises(RuntimeError):
                manager.create("u2", "new text")
            assert set(manager._records) == {created.task_id}
            assert set(manager._handles) == {created.task_id}
            release.set()
            await shutdown_task
            assert manager._records == {}
            assert manager._handles == {}
            assert manager.get("u1", created.task_id) is None

        asyncio.run(scenario())

    def test_external_cancel_removes_record_without_dangling_state(self):
        async def scenario():
            started = asyncio.Event()

            async def runner(user_id, text):
                started.set()
                await asyncio.sleep(60)

            manager = SuggestionTaskManager(
                runner=runner, ensure_can_call=lambda user_id: None,
            )
            created = manager.create("u1", "text")
            await started.wait()
            handle = manager._handles[created.task_id]
            handle.cancel()
            await asyncio.sleep(0)
            await asyncio.sleep(0)
            assert created.task_id not in manager._records
            assert manager.get("u1", created.task_id) is None

        asyncio.run(scenario())


class TestAnalyzeSuggestedUpdatesService:
    def _seed(self, user_id: str):
        svc = PointLibraryService()
        project = svc.create_project(user_id, ProjectCreate(name="项目甲", type="project"))
        ai_point = svc.create_point(
            user_id,
            PointCreate(project_id=project.id, line="旧描述", tags=["Python"], metric="10%", actor="ai"),
        )
        human_point = svc.create_point(
            user_id,
            PointCreate(project_id=project.id, line="人工点", actor="human"),
        )
        archived = svc.create_point(
            user_id,
            PointCreate(project_id=project.id, line="归档点", actor="ai"),
        )
        data = Database.load_point_library(user_id)
        data["points"][archived.id]["status"] = "archived"
        Database.save_point_library(user_id, data)
        return project, ai_point, human_point, archived

    def test_payload_compact_eligibility_filtering_and_purpose(self, monkeypatch):
        project, ai_point, human_point, archived = self._seed("u_svc")
        captured = {}

        async def fake_structured(purpose, response_model, messages, **kwargs):
            captured["purpose"] = purpose
            captured["model"] = response_model
            captured["messages"] = messages
            captured["user_id"] = kwargs.get("user_id")
            return LLMResumeImportSuggestions(suggested_updates=[
                {"point_id": ai_point.id, "new_line": "新描述", "new_tags": None, "new_metric": None},
                {"point_id": human_point.id, "new_line": "人工改", "new_tags": None, "new_metric": None},
                {"point_id": archived.id, "new_line": "归档改", "new_tags": None, "new_metric": None},
                {"point_id": "missing", "new_line": "x", "new_tags": None, "new_metric": None},
                {"point_id": ai_point.id, "new_line": "旧描述", "new_tags": None, "new_metric": None},
                "not-a-dict",
            ])

        monkeypatch.setattr(llm_gateway, "structured", fake_structured)
        result = asyncio.run(import_service.analyze_suggested_updates("u_svc", "简历原文"))

        assert captured["purpose"] == "resume_import_suggestions"
        assert captured["model"] is LLMResumeImportSuggestions
        assert captured["user_id"] == "u_svc"
        from app.modules.resume_selection.prompts import DATA_BEGIN, DATA_END
        user = captured["messages"][-1]["content"]
        block = json.loads(user.split(DATA_BEGIN, 1)[1].split(DATA_END, 1)[0].strip())
        assert set(block) == {"text", "existing_points"}
        assert len(block["existing_points"]) == 1
        sent = block["existing_points"][0]
        assert set(sent) == {"point_id", "line", "tags", "metric"}
        assert sent["point_id"] == ai_point.id
        assert len(result) == 1
        assert result[0].point_id == ai_point.id
        assert result[0].project_id == project.id
        assert result[0].project_name == "项目甲"
        assert result[0].old.line == "旧描述"
        assert result[0].new.line == "新描述"
        assert result[0].expected_version == ai_point.version

    def test_result_validated_against_latest_snapshot(self, monkeypatch):
        _, ai_point, _, _ = self._seed("u_latest")

        async def fake_structured(purpose, response_model, messages, **kwargs):
            data = Database.load_point_library("u_latest")
            data["points"][ai_point.id]["status"] = "locked"
            Database.save_point_library("u_latest", data)
            return LLMResumeImportSuggestions(suggested_updates=[
                {"point_id": ai_point.id, "new_line": "新描述", "new_tags": None, "new_metric": None},
            ])

        monkeypatch.setattr(llm_gateway, "structured", fake_structured)
        assert asyncio.run(import_service.analyze_suggested_updates("u_latest", "原文")) == []

    def test_version_change_uses_latest_snapshot_expected_version(self, monkeypatch):
        _, ai_point, _, _ = self._seed("u_latest_ver")

        async def fake_structured(purpose, response_model, messages, **kwargs):
            data = Database.load_point_library("u_latest_ver")
            point_data = data["points"][ai_point.id]
            for expr in point_data["expressions"]:
                if expr["is_default"]:
                    expr["line"] = "运行期间已改"
            point_data["line"] = "运行期间已改"
            point_data["version"] = ai_point.version + 1
            Database.save_point_library("u_latest_ver", data)
            return LLMResumeImportSuggestions(suggested_updates=[
                {"point_id": ai_point.id, "new_line": "新描述", "new_tags": None, "new_metric": None},
            ])

        monkeypatch.setattr(llm_gateway, "structured", fake_structured)
        result = asyncio.run(import_service.analyze_suggested_updates("u_latest_ver", "原文"))
        assert len(result) == 1
        assert result[0].old.line == "运行期间已改"
        assert result[0].new.line == "新描述"
        assert result[0].expected_version == ai_point.version + 1

    def test_ai_edited_by_human_point_is_suggestable(self, monkeypatch):
        """D2：首次确认更新后（source=ai_edited_by_human）第二次建议仍可达。"""
        svc = PointLibraryService()
        project = svc.create_project("u_aibh", ProjectCreate(name="项目乙", type="project"))
        pt = svc.create_point(
            "u_aibh",
            PointCreate(project_id=project.id, line="旧描述", tags=["Python"], metric="10%", actor="ai"),
        )
        data = Database.load_point_library("u_aibh")
        data["points"][pt.id]["source"] = "ai_edited_by_human"
        Database.save_point_library("u_aibh", data)

        captured = {}

        async def fake_structured(purpose, response_model, messages, **kwargs):
            captured["user_id"] = kwargs.get("user_id")
            return LLMResumeImportSuggestions(suggested_updates=[
                {"point_id": pt.id, "new_line": "新描述", "new_tags": None, "new_metric": None},
            ])

        monkeypatch.setattr(llm_gateway, "structured", fake_structured)
        result = asyncio.run(import_service.analyze_suggested_updates("u_aibh", "原文"))
        assert len(result) == 1
        assert result[0].point_id == pt.id
        assert result[0].old.line == "旧描述"

    def test_no_eligible_points_skips_llm(self, monkeypatch):
        svc = PointLibraryService()
        project = svc.create_project("u_none", ProjectCreate(name="项目甲", type="project"))
        svc.create_point("u_none", PointCreate(project_id=project.id, line="人工点", actor="human"))
        calls = []
        wallets_before = wallet_rows()
        transactions_before = credit_transaction_rows()
        usage_before = usage_rows()

        async def fake_structured(*args, **kwargs):
            calls.append(args)
            raise AssertionError("must not call LLM")

        monkeypatch.setattr(llm_gateway, "structured", fake_structured)
        assert asyncio.run(import_service.analyze_suggested_updates("u_none", "原文")) == []
        assert calls == []
        assert wallet_rows() == wallets_before
        assert credit_transaction_rows() == transactions_before
        assert usage_rows() == usage_before


# ------------------------------------------------------------ integration API


@pytest.fixture
def live():
    with TestClient(app, headers={"X-Admin-Token": ADMIN_TOKEN}) as client:
        username = f"user_{uuid.uuid4().hex[:10]}"
        resp = client.post(
            "/api/auth/register", json={"username": username, "password": PASSWORD},
        )
        assert resp.status_code == 201, resp.text
        user = resp.json()
        headers = {"Authorization": f"Bearer {user['token']}"}
        second_name = f"user_{uuid.uuid4().hex[:10]}"
        resp2 = client.post(
            "/api/auth/register", json={"username": second_name, "password": PASSWORD},
        )
        assert resp2.status_code == 201, resp2.text
        second = resp2.json()
        second_headers = {"Authorization": f"Bearer {second['token']}"}
        yield client, user["user_id"], headers, second["user_id"], second_headers


class TestSuggestionTaskRoutes:
    def _create_and_poll(self, client, uid, headers, task_id, timeout=3.0):
        deadline = time.time() + timeout
        statuses = []
        while time.time() < deadline:
            resp = client.get(
                f"/api/import/{uid}/suggestion-tasks/{task_id}", headers=headers,
            )
            assert resp.status_code == 200, resp.text
            body = resp.json()
            statuses.append(body["status"])
            if body["status"] in ("succeeded", "failed"):
                return body, statuses
            time.sleep(0.05)
        raise AssertionError("task did not finish")

    def test_create_poll_succeeded_compact_and_readonly(self, live, monkeypatch):
        client, uid, headers, _, _ = live
        _, point = _seed_ai_point(client, uid, headers)
        ensure_wallet(uid)
        digest_before = business_digest(exclude=(
            "llm_usage_events", "credit_wallets", "credit_transactions"
        ))

        async def fake_structured(purpose, response_model, messages, **kwargs):
            assert purpose == "resume_import_suggestions"
            await asyncio.sleep(0.15)
            return LLMResumeImportSuggestions(suggested_updates=[
                {"point_id": point["id"], "new_line": "旧描述优化", "new_tags": None, "new_metric": None},
            ])

        monkeypatch.setattr(llm_gateway, "structured", fake_structured)
        resp = client.post(
            f"/api/import/{uid}/suggestion-tasks", json={"text": "简历原文"}, headers=headers,
        )
        assert resp.status_code == 202, resp.text
        created = resp.json()
        assert set(created) == {"task_id", "status"}
        assert created["status"] == "pending"

        body, statuses = self._create_and_poll(client, uid, headers, created["task_id"])
        assert body["status"] == "succeeded"
        assert "running" in statuses or statuses[-1] == "succeeded"
        assert set(body) == {"task_id", "status", "suggested_updates"}
        assert body["suggested_updates"][0]["point_id"] == point["id"]
        assert body["suggested_updates"][0]["new"]["line"] == "旧描述优化"
        assert business_digest(exclude=(
            "llm_usage_events", "credit_wallets", "credit_transactions"
        )) == digest_before
        assert wallet_rows()[0]["balance"] == 100
        assert [
            row["action"] for row in credit_transaction_rows(uid)
        ] == ["signup"]

    def test_create_insufficient_credits_returns_402_without_task_or_llm(
        self, live, monkeypatch
    ):
        client, uid, headers, _, _ = live
        _seed_ai_point(client, uid, headers)
        ensure_wallet(uid, 0)
        records_before = dict(suggestion_task_manager._records)
        handles_before = dict(suggestion_task_manager._handles)
        usage_before = usage_rows()
        calls = []

        async def fake_structured(*args, **kwargs):
            calls.append((args, kwargs))
            raise AssertionError("must not call LLM")

        monkeypatch.setattr(llm_gateway, "structured", fake_structured)
        resp = client.post(
            f"/api/import/{uid}/suggestion-tasks",
            json={"text": "简历原文"},
            headers=headers,
        )
        assert resp.status_code == 402
        body = resp.json()
        assert body["code"] == "INSUFFICIENT_CREDITS"
        assert body["message"] == "积分不足，请联系管理员调整后再试"
        assert body["details"] == {"balance": 0, "required": 1}
        assert calls == []
        assert suggestion_task_manager._records == records_before
        assert suggestion_task_manager._handles == handles_before
        assert usage_rows() == usage_before
        assert credit_transaction_rows(uid) == []
        assert wallet_rows()[0]["balance"] == 0

    def test_task_fails_with_insufficient_credits_after_creation_balance_switch(
        self, live, monkeypatch
    ):
        client, uid, headers, _, _ = live
        _seed_ai_point(client, uid, headers)
        ensure_wallet(uid, 1)
        original = import_service.analyze_suggested_updates

        async def consume_then_analyze(user_id, text):
            credits.adjust_user_credits(user_id, -1, "test consume before LLM")
            return await original(user_id, text)

        monkeypatch.setattr(
            import_service, "analyze_suggested_updates", consume_then_analyze,
        )
        resp = client.post(
            f"/api/import/{uid}/suggestion-tasks",
            json={"text": "简历原文"},
            headers=headers,
        )
        assert resp.status_code == 202, resp.text
        body, _ = self._create_and_poll(
            client, uid, headers, resp.json()["task_id"],
        )
        assert body == {
            "task_id": resp.json()["task_id"],
            "status": "failed",
            "reason": "insufficient_credits",
        }
        assert wallet_rows()[0]["balance"] == 0
        transactions = credit_transaction_rows(uid)
        assert [row["action"] for row in transactions] == [
            "signup", "admin_adjust",
        ]
        assert usage_rows() == []

    def test_failure_reason_fixed_and_no_leak(self, live, monkeypatch, caplog):
        client, uid, headers, _, _ = live
        _seed_ai_point(client, uid, headers)
        secret = "sk-TASKSECRET999999"

        async def fake_structured(*args, **kwargs):
            raise GatewayError("timeout", f"upstream {secret} model-name resume-raw-text")

        monkeypatch.setattr(llm_gateway, "structured", fake_structured)
        resp = client.post(
            f"/api/import/{uid}/suggestion-tasks", json={"text": "简历原文"}, headers=headers,
        )
        assert resp.status_code == 202
        body, _ = self._create_and_poll(client, uid, headers, resp.json()["task_id"])
        assert body == {
            "task_id": resp.json()["task_id"],
            "status": "failed",
            "reason": "timeout",
        }
        serialized = json.dumps(body, ensure_ascii=False)
        assert secret not in serialized and "model-name" not in serialized
        assert "简历原文" not in serialized
        assert secret not in caplog.text
        assert "resume-raw-text" not in caplog.text

    def test_no_eligible_points_succeeds_empty_without_llm_or_usage(self, live, monkeypatch):
        client, uid, headers, _, _ = live
        calls = []
        usage_before = len(_usage_rows())

        async def fake_structured(*args, **kwargs):
            calls.append(args)
            raise AssertionError("must not call LLM")

        monkeypatch.setattr(llm_gateway, "structured", fake_structured)
        resp = client.post(
            f"/api/import/{uid}/suggestion-tasks", json={"text": "简历"}, headers=headers,
        )
        assert resp.status_code == 202
        body, _ = self._create_and_poll(client, uid, headers, resp.json()["task_id"])
        assert body["status"] == "succeeded"
        assert body["suggested_updates"] == []
        assert calls == []
        assert len(_usage_rows()) == usage_before

    @pytest.mark.parametrize("payload,expected_code", [
        ({"text": ""}, "INVALID_IMPORT_INPUT"),
        ({"text": "   \n\t "}, "INVALID_IMPORT_INPUT"),
        ({"text": "ok", "extra": 1}, "INVALID_IMPORT_INPUT"),
        ({"text": "a" * 30001}, "TEXT_TOO_LONG"),
    ])
    def test_post_validation_creates_no_task_and_no_llm(
        self, live, monkeypatch, payload, expected_code,
    ):
        client, uid, headers, _, _ = live
        calls = []

        async def fake_structured(*args, **kwargs):
            calls.append(args)

        monkeypatch.setattr(llm_gateway, "structured", fake_structured)
        before = dict(suggestion_task_manager._records)
        resp = client.post(
            f"/api/import/{uid}/suggestion-tasks", json=payload, headers=headers,
        )
        assert resp.status_code == 422
        assert resp.json()["code"] == expected_code
        assert calls == []
        assert suggestion_task_manager._records == before

    def test_auth_403_404_and_isolation(self, live, monkeypatch):
        client, uid, headers, other_uid, other_headers = live
        _seed_ai_point(client, uid, headers)

        async def fake_structured(*args, **kwargs):
            return LLMResumeImportSuggestions(suggested_updates=[])

        monkeypatch.setattr(llm_gateway, "structured", fake_structured)

        # 401 without a session bearer token (the client only sends the admin header).
        r = client.post(f"/api/import/{uid}/suggestion-tasks", json={"text": "x"})
        assert r.status_code == 401

        # 403 cross-user path
        r = client.post(
            f"/api/import/{uid}/suggestion-tasks",
            json={"text": "简历"}, headers=other_headers,
        )
        assert r.status_code == 403
        assert r.json()["code"] == "ACCESS_DENIED"

        # create task as user1
        r = client.post(
            f"/api/import/{uid}/suggestion-tasks",
            json={"text": "简历"}, headers=headers,
        )
        assert r.status_code == 202
        task_id = r.json()["task_id"]
        self._create_and_poll(client, uid, headers, task_id)

        # own path unknown id -> 404
        r = client.get(
            f"/api/import/{uid}/suggestion-tasks/does-not-exist", headers=headers,
        )
        assert r.status_code == 404
        assert r.json()["code"] == "SUGGESTION_TASK_NOT_FOUND"
        assert r.json()["message"] == "建议分析任务不存在或已过期"

        # other user on own path querying user1's task -> 404
        r = client.get(
            f"/api/import/{other_uid}/suggestion-tasks/{task_id}", headers=other_headers,
        )
        assert r.status_code == 404
        assert r.json()["code"] == "SUGGESTION_TASK_NOT_FOUND"

        # other_user path with other token and own task id -> 403
        r = client.get(
            f"/api/import/{uid}/suggestion-tasks/{task_id}", headers=other_headers,
        )
        assert r.status_code == 403

    def test_expired_terminal_task_returns_404(self, live, monkeypatch):
        client, uid, headers, _, _ = live
        _seed_ai_point(client, uid, headers)

        async def fake_structured(*args, **kwargs):
            return LLMResumeImportSuggestions(suggested_updates=[])

        monkeypatch.setattr(llm_gateway, "structured", fake_structured)
        r = client.post(
            f"/api/import/{uid}/suggestion-tasks",
            json={"text": "简历"}, headers=headers,
        )
        task_id = r.json()["task_id"]
        body, _ = self._create_and_poll(client, uid, headers, task_id)
        assert body["status"] == "succeeded"
        monkeypatch.setattr(suggestion_task_manager, "_ttl_seconds", 0)
        time.sleep(0.01)
        r = client.get(f"/api/import/{uid}/suggestion-tasks/{task_id}", headers=headers)
        assert r.status_code == 404

    def test_lifespan_shutdown_cancels_running_tasks(self, monkeypatch):
        import threading

        started = threading.Event()
        cancelled = threading.Event()

        async def runner(user_id, text):
            started.set()
            try:
                await asyncio.sleep(60)
            except asyncio.CancelledError:
                cancelled.set()
                raise

        monkeypatch.setattr(suggestion_task_manager, "_runner", runner)
        with TestClient(app, headers={"X-Admin-Token": ADMIN_TOKEN}) as client:
            username = f"user_{uuid.uuid4().hex[:10]}"
            resp = client.post(
                "/api/auth/register", json={"username": username, "password": PASSWORD},
            )
            assert resp.status_code == 201, resp.text
            user = resp.json()
            headers = {"Authorization": f"Bearer {user['token']}"}
            resp = client.post(
                f"/api/import/{user['user_id']}/suggestion-tasks",
                json={"text": "简历"},
                headers=headers,
            )
            assert resp.status_code == 202, resp.text
            task_id = resp.json()["task_id"]
            assert started.wait(timeout=2)
            running = suggestion_task_manager.get(user["user_id"], task_id)
            assert running is not None and running.status == "running"
        assert cancelled.is_set()
        assert suggestion_task_manager._records == {}
        assert suggestion_task_manager._handles == {}
        assert suggestion_task_manager.get(user["user_id"], task_id) is None

    def test_real_gateway_call_writes_one_suggestion_usage_row(self, live, monkeypatch):
        client, uid, headers, _, _ = live
        _, point = _seed_ai_point(client, uid, headers)
        ensure_wallet(uid)
        monkeypatch.setattr(settings, "FLUXCV_API_KEY", "test-key-abcdef123")
        monkeypatch.setattr(settings, "FLUXCV_BASE_URL", "https://api.openai.com/v1")
        monkeypatch.setattr(settings, "INSTRUCTOR_MODEL", "gpt-4o-mini")
        monkeypatch.setattr(settings, "DEFAULT_MODEL", "gpt-4o-mini")
        content = json.dumps({
            "suggested_updates": [
                {"point_id": point["id"], "new_line": "网关优化", "new_tags": None, "new_metric": None},
            ],
        })

        class _Completions:
            async def create(self, **kwargs):
                msg = types.SimpleNamespace(content=content)
                return types.SimpleNamespace(
                    choices=[types.SimpleNamespace(message=msg, finish_reason="stop")],
                    usage=None,
                )

        fake_client = types.SimpleNamespace(
            chat=types.SimpleNamespace(completions=_Completions()),
        )
        monkeypatch.setattr(llm_service, "get_async_openai_client", lambda: fake_client)
        before = len(_usage_rows())
        digest_before = business_digest(exclude=(
            "llm_usage_events", "credit_wallets", "credit_transactions"
        ))
        r = client.post(
            f"/api/import/{uid}/suggestion-tasks",
            json={"text": "简历原文"}, headers=headers,
        )
        assert r.status_code == 202
        body, _ = self._create_and_poll(client, uid, headers, r.json()["task_id"])
        assert body["status"] == "succeeded", body
        rows = _usage_rows()
        assert len(rows) == before + 1
        assert rows[-1]["purpose"] == "resume_import_suggestions"
        assert rows[-1]["outcome"] == "ok"
        assert business_digest(exclude=(
            "llm_usage_events", "credit_wallets", "credit_transactions"
        )) == digest_before
        charge = credit_transaction_rows(uid)[-1]
        cost = credits.calculate_cost(rows[-1]["total_tokens"])
        assert [row["action"] for row in credit_transaction_rows(uid)] == [
            "signup", "usage",
        ]
        assert charge["delta"] == -cost
        assert charge["balance_after"] == 100 - cost
        assert wallet_rows()[0]["balance"] == 100 - cost
        assert charge["purpose"] == "resume_import_suggestions"
        assert charge["model"] == "gpt-4o-mini"
        assert charge["total_tokens"] == rows[-1]["total_tokens"]
        assert charge["usage_event_id"] == rows[-1]["id"]
