"""
Characterization tests: they pin down what the backend does today (commit a89706b),
including behaviour that may be unintended. A failure here means behaviour changed;
decide whether the change was intended before updating the test.

Known defects are recorded in .viberigor/issues.md and are not asserted here.
"""

import json
from types import SimpleNamespace

from app.models import JDAnalysisResult

PROFILE = {
    "user_id": "ignored-by-route",
    "basic_info": {"name": "测试用户", "phone": "13800000000", "email": "t@example.com"},
    "education": [{"school": "测试大学", "major": "计算机", "degree": "本科", "time": "2020-2024"}],
    "experiences": [],
    "honors": ["奖学金"],
    "skills": ["Python", "SQL"],
}

EXPERIENCE = {
    "type": "internship",
    "company": "某公司",
    "role": "数据分析实习生",
    "time": "2023.06-2023.09",
    "raw_input": "做了用户留存分析",
    "tags": ["SQL", "数据分析"],
}

JD_ANALYSIS = JDAnalysisResult(
    keywords=["数据分析"],
    hard_skills=["SQL", "Python"],
    soft_skills=["沟通"],
    core_responsibilities=["分析用户数据"],
)


# --- health -------------------------------------------------------------

def test_root_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "healthy"


def test_api_health(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "healthy"


# --- profile ------------------------------------------------------------

def test_profile_roundtrip(client):
    resp = client.post("/api/profile/u_profile", json=PROFILE)
    assert resp.status_code == 200
    assert resp.json() == {"success": True, "user_id": "u_profile"}

    got = client.get("/api/profile/u_profile").json()
    assert got["user_id"] == "u_profile"
    assert got["basic_info"]["name"] == "测试用户"
    assert got["skills"] == ["Python", "SQL"]
    assert got["education"][0]["school"] == "测试大学"


def test_profile_is_written_to_data_dir(client):
    from app.config import settings

    client.post("/api/profile/u_file", json=PROFILE)
    stored = json.loads((settings.DATA_DIR / "user_u_file.json").read_text(encoding="utf-8"))
    assert stored["user_id"] == "u_file"
    assert stored["user_profile"]["basic_info"]["name"] == "测试用户"


def test_unknown_profile_returns_empty_profile_not_404(client):
    resp = client.get("/api/profile/u_does_not_exist")
    assert resp.status_code == 200
    body = resp.json()
    assert body["user_id"] == "u_does_not_exist"
    assert body["experiences"] == []
    assert body["basic_info"]["name"] == ""


# --- experience ---------------------------------------------------------

def test_experience_add_list_delete(client):
    client.post("/api/profile/u_exp", json=PROFILE)

    resp = client.post("/api/experience/u_exp", json=EXPERIENCE)
    assert resp.status_code == 200
    exp_id = resp.json()["experience_id"]
    assert exp_id

    listed = client.get("/api/experience/u_exp").json()
    assert [e["id"] for e in listed] == [exp_id]
    assert listed[0]["company"] == "某公司"

    profile = client.get("/api/profile/u_exp").json()
    assert [e["id"] for e in profile["experiences"]] == [exp_id]

    assert client.delete(f"/api/experience/u_exp/{exp_id}").json() == {"success": True}
    assert client.get("/api/experience/u_exp").json() == []
    assert client.delete(f"/api/experience/u_exp/{exp_id}").status_code == 404


# --- LLM-backed routes without an API key -------------------------------

def test_jd_analyze_without_llm_key_returns_empty_analysis(client):
    # Any failure is swallowed and an empty analysis with score 0 is returned (routes/resume_gen/jd.py).
    resp = client.post("/api/jd/analyze", json={"jd_text": "招聘数据分析师", "user_id": "u_x"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["score"] == 0
    assert body["analysis"]["hard_skills"] == []
    assert body["gaps"] == []


def test_test_connection_without_key_reports_error(client):
    resp = client.post("/api/test-connection", json={"model": "gpt-4o-mini"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is False
    assert body["error"] == "未提供 API 密钥"


def test_get_config_does_not_expose_key(client):
    body = client.get("/api/config").json()
    assert body["success"] is True
    assert body["config"]["has_api_key"] is False
    assert "api_key" not in body["config"]


# --- resume generation (LLM stubbed) ------------------------------------

def _stub_jd_parser(monkeypatch):
    from app.modules.resume_gen import JDParser

    async def fake_parse_async(jd_text):
        return JD_ANALYSIS

    monkeypatch.setattr(JDParser, "parse_async", staticmethod(fake_parse_async))


def _profile_with_experience():
    profile = dict(PROFILE)
    profile["experiences"] = [dict(EXPERIENCE, id="e1")]
    return profile


def test_resume_generate_falls_back_when_llm_unavailable(client, monkeypatch):
    _stub_jd_parser(monkeypatch)

    resp = client.post(
        "/api/resume/generate",
        json={"user_id": "u_gen", "jd_text": "招聘数据分析师", "profile": _profile_with_experience()},
    )
    assert resp.status_code == 200
    resume = resp.json()["resume"]
    assert resume["basic_info"]["name"] == "测试用户"
    assert resume["education"][0]["school"] == "测试大学"
    assert 0 <= resume["match_score"] <= 100


def test_resume_generate_maps_llm_json(client, monkeypatch):
    _stub_jd_parser(monkeypatch)

    llm_json = {
        "experiences": [
            {"company": "某公司", "role": "数据分析实习生", "time": "2023", "bullets": ["搭建留存看板"], "tags": ["SQL"]}
        ],
        "skills": ["SQL"],
        "match_score": 88,
        "highlights": ["数据分析经验"],
    }

    class FakeCompletions:
        async def create(self, **kwargs):
            message = SimpleNamespace(content=json.dumps(llm_json, ensure_ascii=False))
            return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    fake_client = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))
    import app.services.llm_service as llm_service

    monkeypatch.setattr(llm_service, "get_async_openai_client", lambda: fake_client)

    resp = client.post(
        "/api/resume/generate",
        json={"user_id": "u_gen2", "jd_text": "招聘数据分析师", "profile": _profile_with_experience()},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["suggestions"] == ["简历生成成功"]
    resume = body["resume"]
    assert resume["match_score"] == 88
    assert resume["skills"] == ["SQL"]
    assert resume["highlights"] == ["数据分析经验"]
    assert resume["experiences"][0]["bullets"] == ["搭建留存看板"]
