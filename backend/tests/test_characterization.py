"""
Characterization tests: they pin down what the backend does today (commit a89706b),
including behaviour that may be unintended. A failure here means behaviour changed;
decide whether the change was intended before updating the test.

Known defects are recorded in .viberigor/issues.md and are not asserted here.
"""

import json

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

def test_profile_roundtrip(auth_client, auth_user):
    uid = auth_user["user_id"]
    resp = auth_client.post(f"/api/profile/{uid}", json=PROFILE)
    assert resp.status_code == 200
    assert resp.json() == {"success": True, "user_id": uid}

    got = auth_client.get(f"/api/profile/{uid}").json()
    assert got["user_id"] == uid
    assert got["basic_info"]["name"] == "测试用户"
    assert got["skills"] == ["Python", "SQL"]
    assert got["education"][0]["school"] == "测试大学"


def test_profile_is_written_to_data_dir(auth_client, auth_user):
    from app.config import settings

    uid = auth_user["user_id"]
    auth_client.post(f"/api/profile/{uid}", json=PROFILE)
    stored = json.loads((settings.DATA_DIR / f"{uid}.json").read_text(encoding="utf-8"))
    assert stored["user_id"] == uid
    assert stored["user_profile"]["basic_info"]["name"] == "测试用户"


def test_unknown_profile_returns_empty_profile_not_404(auth_client, auth_user):
    uid = auth_user["user_id"]
    resp = auth_client.get(f"/api/profile/{uid}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["user_id"] == uid
    assert body["experiences"] == []
    assert body["basic_info"]["name"] == ""


# --- experience ---------------------------------------------------------

def test_experience_add_list_delete(auth_client, auth_user):
    uid = auth_user["user_id"]
    auth_client.post(f"/api/profile/{uid}", json=PROFILE)

    resp = auth_client.post(f"/api/experience/{uid}", json=EXPERIENCE)
    assert resp.status_code == 200
    exp_id = resp.json()["experience_id"]
    assert exp_id

    listed = auth_client.get(f"/api/experience/{uid}").json()
    assert [e["id"] for e in listed] == [exp_id]
    assert listed[0]["company"] == "某公司"

    profile = auth_client.get(f"/api/profile/{uid}").json()
    assert [e["id"] for e in profile["experiences"]] == [exp_id]

    assert auth_client.delete(f"/api/experience/{uid}/{exp_id}").json() == {"success": True}
    assert auth_client.get(f"/api/experience/{uid}").json() == []
    assert auth_client.delete(f"/api/experience/{uid}/{exp_id}").status_code == 404


# --- LLM-backed routes without an API key -------------------------------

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
