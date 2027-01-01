from fastapi import HTTPException

from app.services.catalog import catalog, synchronize
from app.services.embedding_service import create_embeddings
from app.services.prompt_service import build_prompt
from app.services.llm_service import ask_llm


def ask_rag(query: str):
    if query.lower().strip() in {"hi", "hello", "hey"}:
        return {"answer": "Hello! How can I help you today?", "source": None}

    with catalog() as db:
        snapshot = synchronize(db)
        if snapshot.store is None:
            return {"answer": "No documents have been uploaded yet.", "source": None}
        embedding = create_embeddings([{"text": query}])[0]
        retrieved = snapshot.store.search(embedding, k=3)

    # Allow mutations during slow inference, but never return a superseded answer.
    answer = ask_llm(build_prompt(query, retrieved))
    with catalog() as db:
        if synchronize(db).version != snapshot.version:
            raise HTTPException(409, "Documents changed. Please ask again.")
        if answer.source == 0:
            return {"answer": "The information is not available in the uploaded documents.",
                    "source": None}
        if answer.source > len(retrieved):
            raise HTTPException(502, "Ollama returned an invalid document reference.")
        return {"answer": answer.answer, "source": retrieved[answer.source - 1]["filename"]}
