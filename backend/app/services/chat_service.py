import hashlib
import re
from time import perf_counter
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import func

from app.models.chat import Turn, TurnTiming
from app.services.catalog import catalog, synchronize
from app.services.rag_service import ask_rag, grounded_reply


def _owned(db, user):
    return db.query(Turn).filter_by(owner=user.id, email=user.email)


def conversations(db, user):
    latest = (_owned(db, user).with_entities(func.max(Turn.id))
              .group_by(Turn.conversation_id))
    return [{"conversation_id": row.conversation_id, "title": row.question[:80]}
            for row in _owned(db, user).filter(Turn.id.in_(latest))
            .order_by(Turn.id.desc()).with_entities(Turn.conversation_id, Turn.question)]


def _turns(db, user, key, limit=None):
    query = _owned(db, user).filter_by(conversation_id=key).order_by(Turn.id.desc())
    rows = query.limit(limit).all()
    if not rows:
        raise HTTPException(404, "Conversation not found")
    return rows[::-1]


def _versions(snapshot):
    # SQLite may reuse document IDs. Bind history to the actual file revision.
    return {str(entry[0]): hashlib.sha256(repr(entry).encode()).hexdigest()
            for entry in snapshot.version if entry[-1] is not None}


def _current(row, versions):
    return row.dependencies.items() <= versions.items()


def history(user, key):
    with catalog() as db:
        rows = _turns(db, user, key)
        versions = _versions(synchronize(db))
        result = []
        for row in rows:
            valid = _current(row, versions)
            result.append({"question": row.question,
                           "answer": row.answer if valid else "Source no longer available.",
                           "citations": row.citations if valid else []})
        return result


def chat_with_ai(request, user):
    started = perf_counter()
    question = request.question.strip()
    if not question:
        raise HTTPException(422, "Question cannot be empty")
    key = request.conversation_id or uuid4().hex
    previous, dependencies = [], {}
    with catalog() as db:
        rows = _turns(db, user, key, 2) if request.conversation_id else []
        snapshot = synchronize(db)
        versions = _versions(snapshot)
        # Leave standalone searches unchanged when the user switches topics.
        if re.search(r"\b(it|its|they|them|their|that|this|those|these|he|she|there|"
                     r"more|again)\b|^(and|what about|how about|why|when|where)\b",
                     question, re.I):
            for row in rows:
                if not row.citations or not _current(row, versions):
                    previous.clear()
                    dependencies.clear()
                    continue
                previous.append({"question": row.question[:500], "answer": row.answer[:500]})
                dependencies.update(row.dependencies)

    # Release the catalog lock during inference. Validate and save atomically.
    result, retrieved = ask_rag(question, snapshot, previous)
    with catalog() as db:
        if synchronize(db).version != snapshot.version:
            raise HTTPException(409, "Documents changed. Please ask again.")
        reply = result if retrieved is None else grounded_reply(result, retrieved)
        citations = reply.get("citations", [])
        for citation in citations:
            doc = str(citation["document_id"])
            dependencies[doc] = versions[doc]
        turn = Turn(owner=user.id, email=user.email, conversation_id=key,
                    question=question, answer=reply["answer"], citations=citations,
                    dependencies=dependencies)
        db.add(turn)
        db.flush()
        db.add(TurnTiming(turn_id=turn.id, elapsed_ms=(perf_counter() - started) * 1000))
        db.commit()
    return {**reply, "conversation_id": key}
