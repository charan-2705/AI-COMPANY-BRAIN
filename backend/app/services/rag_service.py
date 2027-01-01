import re

from fastapi import HTTPException

from app.services.catalog import catalog, synchronize
from app.services.embedding_service import create_embeddings
from app.services.prompt_service import build_prompt
from app.services.llm_service import ask_llm


def _grounded_reply(result, retrieved):
    unavailable = {"answer": "The information is not available in the uploaded documents.",
                   "source": None, "citations": []}
    citations = []
    for item in result.evidence:
        if item.source > len(retrieved):
            raise HTTPException(502, "Ollama returned an invalid document reference.")
        chunk = retrieved[item.source - 1]
        text = " ".join(chunk["text"].split())
        quote = " ".join(item.quote.split())
        if not quote or not re.search(r"(?<!\w)" + re.escape(quote) + r"(?!\w)", text):
            return unavailable
        citation = {key: chunk[key] for key in ("document_id", "filename", "chunk", "page")}
        citation["excerpt"] = quote
        if citation not in citations:
            citations.append(citation)
    if not citations:
        return unavailable

    # Reject invented quantities and replies with no meaningful evidence overlap.
    evidence = " ".join(c["excerpt"] for c in citations).casefold()
    answer = "\n".join(line.strip() for line in result.answer.splitlines() if line.strip())
    numbers = r"\d+(?:[.,:]\d+)*%?"
    if not set(re.findall(numbers, answer)) <= set(re.findall(numbers, evidence)):
        return unavailable
    terms = set(re.findall(r"\w+", answer.casefold())) - {
        "a", "an", "the", "of", "is", "are", "and", "it", "to", "at", "in", "for", "on",
    }
    if not terms or len(terms.intersection(re.findall(r"\w+", evidence))) * 2 < len(terms):
        return unavailable
    return {"answer": answer, "source": citations[0]["filename"], "citations": citations}


def ask_rag(query: str):
    if query.lower().strip() in {"hi", "hello", "hey"}:
        return {"answer": "Hello! How can I help you today?", "source": None}

    with catalog() as db:
        snapshot = synchronize(db)
        if snapshot.store is None:
            return {"answer": "No documents have been uploaded yet.", "source": None}
        embedding = create_embeddings([{"text": query}])[0]
        retrieved = snapshot.store.search(embedding, k=3, query=query)

    # Allow mutations during slow inference, but never return a superseded answer.
    answer = ask_llm(build_prompt(query, retrieved))
    with catalog() as db:
        if synchronize(db).version != snapshot.version:
            raise HTTPException(409, "Documents changed. Please ask again.")
        return _grounded_reply(answer, retrieved)
