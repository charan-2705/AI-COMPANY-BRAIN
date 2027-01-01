from io import BytesIO
from pathlib import Path
from uuid import uuid4

import pytest
from docx import Document as WordDocument
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject


@pytest.fixture(scope="module")
def admin(client):
    from app.core.database import SessionLocal
    from app.core.security import create_access_token
    from app.models.user import User

    with SessionLocal() as db:
        user = User(email="docs@example.com", name="Operator", role="admin", password="disabled")
        db.add(user)
        db.commit()
        return {"Authorization": "Bearer " + create_access_token(user)}


@pytest.fixture
def api(client, admin):
    class Documents:
        def upload(self, name, content, mime="application/octet-stream"):
            return client.post("/api/upload/", headers=admin, files={"file": (name, content, mime)})

        def list(self):
            response = client.get("/api/documents/", headers=admin)
            assert response.status_code == 200
            return response.json()

        def delete(self, item):
            return client.delete("/api/documents/" + str(item["id"]), headers=admin)

        def ask(self):
            return client.post("/api/chat/", headers=admin, json={"question": "apple"})

    instance = Documents()
    assert instance.list() == []
    yield instance
    for item in instance.list():
        assert instance.delete(item).status_code == 200


@pytest.mark.parametrize("name", [
    "../report.txt", "folder/name.txt", "C:\\temp\\report.txt", "CON.txt",
    "a:b.txt", ".hidden.txt", "report.txt ", "x" * 181 + ".txt",
])
def test_unsafe_names(api, name):
    result = api.upload(name, b"data")
    assert result.status_code == 400
    assert api.list() == []


@pytest.mark.parametrize("name,content,expected", [
    ("file.exe", b"data", 415),
    ("file.txt.exe", b"data", 415),
    ("file.doc", b"data", 415),
    ("empty.txt", b" ", 422),
    ("binary.txt", b"\x00binary", 422),
    ("wrong.txt", b"%PDF-1.4", 422),
    ("wrong.pdf", b"plain text", 422),
    ("wrong.docx", b"PK\x03\x04junk", 422),
    ("invalid.txt", b"\xff", 422),
])
def test_type_and_content(api, name, content, expected):
    assert api.upload(name, content, "application/pdf").status_code == expected
    assert api.list() == []


def test_upload_limits(api, client, admin):
    from app.document_loader import MAX_BYTES
    assert api.upload("huge.txt", b"x" * (MAX_BYTES + 1)).status_code == 413
    assert client.post("/api/upload/", headers=admin,
                       content=b"x" * (MAX_BYTES + 65537)).status_code == 413
    assert api.list() == []


def test_supported_formats(api):
    word = WordDocument()
    word.add_paragraph("pear handbook")
    data = BytesIO()
    word.save(data)
    assert api.upload("manual.DOCX", data.getvalue()).status_code == 200
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    page = writer.add_blank_page(width=200, height=200)
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
        NameObject("/Encoding"): NameObject("/WinAnsiEncoding"),
    })
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})
    })
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 15 100 Td (apple handbook) Tj ET")
    page[NameObject("/Contents")] = writer._add_object(stream)
    data = BytesIO()
    writer.write(data)
    assert api.upload("manual.pdf", data.getvalue()).status_code == 200
    answer = api.ask().json()
    assert answer["source"] == "manual.pdf"
    citation, = answer["citations"]
    assert citation["page"] == 2 and citation["excerpt"] == "apple handbook"


def test_duplicate_cannot_overwrite(api):
    response = api.upload("Notes.txt", b"original apple")
    assert response.status_code == 200
    assert "filepath" not in response.json()
    assert api.upload("notes.TXT", b"replacement").status_code == 409
    assert len(api.list()) == 1
    stored, = Path("uploads").glob("*.txt")
    assert stored.name != "Notes.txt" and stored.read_bytes() == b"original apple"


