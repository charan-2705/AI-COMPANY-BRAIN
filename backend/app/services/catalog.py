"""SQLite is authoritative. Publish immutable FAISS snapshots only after commit."""
import logging
import re
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from fastapi import HTTPException
from filelock import FileLock
from sqlalchemy import select

from app.core.database import SessionLocal
from app.document_loader import MAX_BYTES, extract_text, safe_name
from app.models.document import Document, FileCleanup
from app.services.embedding_service import create_embeddings
from app.services.vector_store import VectorStore
from app.text_splitter import split_documents

log = logging.getLogger(__name__)
ROOT = Path("uploads")
lock = FileLock(str(ROOT / ".catalog.lock"), timeout=60)


@dataclass(frozen=True)
class Snapshot:
    version: tuple
    store: VectorStore | None


_snapshot = None


def checked_path(name):
    if safe_name(name) != name:
        raise HTTPException(409, "Unsafe storage name")
    path = ROOT / name
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise HTTPException(409, "Unsafe storage entry")
    return path


def document_path(row):
    # Legacy records may contain Windows separators even on another OS.
    parts = row.filepath.replace("\\", "/").split("/")
    if len(parts) != 2 or parts[0] != ROOT.name:
        raise HTTPException(409, "Unsafe document location")
    key = parts[1]
    if key != row.filename and not re.fullmatch(r"[0-9a-f]{32}\.(txt|pdf|docx)", key):
        raise HTTPException(409, "Unexpected document location")
    if Path(key).suffix.lower() != Path(row.filename).suffix.lower():
        raise HTTPException(409, "Mismatched document type")
    return checked_path(key)


def rows(db):
    return db.scalars(select(Document).order_by(Document.id)).all()


def recover(db):
    tasks = db.scalars(select(FileCleanup)).all()
    if not tasks:
        return
    live = {row.filepath.replace("\\", "/").casefold() for row in rows(db)}
    for task in tasks:
        try:
            path = checked_path(task.filename)
            if path.as_posix().casefold() not in live:
                path.unlink(missing_ok=True)
            db.delete(task)
        except (OSError, HTTPException):
            log.warning("Document cleanup deferred. Check storage permissions.")
    db.commit()


@contextmanager
def catalog():
    try:
        ROOT.mkdir(exist_ok=True)
        if ROOT.resolve() != Path.cwd().resolve() / ROOT or (ROOT / ".catalog.lock").is_symlink():
            raise HTTPException(503, "Unsafe storage directory")
        with lock, SessionLocal() as db:
            recover(db)
            try:
                yield db
            except Exception:
                db.rollback()
                recover(db)
                raise
    except HTTPException:
        raise
    except Exception:
        log.error("Document operation failed. Check database, storage and embedding service.")
        raise HTTPException(503, "Document service unavailable") from None


def _signature(row):
    try:
        path = document_path(row)
        info = path.stat()
        return (info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
    except (FileNotFoundError, HTTPException):
        return None


def synchronize(db, *, required_id=None):
    """Recheck committed membership across workers, including during chat."""
    global _snapshot
    db.flush()
    records = rows(db)
    version = tuple((r.id, r.filepath, r.filename, _signature(r)) for r in records)
    if required_id is None and _snapshot is not None and version == _snapshot.version:
        db.commit()
        return _snapshot

    documents = []
    for row, entry in zip(records, version):
        try:
            if entry[-1] is None:
                raise HTTPException(409, "Missing or unsafe file")
            with document_path(row).open("rb") as stream:
                text = extract_text(row.filename, stream.read(MAX_BYTES + 1))
        except HTTPException:
            if row.id == required_id:
                raise
            # Preserve broken legacy records for review, but never retrieve them.
            row.status = "Unavailable"
            continue
        row.status = "Indexed"
        documents.append({"filename": row.filename, "text": text})

    chunks = split_documents(documents)
    store = None
    if chunks:
        store = VectorStore()
        store.build_index(create_embeddings(chunks), chunks)
    candidate = Snapshot(version, store)
    db.commit()
    _snapshot = candidate
    return candidate
