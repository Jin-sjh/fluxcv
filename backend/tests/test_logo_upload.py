"""
Logo 上传与公开读取（变更 resume-school-tags-company-logos）。

封面：需要管理令牌上传；按文件魔数校验 PNG/JPEG/WebP/GIF；拒绝 SVG 与文本；
公开读取只放行随机文件名的 Logo URL，不暴露其他文件。
"""

import re

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.modules.logo_upload import service

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 32
GIF = b"GIF89a" + b"\x00" * 32
WEBP = b"RIFF" + (20).to_bytes(4, "little") + b"WEBP" + b"\x00" * 16
SVG = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'

FILENAME_RE = re.compile(r"^[0-9a-f]{32}\.(png|jpg|webp|gif)$")


@pytest.fixture
def raw_client():
    return TestClient(app)


def _upload(auth_client, data, filename="logo.png", content_type="image/png"):
    return auth_client.post(
        "/api/uploads/logos",
        files={"file": (filename, data, content_type)},
    )


def test_upload_and_public_read(auth_client, raw_client):
    resp = _upload(auth_client, PNG)
    assert resp.status_code == 200
    url = resp.json()["url"]
    base = settings.BACKEND_URL.rstrip("/")
    assert url.startswith(f"{base}/uploads/logos/")
    filename = url.rsplit("/", 1)[-1]
    assert FILENAME_RE.fullmatch(filename)
    assert (settings.DATA_DIR / "uploads" / "logos" / filename).read_bytes() == PNG

    public = raw_client.get(f"/uploads/logos/{filename}")
    assert public.status_code == 200
    assert public.content == PNG
    assert public.headers["content-type"] == "image/png"
    assert "immutable" in public.headers["cache-control"]
    assert public.headers["x-content-type-options"] == "nosniff"


@pytest.mark.parametrize(
    "data,expected_ext,expected_type",
    [
        (JPEG, "jpg", "image/jpeg"),
        (GIF, "gif", "image/gif"),
        (WEBP, "webp", "image/webp"),
    ],
)
def test_supported_raster_types(auth_client, raw_client, data, expected_ext, expected_type):
    resp = _upload(auth_client, data, filename="any.bin", content_type="application/octet-stream")
    assert resp.status_code == 200
    url = resp.json()["url"]
    assert url.endswith(f".{expected_ext}")
    filename = url.rsplit("/", 1)[-1]
    public = raw_client.get(f"/uploads/logos/{filename}")
    assert public.status_code == 200
    assert public.content == data
    assert public.headers["content-type"] == expected_type


@pytest.mark.parametrize(
    "data,content_type",
    [
        (SVG, "image/svg+xml"),
        (b"not an image", "image/png"),
        (b"<html><script>alert(1)</script></html>", "text/html"),
    ],
)
def test_rejects_non_raster_content(auth_client, data, content_type):
    before = set(service.logo_dir().rglob("*")) if service.logo_dir().exists() else set()
    resp = _upload(auth_client, data, content_type=content_type)
    assert resp.status_code == 422
    assert resp.json()["code"] == "INVALID_IMAGE"
    after = set(service.logo_dir().rglob("*")) if service.logo_dir().exists() else set()
    assert after == before


def test_rejects_empty_file(auth_client):
    resp = _upload(auth_client, b"")
    assert resp.status_code == 422
    assert resp.json()["code"] == "INVALID_IMAGE"


def test_rejects_file_over_limit(auth_client):
    resp = _upload(auth_client, PNG + b"\x00" * service.MAX_LOGO_BYTES)
    assert resp.status_code == 413
    body = resp.json()
    assert body["code"] == "LOGO_TOO_LARGE"
    assert body["details"]["max_bytes"] == service.MAX_LOGO_BYTES


def test_upload_requires_admin_token(raw_client):
    resp = raw_client.post(
        "/api/uploads/logos",
        files={"file": ("logo.png", PNG, "image/png")},
    )
    assert resp.status_code == 401
    assert resp.json()["code"] == "UNAUTHORIZED"


def test_malformed_upload_without_token_is_401_not_422(raw_client):
    resp = raw_client.post(
        "/api/uploads/logos",
        content=b"--bad",
        headers={"Content-Type": "multipart/form-data; boundary=bad"},
    )
    assert resp.status_code == 401
    assert resp.json()["code"] == "UNAUTHORIZED"


def test_missing_file_field_with_token_is_422(auth_client):
    resp = auth_client.post("/api/uploads/logos", files={"other": ("x.png", PNG, "image/png")})
    assert resp.status_code == 422


def test_unknown_logo_path_is_404(auth_client, raw_client):
    missing = "/uploads/logos/" + "a" * 32 + ".png"
    assert raw_client.get(missing).status_code == 404
    assert auth_client.get(missing).status_code == 404


def test_invalid_logo_filename_is_not_public(auth_client, raw_client):
    # 非随机 Logo 文件名的路径不在公开白名单里，没有令牌时仍被网关拒绝。
    assert raw_client.get("/uploads/logos/abc.png").status_code == 401
    assert auth_client.get("/uploads/logos/abc.png").status_code == 404
    assert raw_client.get("/uploads/logos/../user_demo_001.json").status_code == 401


def test_url_uses_backend_url_setting(auth_client, monkeypatch):
    monkeypatch.setattr(settings, "BACKEND_URL", "http://api.example.com/")
    resp = _upload(auth_client, PNG)
    assert resp.status_code == 200
    assert resp.json()["url"].startswith("http://api.example.com/uploads/logos/")


def test_two_uploads_get_distinct_names(auth_client):
    first = _upload(auth_client, PNG).json()["url"]
    second = _upload(auth_client, PNG).json()["url"]
    assert first != second