def test_delete_removes_vectors_context_and_citation(api, monkeypatch):
    from app.services import catalog
    first = api.upload("a.txt", b"apple secret").json()
    second = api.upload("b.txt", b"pear allowed").json()
    assert api.ask().json()["source"] == "a.txt"
    previous = catalog._snapshot
    assert api.delete(first).status_code == 200
    assert catalog._snapshot.store.index.ntotal == 1
    # Simulate another process that still has the old FAISS snapshot.
    monkeypatch.setattr(catalog, "_snapshot", previous)
    answer = api.ask().json()
    assert "secret" not in answer["answer"] and answer["source"] == "b.txt"
    assert api.delete(second).status_code == 200
    assert catalog._snapshot.store is None
    assert api.ask().json()["source"] is None
    assert api.delete(second).status_code == 404


@pytest.mark.parametrize("source,expected", [(0, None), (2, "b.txt"), (3, None)])
def test_citation_must_match_retrieved_excerpt(api, monkeypatch, source, expected):
    from app.services import rag_service
    from app.services.llm_service import Answer
    api.upload("a.txt", b"apple")
    api.upload("b.txt", b"pear")
    evidence = [{"source": source, "quote": "pear"}] if source else []
    monkeypatch.setattr(rag_service, "ask_llm", lambda _: Answer(answer="pear", evidence=evidence))
    result = api.ask()
    if source == 3:
        assert result.status_code == 502
    else:
        assert result.status_code == 200 and result.json()["source"] == expected
        if source == 0:
            assert "not available" in result.json()["answer"]


@pytest.mark.parametrize("answer,quote", [
    ("27 days", "Annual leave is 17 days."),
    ("17 days", "Invented policy sentence."),
    ("7 days", "7 days"),
    ("Travel is free", "Annual leave is 17 days."),
])
def test_unsupported_citation_abstains(api, monkeypatch, answer, quote):
    from app.services import rag_service
    from app.services.llm_service import Answer
    api.upload("policy.txt", b"Annual leave is 17 days.")
    reply = Answer(answer=answer, evidence=[{"source": 1, "quote": quote}])
    monkeypatch.setattr(rag_service, "ask_llm", lambda _: reply)
    result = api.ask().json()
    assert "not available" in result["answer"]
    assert result["source"] is None and result["citations"] == []


def test_multiple_citations_after_restart(api, monkeypatch):
    from app.services import catalog, rag_service
    from app.services.llm_service import Answer
    item = api.upload("fruit.txt", b"x " * 250 + b"apple costs 15.").json()
    api.upload("other.txt", b"pear costs 20.")
    catalog._snapshot = None

    def generate(prompt):
        import json
        excerpts = json.loads(prompt)["excerpts"]
        evidence = [{"source": next(e["number"] for e in excerpts if quote in e["text"]),
                     "quote": quote} for quote in ["apple costs 15.", "pear costs 20."]]
        return Answer(answer=" apple costs 15.\n\n pear costs 20. ", evidence=evidence)

    monkeypatch.setattr(rag_service, "ask_llm", generate)
    result = api.ask().json()
    assert result["answer"] == "apple costs 15.\npear costs 20."
    first, second = result["citations"]
    assert first == {"document_id": item["id"], "filename": "fruit.txt", "page": None,
                     "chunk": 2, "excerpt": "apple costs 15."}
    assert second["filename"] == "other.txt" and second["chunk"] == 1
    assert result["source"] == "fruit.txt"


def test_hybrid_citations_restore_and_deletion(api, client, admin):
    from app.services import catalog

    def ask():
        return client.post("/api/chat/", headers=admin, json={"question": "HR-42"}).json()

    # The deterministic encoder ranks the general document first without BM25.
    api.upload("general.txt", b"General guide")
    item = api.upload("policy.txt", b"Apple policy HR-42").json()
    for restart in (False, True):
        if restart:
            catalog._snapshot = None
        result = ask()
        assert result["source"] == "policy.txt"
        assert result["citations"][0]["document_id"] == item["id"]
        assert result["citations"][0]["excerpt"] == "Apple policy HR-42"
    assert api.delete(item).status_code == 200
    result = ask()
    assert result["source"] == "general.txt"
    assert "HR-42" not in str(result)


