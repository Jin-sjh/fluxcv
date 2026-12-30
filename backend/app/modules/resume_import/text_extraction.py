"""
Text extraction from uploaded resume files.

Supported: .md, .txt (utf-8-sig then gb18030), .pdf (pypdf), .docx (zipfile + ET).
Validation order (design D1): extension -> size -> empty -> magic -> extract -> no text.
"""

import os
import zipfile
import xml.etree.ElementTree as ET
from io import BytesIO
from pathlib import Path
from app.db.connection import sanitize_for_jsonb
from app.exceptions import ResumeImportException
from app.models.resume_import import (
    DOCX_MAX_ENTRIES,
    DOCX_MAX_UNCOMPRESSED_BYTES,
    IMPORT_FILE_MAX_BYTES,
    SUPPORTED_EXTENSIONS,
)


def _basename(filename: str) -> str:
    return Path(filename).name


def _check_extension(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise ResumeImportException(
            message=f"不支持的文件类型，当前支持：{supported}",
            code="UNSUPPORTED_FILE_TYPE",
            status_code=422,
        )
    return ext


def _check_size(data: bytes) -> None:
    if len(data) > IMPORT_FILE_MAX_BYTES:
        raise ResumeImportException(
            message="文件超过 5 MB 限制",
            code="IMPORT_FILE_TOO_LARGE",
            status_code=413,
        )


def _check_empty(data: bytes) -> None:
    if len(data) == 0:
        raise ResumeImportException(
            message="文件为空",
            code="EMPTY_FILE",
            status_code=422,
        )


def _check_magic(ext: str, data: bytes) -> None:
    if ext == ".pdf":
        if not data.startswith(b"%PDF-"):
            raise ResumeImportException(
                message="文件内容与 PDF 格式不符或已损坏",
                code="PARSE_FAILED",
                status_code=422,
            )
    elif ext == ".docx":
        try:
            zf = zipfile.ZipFile(BytesIO(data))
        except zipfile.BadZipFile:
            raise ResumeImportException(
                message="文件内容与 DOCX 格式不符或已损坏",
                code="PARSE_FAILED",
                status_code=422,
            )
        names = zf.namelist()
        if "word/document.xml" not in names:
            raise ResumeImportException(
                message="文件内容与 DOCX 格式不符或已损坏",
                code="PARSE_FAILED",
                status_code=422,
            )
        zf.close()


def _extract_text_md_txt(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig")
    except (UnicodeDecodeError, ValueError):
        pass
    try:
        return data.decode("gb18030")
    except (UnicodeDecodeError, ValueError):
        raise ResumeImportException(
            message="文本编码无法识别，请确认文件为有效文本",
            code="PARSE_FAILED",
            status_code=422,
        )


def _extract_text_pdf(data: bytes) -> str:
    from pypdf import PdfReader
    from pypdf.errors import FileNotDecryptedError, PdfReadError

    try:
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception:
                raise ResumeImportException(
                    message="PDF 文件已加密，无法提取文本",
                    code="PARSE_FAILED",
                    status_code=422,
                )
        pages_text = []
        for page in reader.pages:
            try:
                t = page.extract_text()
            except Exception:
                t = None
            if t:
                pages_text.append(t)
        text = "\n".join(pages_text)
        if not text.strip():
            raise ResumeImportException(
                message="无法从 PDF 中提取文本，可能是扫描件或无文本层的 PDF",
                code="NO_TEXT_EXTRACTED",
                status_code=422,
            )
        return text
    except ResumeImportException:
        raise
    except (FileNotDecryptedError, PdfReadError, Exception):
        raise ResumeImportException(
            message="PDF 文件已损坏或无法解析",
            code="PARSE_FAILED",
            status_code=422,
        )


def _extract_text_docx(data: bytes) -> str:
    W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

    try:
        zf = zipfile.ZipFile(BytesIO(data))
    except zipfile.BadZipFile:
        raise ResumeImportException(
            message="DOCX 文件已损坏或无法解析",
            code="PARSE_FAILED",
            status_code=422,
        )

    try:
        names = zf.namelist()
        if len(names) > DOCX_MAX_ENTRIES:
            raise ResumeImportException(
                message="DOCX 文件条目过多",
                code="PARSE_FAILED",
                status_code=422,
            )
        total_size = sum(info.file_size for info in zf.infolist())
        if total_size > DOCX_MAX_UNCOMPRESSED_BYTES:
            raise ResumeImportException(
                message="DOCX 文件解压后过大",
                code="PARSE_FAILED",
                status_code=422,
            )

        if "word/document.xml" not in names:
            raise ResumeImportException(
                message="DOCX 文件缺少正文内容",
                code="PARSE_FAILED",
                status_code=422,
            )

        xml_bytes = zf.read("word/document.xml")
        tree = ET.fromstring(xml_bytes)

        parts: list[str] = []

        def _walk(element):
            tag = element.tag
            if tag == f"{{{W}}}tab":
                parts.append("\t")
                return
            if tag in (f"{{{W}}}br", f"{{{W}}}cr"):
                parts.append("\n")
                return
            if tag == f"{{{W}}}t":
                if element.text:
                    parts.append(element.text)
                return
            if tag == f"{{{W}}}p":
                _flush_parts(parts)
                for child in element:
                    _walk(child)
                parts.append("\n")
                return
            for child in element:
                _walk(child)

        def _flush_parts(parts_list):
            pass

        _walk(tree)
        text = "".join(parts)
        if not text.strip():
            raise ResumeImportException(
                message="无法从 DOCX 中提取文本",
                code="NO_TEXT_EXTRACTED",
                status_code=422,
            )
        return text
    except ResumeImportException:
        raise
    except Exception:
        raise ResumeImportException(
            message="DOCX 文件解析失败",
            code="PARSE_FAILED",
            status_code=422,
        )
    finally:
        zf.close()


def extract_text(filename: str, data: bytes) -> tuple[str, str]:
    """Validate and extract text from file bytes. Returns (text, basename)."""
    name = _basename(filename)
    ext = _check_extension(name)
    _check_size(data)
    _check_empty(data)
    _check_magic(ext, data)

    if ext in (".md", ".txt"):
        text = _extract_text_md_txt(data)
    elif ext == ".pdf":
        text = _extract_text_pdf(data)
    elif ext == ".docx":
        text = _extract_text_docx(data)
    else:
        raise ResumeImportException(
            message="不支持的文件类型",
            code="UNSUPPORTED_FILE_TYPE",
            status_code=422,
        )

    return sanitize_for_jsonb(text), name
