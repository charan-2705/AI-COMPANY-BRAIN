"""Isolated real SQLite, parsers, auth and FAISS. No model downloads or inference."""
import secrets
import sys
from types import SimpleNamespace

import numpy as np
import pytest
from fastapi.testclient import TestClient


def vectors(chunks):
    return np.array([[int(word in chunk["text"].lower()) for word in ("apple", "pear")]
                     for chunk in chunks], dtype="float32")


@pytest.fixture(scope="session")
def client(tmp_path_factory):
    with pytest.MonkeyPatch.context() as patch:
        patch.chdir(tmp_path_factory.mktemp("access"))
        patch.setenv("DATABASE_URL", "sqlite:///./test.db")
        patch.setenv("SECRET_KEY", secrets.token_urlsafe(48))
        patch.setenv("ALGORITHM", "HS256")
        patch.setenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60")
        patch.setitem(sys.modules, "app.services.embedding_service",
                      SimpleNamespace(create_embeddings=vectors))
        patch.setitem(sys.modules, "app.services.llm_service",
                      SimpleNamespace(ask_llm=lambda prompt: prompt))
        from app.main import app
        from app.core.database import engine
        assert engine.url.database == "./test.db"
        with TestClient(app) as test_client:
            yield test_client
        engine.dispose()