def test_delete_during_inference_discards_reply(api, monkeypatch):
    from app.services import rag_service
    from app.services.upload_service import delete_document
    item = api.upload("first.txt", b"apple secret").json()

    def generate(prompt):
        delete_document(item["id"])
        return "secret"

    monkeypatch.setattr(rag_service, "ask_llm", generate)
    response = api.ask()
    assert response.status_code == 409 and "secret" not in response.text


def test_failed_index_build_rolls_back_both_operations(api, monkeypatch):
    from app.services import catalog
    item = api.upload("first.txt", b"apple").json()
    api.upload("second.txt", b"pear")
    before = api.list()
    files = set(Path("uploads").glob("*.txt"))

    def fail(*args):
        raise RuntimeError("simulated embedding failure")

    with monkeypatch.context() as patch:
        patch.setattr(catalog, "create_embeddings", fail)
        assert api.upload("failed.txt", b"fail").status_code == 503
        # Deletion no longer embeds the remaining documents.
        patch.setattr(catalog.VectorStore, "serialize", fail)
        assert api.delete(item).status_code == 503
    assert api.list() == before
    assert set(Path("uploads").glob("*.txt")) == files
    assert api.ask().json()["source"] == "first.txt"


def test_incremental_embeddings_and_restart(api, monkeypatch):
    from app.services import catalog
    from app.models.document import SearchCache
    calls = []
    encode = catalog.create_embeddings

    def record(chunks):
        calls.append([c["filename"] for c in chunks])
        return encode(chunks)

    monkeypatch.setattr(catalog, "create_embeddings", record)
    first = api.upload("first.txt", b"apple " * 100).json()
    stale_worker = catalog._snapshot
    second = api.upload("second.txt", b"pear").json()
    assert calls == [["first.txt", "first.txt"], ["second.txt"]]
    calls.clear()
    catalog._snapshot = stale_worker
    assert api.ask().json()["source"] == "first.txt"
    assert catalog._snapshot.store.index.ntotal == 3
    catalog._snapshot = None
    with monkeypatch.context() as patch:
        patch.setattr(catalog, "extract_sections", lambda *_: pytest.fail("unexpected extraction"))
        assert api.ask().json()["source"] == "first.txt"
        assert api.delete(first).status_code == 200
        catalog._snapshot = None
        result = api.ask().json()
        assert result["source"] == "second.txt" and "apple apple" not in result["answer"]
        assert catalog._snapshot.store.index.ntotal == 1
        assert api.delete(second).status_code == 200
    assert calls == []
    with catalog.SessionLocal() as db:
        assert db.get(SearchCache, 1) is None


def test_changed_file_and_damaged_cache(api, monkeypatch):
    from app.services import catalog
    from app.models.document import SearchCache
    api.upload("first.txt", b"apple")
    original, = Path("uploads").glob("*.txt")
    api.upload("second.txt", b"pear")
    calls = []
    encode = catalog.create_embeddings

    def record(chunks):
        calls.extend(c["filename"] for c in chunks)
        return encode(chunks)

    monkeypatch.setattr(catalog, "create_embeddings", record)
    original.write_bytes(b"apple changed")
    catalog._snapshot = None
    assert "apple changed" in api.ask().json()["answer"]
    assert calls == ["first.txt"]
    with catalog.SessionLocal() as db:
        db.get(SearchCache, 1).vectors = b"truncated"
        db.commit()
    calls.clear()
    catalog._snapshot = None
    assert api.ask().json()["source"] == "first.txt"
    assert calls == ["first.txt", "second.txt"]


def test_cleanup_retry_and_orphan_isolation(api, monkeypatch):
    from app.services import catalog
    item = api.upload("first.txt", b"apple secret").json()
    stored, = Path("uploads").glob("*.txt")
    original = Path.unlink

    def blocked(path, *args, **kwargs):
        if path == stored:
            raise PermissionError
        return original(path, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "unlink", blocked)
        response = api.delete(item)
        assert response.status_code == 200 and "pending" in response.json()["message"]
        assert stored.exists()
        catalog._snapshot = None
        assert api.ask().json()["source"] is None
    assert api.list() == [] and not stored.exists()


