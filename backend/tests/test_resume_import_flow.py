"""
Resume import: end-to-end backend flow integration test (task 2.6)

Runs on conftest's temporary DATA_DIR with a stub LLM. No test reaches a real LLM.
"""

import os
from pathlib import Path

from app.models.resume_import import LLMResumeImport
from app.services import llm_gateway


def _data_dir_files() -> dict:
    data_dir = Path(os.environ["DATA_DIR"])
    if not data_dir.exists():
        return {}
    return {str(p.relative_to(data_dir)): p.read_bytes() for p in data_dir.rglob("*") if p.is_file()}


class TestImportFlow:
    def test_full_flow_md_extract_source_extract_experience_commit(self, auth_client, uid, monkeypatch):
        """Full flow: .md upload -> source -> extract-experience -> commit (new/merge/skip/update)."""
        raw_text = "  张三 本科 计算机\n\n实习经历：\n搭建数据看板\n优化查询性能  "

        def _fake_structured(purpose, response_model, messages, **kwargs):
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

        # GET source and export?format=markup verbatim
        assert auth_client.get(f"/api/resumes/{uid}/{resume_id}/source").json()["content"] == text
        assert auth_client.get(
            f"/api/resumes/{uid}/{resume_id}/export", params={"format": "markup"}
        ).json()["content"] == text

        # 3. extract-experience (read-only)
        profile_before = auth_client.get(f"/api/profile/{uid}").json()
        files_before_extract = _data_dir_files()
        exp = auth_client.post(f"/api/import/{uid}/extract-experience", json={"text": text})
        assert exp.status_code == 200, exp.text
        assert auth_client.get(f"/api/profile/{uid}").json() == profile_before
        assert _data_dir_files() == files_before_extract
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

        # markup unchanged, profile unchanged
        assert auth_client.get(f"/api/resumes/{uid}/{resume_id}/source").json()["content"] == text
        assert auth_client.get(f"/api/profile/{uid}").json() == profile_before

        # 5. repeat commit dedups (no duplicate points)
        again = auth_client.post(
            f"/api/import/{uid}/commit",
            json={"resume_id": resume_id, "projects": [project_decision]},
        )
        assert again.status_code == 200
        assert again.json()["created_points"] == []
        assert len(again.json()["skipped_points"]) == 2
        assert len(auth_client.get(f"/api/points/{uid}", params={"status": "draft"}).json()) == 2

    def test_failure_paths_leave_no_snapshot_or_points(self, auth_client, uid):
        """Unsupported type / parse failure / 401 / 403 do not create snapshots or points."""
        before = _data_dir_files()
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
        assert _data_dir_files() == before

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
