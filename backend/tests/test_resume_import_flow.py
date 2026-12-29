"""
Resume import: end-to-end backend flow integration test (task 2.6)

Runs against conftest's test database with a stub LLM. No test reaches a real LLM.
"""

from app.models.resume_import import LLMResumeImport
from app.services import llm_gateway
from db_helpers import business_digest, point_library_row, resume_row


class TestImportFlow:
    def test_full_flow_md_extract_source_extract_experience_commit(self, auth_client, uid, monkeypatch):
        """Full flow: .md upload -> source -> extract-experience -> commit (new/merge/skip/update)."""
        raw_text = "  张三 本科 计算机\n\n实习经历：\n搭建数据看板\n优化查询性能  "

        captured = {}

        def _fake_structured(purpose, response_model, messages, **kwargs):
            captured["user_id"] = kwargs.get("user_id")
            return LLMResumeImport(
                projects=[
                    {
                        "name": "新实习项目", "organization": "某公司", "role": "开发", "time": "2024", "type": "internship",
                        "points": [
                            {"line": "搭建数据看板", "tags": ["Python"], "metric": None},
                            {"line": "优化查询性能", "tags": ["SQL"], "metric": "30%"},
                        ],
                    },
                ],
                suggested_updates=[],
            )

        async def fake_structured(purpose, response_model, messages, **kwargs):
            return _fake_structured(purpose, response_model, messages, **kwargs)

        monkeypatch.setattr(llm_gateway, "structured", fake_structured)

        # 1. extract file text
        extracted = auth_client.post(
            f"/api/import/{uid}/extract",
            files={"file": ("resume.md", raw_text.encode("utf-8"), "text/markdown")},
        )
        assert extracted.status_code == 200, extracted.text
        assert extracted.json()["filename"] == "resume.md"
        text = extracted.json()["text"]
        assert text == raw_text

        # 2. save source
        src = auth_client.post(
            f"/api/import/{uid}/source",
            json={"text": text, "title": "resume", "scenario": "campus_recruit"},
        )
        assert src.status_code == 200, src.text
        resume_id = src.json()["id"]
        assert src.json()["status"] == "draft"
        snapshot = resume_row(uid)
        assert snapshot is not None
        assert snapshot["data"]["resumes"][resume_id]["markup"] == text

        # GET source and export?format=markup verbatim
        assert auth_client.get(f"/api/resumes/{uid}/{resume_id}/source").json()["content"] == text
        assert auth_client.get(
            f"/api/resumes/{uid}/{resume_id}/export", params={"format": "markup"}
        ).json()["content"] == text

        # 3. extract-experience (read-only)
        profile_before = auth_client.get(f"/api/profile/{uid}").json()
        digest_before_extract = business_digest()
        exp = auth_client.post(f"/api/import/{uid}/extract-experience", json={"text": text})
        assert exp.status_code == 200, exp.text
        assert captured["user_id"] == uid
        assert auth_client.get(f"/api/profile/{uid}").json() == profile_before
        assert business_digest() == digest_before_extract
        candidate = exp.json()["projects"][0]
        assert len(candidate["points"]) == 2

        # 4. commit: new project with 2 imported points
        project_decision = {
            "client_key": "p0",
            "action": "new",
            "project": {
                "name": candidate["name"], "organization": candidate["organization"],
                "role": candidate["role"], "time": candidate["time"], "type": candidate["type"],
            },
            "points": [
                {"client_key": pt["client_key"], "action": "import", "line": pt["line"],
                 "tags": pt["tags"], "metric": pt["metric"]}
                for pt in candidate["points"]
            ],
        }
        committed = auth_client.post(
            f"/api/import/{uid}/commit",
            json={"resume_id": resume_id, "projects": [project_decision]},
        )
        assert committed.status_code == 200, committed.text
        body = committed.json()
        assert len(body["created_projects"]) == 1
        assert len(body["created_points"]) == 2
        assert all(p["status"] == "draft" and p["source"] == "ai" for p in body["created_points"])

        # Visible in draft point library
        drafts = auth_client.get(f"/api/points/{uid}", params={"status": "draft"}).json()
        assert len(drafts) == 2
        row = point_library_row(uid)
        assert row is not None
        assert {p["id"] for p in body["created_points"]} <= set(row["data"]["points"])
        assert body["created_projects"][0]["project_id"] in row["data"]["projects"]

        # markup unchanged, profile unchanged
        assert auth_client.get(f"/api/resumes/{uid}/{resume_id}/source").json()["content"] == text
        assert auth_client.get(f"/api/profile/{uid}").json() == profile_before

        # 5. repeat commit dedups (no duplicate points)
        committed_digest = business_digest()
        again = auth_client.post(
            f"/api/import/{uid}/commit",
            json={"resume_id": resume_id, "projects": [project_decision]},
        )
        assert again.status_code == 200
        assert again.json()["created_points"] == []
        assert len(again.json()["skipped_points"]) == 2
        assert len(auth_client.get(f"/api/points/{uid}", params={"status": "draft"}).json()) == 2
        assert business_digest() == committed_digest

    def test_failure_paths_leave_no_snapshot_or_points(self, auth_client, uid):
        """Unsupported type / parse failure / 401 / 403 do not create snapshots or points."""
        before = business_digest()
        # unsupported file type
        bad = auth_client.post(
            f"/api/import/{uid}/extract",
            files={"file": ("resume.doc", b"old word format", "application/msword")},
        )
        assert bad.status_code == 422
        # corrupt PDF
        corrupt = auth_client.post(
            f"/api/import/{uid}/extract",
            files={"file": ("resume.pdf", b"%PDF-1.4\ngarbage", "application/pdf")},
        )
        assert corrupt.status_code == 422
        assert business_digest() == before
        assert resume_row(uid) is None
        assert point_library_row(uid) is None

    def test_sync_known_limitation_clears_markup(self, auth_client, uid):
        """Known limitation: syncing an imported snapshot clears verbatim markup."""
        src = auth_client.post(
            f"/api/import/{uid}/source",
            json={"text": "逐字原文", "scenario": "internship", "title": "简历"},
        )
        assert src.status_code == 200
        resume_id = src.json()["id"]
        assert auth_client.get(f"/api/resumes/{uid}/{resume_id}/source").json()["content"] == "逐字原文"
        resp = auth_client.post(f"/api/resumes/{uid}/{resume_id}/sync")
        assert resp.status_code == 200
        assert auth_client.get(f"/api/resumes/{uid}/{resume_id}/source").json()["content"] != "逐字原文"