def test_restart_recovers_interrupted_upload_without_deleting_unmanaged_files(api):
    from app.core.database import SessionLocal
    from app.models.document import FileCleanup
    from app.services import catalog
    partial = Path("uploads") / (uuid4().hex + ".txt")
    partial.write_text("interrupted")
    unmanaged = Path("uploads/orphan.txt")
    unmanaged.write_text("apple secret")
    with SessionLocal() as db:
        db.add(FileCleanup(filename=partial.name))
        db.commit()
    catalog._snapshot = None
    assert api.ask().json()["source"] is None
    assert not partial.exists() and unmanaged.exists()
    unmanaged.unlink()


def test_external_path_is_never_read_or_deleted(api):
    from app.core.database import SessionLocal
    from app.models.document import Document
    outside = Path("outside.txt")
    outside.write_text("apple secret")
    with SessionLocal() as db:
        row = Document(filename="outside.txt", filepath="uploads/../outside.txt")
        db.add(row)
        db.commit()
        try:
            item, = api.list()
            assert item["status"] == "Unavailable"
            assert api.ask().json()["source"] is None
            assert api.delete(item).status_code == 409
            assert outside.read_text() == "apple secret"
        finally:
            db.delete(row)
            db.commit()


def test_missing_file_and_restoration(api):
    api.upload("file.txt", b"apple")
    stored, = Path("uploads").glob("*.txt")
    stored.unlink()
    assert api.ask().json()["source"] is None
    assert api.list()[0]["status"] == "Unavailable"
    stored.write_text("apple")
    assert api.ask().json()["source"] == "file.txt"
    assert api.list()[0]["status"] == "Indexed"


@pytest.mark.parametrize("operation", ["upload", "delete"])
def test_failed_sql_commit_preserves_last_snapshot(api, monkeypatch, operation):
    from sqlalchemy.orm import Session
    from app.services import catalog

    item = api.upload("original.txt", b"apple").json()
    original = Session.commit
    previous = catalog._snapshot
    files = set(Path("uploads").glob("*.txt"))
    # Upload commits its recovery task first, then the actual document.
    fail_at = 2 if operation == "upload" else 1
    calls = 0

    def commit(db):
        nonlocal calls
        calls += 1
        if calls == fail_at:
            raise RuntimeError("simulated transaction failure")
        return original(db)

    with monkeypatch.context() as patch:
        patch.setattr(Session, "commit", commit)
        result = api.upload("next.txt", b"pear") if operation == "upload" else api.delete(item)
        assert result.status_code == 503
    assert catalog._snapshot is previous
    assert api.list() == [item]
    assert set(Path("uploads").glob("*.txt")) == files
    assert api.ask().json()["source"] == "original.txt"


def test_legacy_windows_file_and_shared_references(api):
    from app.core.database import SessionLocal
    from app.models.document import Document

    legacy = Path("uploads/policy.txt")
    legacy.write_text("apple")
    with SessionLocal() as db:
        for _ in range(2):
            db.add(Document(filename="policy.txt", filepath=r"uploads\policy.txt"))
        db.commit()
    first, second = api.list()
    assert api.delete(first).status_code == 200 and legacy.exists()
    assert api.ask().json()["source"] == "policy.txt"
    assert api.delete(second).status_code == 200 and not legacy.exists()


def test_existing_storage_name_is_not_overwritten(api, monkeypatch):
    from app.services import upload_service
    fixed = uuid4()
    original = Path("uploads") / (fixed.hex + ".txt")
    original.write_bytes(b"existing data")
    monkeypatch.setattr(upload_service, "uuid4", lambda: fixed)
    try:
        assert api.upload("new.txt", b"replacement").status_code == 409
        assert original.read_bytes() == b"existing data"
        assert api.list() == []
    finally:
        original.unlink()
