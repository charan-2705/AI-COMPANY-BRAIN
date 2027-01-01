"""Validation shared by incoming documents and index reconstruction."""
import re
import unicodedata
from io import BytesIO
from pathlib import Path, PureWindowsPath
from zipfile import ZipFile

from docx import Document
from fastapi import HTTPException
from pypdf import PdfReader

MAX_BYTES = 10 * 1024 * 1024
MAX_TEXT = 1_000_000
EXTENSIONS = {".txt", ".pdf", ".docx"}


def safe_name(name: str) -> str:
    name = unicodedata.normalize("NFKC", name or "")
    if (not name or len(name.encode()) > 180 or name != name.strip()
            or name.startswith(".") or ".." in name or name.endswith(".")
            or re.search(r'[<>:"/\\|?*]', name)
            or any(unicodedata.category(c).startswith("C") for c in name)
            or PureWindowsPath(name).is_reserved()):
        raise HTTPException(400, "Invalid document name")
    if Path(name).suffix.lower() not in EXTENSIONS:
        raise HTTPException(415, "Only PDF, DOCX and TXT files are supported")
    return name


def _pdf(data):
    if not data.startswith(b"%PDF-") or b"%%EOF" not in data[-1024:]:
        raise ValueError
    pdf = PdfReader(BytesIO(data), strict=True)
    if pdf.is_encrypted or len(pdf.pages) > 500:
        raise ValueError
    for page in pdf.pages:
        yield page.extract_text() or ""


def _docx(data):
    if not data.startswith(b"PK\x03\x04"):
        raise ValueError
    with ZipFile(BytesIO(data)) as archive:
        entries = archive.infolist()
        names = set(archive.namelist())
        if (len(entries) > 1500 or len(entries) != len(names)
                or not {"[Content_Types].xml", "word/document.xml"} <= names
                or sum(item.file_size for item in entries) > 40 * 1024 * 1024
                or any(n.lower().endswith("vbaproject.bin") for n in names)):
            raise ValueError
    for paragraph in Document(BytesIO(data)).paragraphs:
        yield paragraph.text


def extract_sections(name: str, data: bytes) -> list[dict]:
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "Document exceeds 10 MiB")
    extension = Path(name).suffix.lower()
    try:
        if extension == ".txt":
            text = data.decode("utf-8-sig")
            if (text.lstrip().startswith("%PDF-")
                    or any(not ch.isprintable() and not ch.isspace() for ch in text)):
                raise ValueError
            parts = [text]
        elif extension == ".pdf":
            parts = _pdf(data)
        elif extension == ".docx":
            parts = _docx(data)
        else:
            raise ValueError

        lines = []
        size = 0
        for part in parts:
            size += len(part) + 1
            if size > MAX_TEXT + 1:
                raise ValueError
            lines.append(part)
        text = "\n".join(lines).strip()
        if not text:
            raise ValueError
        if extension == ".pdf":
            return [{"filename": name, "page": number, "text": line.strip()}
                    for number, line in enumerate(lines, 1) if line.strip()]
        return [{"filename": name, "page": None, "text": text}]
    except Exception:
        raise HTTPException(422, "Invalid, unreadable or over-complex document") from None


def extract_text(name: str, data: bytes) -> str:
    return "\n".join(section["text"] for section in extract_sections(name, data))
