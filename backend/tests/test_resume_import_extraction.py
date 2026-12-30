"""
Resume import: text extraction endpoint tests (task 1.1)
"""

import io
import zipfile
import xml.etree.ElementTree as ET

import pytest
from fastapi.testclient import TestClient
from db_helpers import business_digest

# --- helpers ---------------------------------------------------------------


def _make_pdf_bytes() -> bytes:
    stream = b"BT /F1 12 Tf 72 720 Td (John Smith Senior CV Engineer) Tj ET"
    return (
        b"%PDF-1.4\n"
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n"
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n"
        b"4 0 obj << /Length " + str(len(stream)).encode() + b" >> stream\n"
        + stream + b"\nendstream endobj\n"
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n"
        b"xref\n0 6\n"
        b"0000000000 65535 f \n"
        b"trailer << /Size 6 /Root 1 0 R >>\n"
        b"startxref\n733\n%%EOF"
    )


def _make_encrypted_pdf_bytes(password: str = "secret") -> bytes:
    from pypdf import PdfWriter

    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    writer.encrypt(password)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _make_docx_bytes(paragraphs: list[str] = None) -> bytes:
    if paragraphs is None:
        paragraphs = ["Hello", "World"]
    W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    root = ET.Element(f"{{{W}}}document")
    body = ET.SubElement(root, f"{{{W}}}body")
    for p in paragraphs:
        para = ET.SubElement(body, f"{{{W}}}p")
        run = ET.SubElement(para, f"{{{W}}}r")
        t = ET.SubElement(run, f"{{{W}}}t")
        t.text = p
    xml_bytes = ET.tostring(root, xml_declaration=True, encoding="unicode").encode("utf-8")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
        zf.writestr("word/document.xml", xml_bytes)
    return buf.getvalue()


def _make_corrupt_pdf_bytes() -> bytes:
    return b"%PDF-1.4\ngarbage garbage not a real pdf"


def _make_docx_too_many_entries(count: int = 2001) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("[Content_Types].xml", "")
        for i in range(count):
            zf.writestr(f"entry_{i}.txt", "x")
    return buf.getvalue()


# --- tests: supported types -------------------------------------------------


