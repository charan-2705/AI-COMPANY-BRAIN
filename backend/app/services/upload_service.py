import os
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile
from sqlalchemy import func

from app.document_loader import MAX_BYTES, extract_text, safe_name
from app.models.document import Document, FileCleanup
from app.models.chat import Turn
from app.schemas.document import DocumentResponse
from app.services.catalog import catalog, checked_path, document_path, recover, rows, synchronize


def save_document(file: UploadFile):
    # Multipart parsers may silently strip a Windows directory prefix.
    if "\\" in file.headers.get("content-disposition", ""):
        raise HTTPException(400, "Invalid document name")
    name = safe_name(file.filename)
    data = file.file.read(MAX_BYTES + 1)
    extract_text(name, data)  # Reject malformed content before touching storage.

    with catalog() as db:
        if any(row.filename.casefold() == name.casefold() for row in rows(db)):
            raise HTTPException(409, "A document with that name already exists")

        key = uuid4().hex + Path(name).suffix.lower()
        path = checked_path(key)
        if path.exists():
            raise HTTPException(409, "Storage name conflict")

        # Until the document transaction commits, this file is disposable.
        task = FileCleanup(filename=key)
        db.add(task)
        db.commit()
        try:
            target = path.open("xb")
        except FileExistsError:
            db.delete(task)
            db.commit()
            raise HTTPException(409, "Storage name conflict") from None

        with target:
            target.write(data)
            target.flush()
            os.fsync(target.fileno())

        row = Document(filename=name, filepath=path.as_posix())
        db.add(row)
        db.delete(task)
        db.flush()
        synchronize(db, required_id=row.id)
        return DocumentResponse.model_validate(row)


def get_documents():
    with catalog() as db:
        synchronize(db)
        return [DocumentResponse.model_validate(row) for row in rows(db)]


def delete_document(document_id: int):
    with catalog() as db:
        row = db.get(Document, document_id)
        if row is None:
            raise HTTPException(404, "Document not found")
        path = document_path(row)
        # Delete membership and record cleanup atomically. No file is removed
        # until indexing and commit succeed. Shared legacy files remain live.
        db.merge(FileCleanup(filename=path.name))
        # Clear direct and inherited evidence in the same transaction as deletion.
        db.query(Turn).filter(
            func.json_type(Turn.dependencies, f'$."{row.id}"').isnot(None)
        ).update({Turn.answer: "Source no longer available.", Turn.citations: [],
                  Turn.dependencies: {}}, synchronize_session=False)
        db.delete(row)
        synchronize(db)
        recover(db)
        if db.get(FileCleanup, path.name):
            return {
                "message": "Document removed from search. File cleanup pending.",
                "cleanup_pending": True,
            }
        return {"message": "Document deleted successfully"}
