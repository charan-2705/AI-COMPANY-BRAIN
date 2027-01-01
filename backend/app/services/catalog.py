"""SQLite is authoritative. Publish immutable FAISS snapshots only after commit."""
import hashlib
import json
import logging
import re
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from fastapi import HTTPException
from filelock import FileLock
from sqlalchemy import select
from sqlalchemy.orm import load_only

from app.core.database import SessionLocal
from app.document_loader import MAX_BYTES, extract_text, safe_name
from app.models.document import Document, FileCleanup, SearchCache
from app.services.embedding_service import MODEL_ID, create_embeddings
from app.services.vector_store import VectorStore
from app.text_splitter import split_documents

log = logging.getLogger(__name__)
ROOT = Path("uploads")
lock = FileLock(str(ROOT / ".catalog.lock"), timeout=60)


@dataclass(frozen=True)
class Snapshot:
    version: tuple
    store: VectorStore | None
    checksum: str | None


_snapshot = None
# Bump when the splitter, encoding configuration or stored format changes.
CACHE_FORMAT = f"{MODEL_ID}:flat-l2:500-100:v1"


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


def _checksum(manifest, vectors):
    digest = hashlib.sha256(manifest.encode())
    digest.update(vectors)
    return digest.hexdigest()


def _restore(cache):
    if cache is None:
        return None
    try:
        if cache.checksum != _checksum(cache.manifest, cache.vectors):
            raise ValueError("Checksum mismatch")
        data = json.loads(cache.manifest)
        if data["format"] != CACHE_FORMAT:
            return None
        version = tuple((i, path, name, tuple(sig) if sig else None)
                        for i, path, name, sig in data["version"])
        return Snapshot(version, VectorStore.restore(cache.vectors, data["chunks"]), cache.checksum)
    except (ValueError, TypeError, KeyError, RuntimeError):
        log.warning("Ignoring invalid FAISS cache")
        return None


def _persist(db, cache, version, store):
    if not store.chunks:
        if cache is not None:
            db.delete(cache)
        return Snapshot(version, None, None)
    if cache is None:
        cache = SearchCache(id=1)
        db.add(cache)
    cache.manifest = json.dumps({
        "format": CACHE_FORMAT, "version": version, "chunks": store.chunks,
    }, separators=(",", ":"))
    cache.vectors = store.serialize()
    cache.checksum = _checksum(cache.manifest, cache.vectors)
    return Snapshot(version, store, cache.checksum)


def synchronize(db, *, required_id=None):
    """Recheck committed membership across workers, including during chat."""
    global _snapshot
    db.flush()
    records = rows(db)
    version = tuple((r.id, r.filepath, r.filename, _signature(r)) for r in records)
    if required_id is None and _snapshot is not None and version == _snapshot.version:
        db.commit()
        return _snapshot

    # Another worker may already have encoded the change. Only fetch the large
    # columns if the committed snapshot differs from our in-memory copy.
    cache = db.get(SearchCache, 1, options=[load_only(SearchCache.checksum)])
    previous = _snapshot
    if cache and (previous is None or previous.checksum != cache.checksum):
        previous = _restore(cache)
    if required_id is None and previous is not None and previous.version == version:
        db.commit()
        _snapshot = previous
        return previous

    unchanged = set(previous.version).intersection(version) if previous else set()
    keep = {entry[0] for entry in unchanged if entry[0] != required_id}
    store = previous.store.retain(keep) if previous and previous.store else VectorStore()
    chunks = []
    for row, entry in zip(records, version):
        if row.id in keep:
            continue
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
        parts = split_documents([{"filename": row.filename, "text": text}])
        chunks.extend(dict(part, document_id=row.id) for part in parts)

    if chunks:
        store.add(create_embeddings(chunks), chunks)
    candidate = _persist(db, cache, version, store)
    db.commit()
    _snapshot = candidate
    return candidate