class TestTextExtractionSupported:
    def test_md_file(self, auth_client, uid):
        resp = auth_client.post(
            f"/api/import/{uid}/extract",
            files={"file": ("resume.md", b"# Title\nSome text", "text/markdown")},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["text"] == "# Title\nSome text"
        assert data["filename"] == "resume.md"

    def test_txt_file(self, auth_client, uid):
        resp = auth_client.post(
            f"/api/import/{uid}/extract",
            files={"file": ("resume.txt", b"plain text content", "text/plain")},
        )
        assert resp.status_code == 200
        assert resp.json()["text"] == "plain text content"

    def test_txt_utf8_sig_bom(self, auth_client, uid):
        bom = b"\xef\xbb\xbf"
        resp = auth_client.post(
            f"/api/import/{uid}/extract",
            files={"file": ("bom.txt", bom + b"hello", "text/plain")},
        )
        assert resp.status_code == 200
        assert resp.json()["text"] == "hello"

    def test_txt_gb18030_fallback(self, auth_client, uid):
        content = "中文内容测试".encode("gb18030")
        resp = auth_client.post(
            f"/api/import/{uid}/extract",
            files={"file": ("cn.txt", content, "text/plain")},
        )
        assert resp.status_code == 200
        assert resp.json()["text"] == "中文内容测试"

    def test_pdf_file(self, auth_client, uid):
        pdf_bytes = _make_pdf_bytes()
        resp = auth_client.post(
            f"/api/import/{uid}/extract",
            files={"file": ("resume.pdf", pdf_bytes, "application/pdf")},
        )
        assert resp.status_code == 200
        assert resp.json()["filename"] == "resume.pdf"

    def test_docx_file(self, auth_client, uid):
        docx_bytes = _make_docx_bytes(["Para1", "Para2"])
        resp = auth_client.post(
            f"/api/import/{uid}/extract",
            files={"file": ("resume.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert resp.status_code == 200
        text = resp.json()["text"]
        assert "Para1" in text
        assert "Para2" in text

    def test_extracted_text_strips_postgres_illegal_codepoints(self, auth_client, uid):
        """Extracted .txt/.pdf text must not carry NUL into the editor / JSONB save."""
        resp = auth_client.post(
            f"/api/import/{uid}/extract",
            files={"file": ("resume.txt", "选 Eos Editors\u0000 其他内容".encode("utf-8"), "text/plain")},
        )
        assert resp.status_code == 200
        assert resp.json()["text"] == "选 Eos Editors 其他内容"

        pdf_bytes = _make_pdf_bytes().replace(b"John Smith", b"John\x00Smith")
        resp2 = auth_client.post(
            f"/api/import/{uid}/extract",
            files={"file": ("resume.pdf", pdf_bytes, "application/pdf")},
        )
        assert resp2.status_code == 200
        assert "\u0000" not in resp2.json()["text"]
        assert "John" in resp2.json()["text"]


# --- tests: validation failures --------------------------------------------


class TestTextExtractionValidation:
    def test_unsupported_file_type(self, auth_client, uid):
        resp = auth_client.post(
            f"/api/import/{uid}/extract",
            files={"file": ("resume.doc", b"fake", "application/msword")},
        )
        assert resp.status_code == 422
        data = resp.json()
        assert data["code"] == "UNSUPPORTED_FILE_TYPE"
        assert "支持" in data["message"]

    def test_unsupported_extension(self, auth_client, uid):
        resp = auth_client.post(
            f"/api/import/{uid}/extract",
            files={"file": ("resume.exe", b"fake", "application/octet-stream")},
        )
        assert resp.status_code == 422
        assert resp.json()["code"] == "UNSUPPORTED_FILE_TYPE"

    def test_file_too_large(self, auth_client, uid):
        big = b"A" * (5 * 1024 * 1024 + 1)
        resp = auth_client.post(
            f"/api/import/{uid}/extract",
            files={"file": ("big.md", big, "text/markdown")},
        )
        assert resp.status_code == 413
        assert resp.json()["code"] == "IMPORT_FILE_TOO_LARGE"

    def test_empty_file(self, auth_client, uid):
        resp = auth_client.post(
            f"/api/import/{uid}/extract",
            files={"file": ("empty.md", b"", "text/markdown")},
        )
        assert resp.status_code == 422
        assert resp.json()["code"] == "EMPTY_FILE"

    def test_corrupt_pdf(self, auth_client, uid):
        resp = auth_client.post(
            f"/api/import/{uid}/extract",
            files={"file": ("corrupt.pdf", _make_corrupt_pdf_bytes(), "application/pdf")},
        )
        assert resp.status_code == 422
        assert resp.json()["code"] in ("PARSE_FAILED", "NO_TEXT_EXTRACTED")

    def test_encrypted_pdf(self, auth_client, uid):
        resp = auth_client.post(
            f"/api/import/{uid}/extract",
            files={"file": ("enc.pdf", _make_encrypted_pdf_bytes(), "application/pdf")},
        )
        assert resp.status_code == 422
        assert resp.json()["code"] in ("PARSE_FAILED", "NO_TEXT_EXTRACTED")

    def test_docx_too_many_entries(self, auth_client, uid):
        resp = auth_client.post(
            f"/api/import/{uid}/extract",
            files={"file": ("big.docx", _make_docx_too_many_entries(), "application/octet-stream")},
        )
        assert resp.status_code == 422
        assert resp.json()["code"] == "PARSE_FAILED"

    def test_filename_path_traversal_stripped(self, auth_client, uid):
        resp = auth_client.post(
            f"/api/import/{uid}/extract",
            files={"file": ("../../etc/passwd.md", b"hello", "text/markdown")},
        )
        assert resp.status_code == 200
        assert resp.json()["filename"] == "passwd.md"

    def test_no_text_extracted_from_blank_pdf(self, auth_client, uid):
        pdf_bytes = _make_pdf_bytes()
        resp = auth_client.post(
            f"/api/import/{uid}/extract",
            files={"file": ("blank.pdf", pdf_bytes, "application/pdf")},
        )
        assert resp.status_code in (200, 422)
        if resp.status_code == 422:
            assert resp.json()["code"] == "NO_TEXT_EXTRACTED"


# --- tests: no side effects -------------------------------------------------


class TestNoSideEffects:
    def test_extract_does_not_write_business_tables(self, auth_client, uid):
        before = business_digest()

        resp = auth_client.post(
            f"/api/import/{uid}/extract",
            files={"file": ("test.md", b"hello world", "text/markdown")},
        )
        assert resp.status_code == 200
        assert business_digest() == before


# --- tests: auth ------------------------------------------------------------


class TestAuth:
    def test_unauthenticated(self, client):
        resp = client.post(
            "/api/import/user123/extract",
            files={"file": ("a.md", b"hi", "text/markdown")},
        )
        assert resp.status_code in (401, 403)

    def test_cross_user(self, client, make_user):
        user_a, _ = make_user()
        user_b, _ = make_user()
        resp = client.post(
            f"/api/import/{user_b['user_id']}/extract",
            headers={"Authorization": f"Bearer {user_a['token']}"},
            files={"file": ("a.md", b"hi", "text/markdown")},
        )
        assert resp.status_code == 403
        assert resp.json()["code"] == "ACCESS_DENIED"
