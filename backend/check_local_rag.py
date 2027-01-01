"""Optional live integration check. Run from backend with the locked environment."""
import os
import secrets
import sys
import tempfile
from contextlib import chdir
from pathlib import Path
from time import monotonic

from fastapi.testclient import TestClient


def check():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    os.environ.update(
        DATABASE_URL="sqlite:///./live-test.db",
        SECRET_KEY=secrets.token_urlsafe(48),
        PYTHON_DOTENV_DISABLED="1",
        HF_HUB_OFFLINE="1",
        OLLAMA_HOST="http://127.0.0.1:11434",
        OLLAMA_MODEL="qwen3:4b",
    )
    with tempfile.TemporaryDirectory() as tmp, chdir(tmp):
        from app.main import app
        from app.core.database import SessionLocal, engine
        from app.core.security import create_access_token
        from app.models.user import User

        try:
            with TestClient(app) as client, SessionLocal() as db:
                user = User(name="Test", email="test@example.com", password="disabled", role="admin")
                db.add(user)
                db.commit()
                client.headers["Authorization"] = "Bearer " + create_access_token(user)
                for name, text in [("leave.txt", "Employees receive 17 days of annual leave."),
                                   ("lunch.txt", "The staff cafeteria opens for lunch at 12:30 PM.")]:
                    response = client.post("/api/upload/", files={"file": (name, text.encode())})
                    response.raise_for_status()

                cases = [
                    ("How many days of annual leave do employees receive?", "17", "leave.txt"),
                    ("When does the staff cafeteria open for lunch?", "12:30", "lunch.txt"),
                    ("Who is the CEO?", "not available", None),
                ]
                for question, expected, source in cases:
                    start = monotonic()
                    response = client.post("/api/chat/", json={"question": question})
                    if response.status_code != 200:
                        raise RuntimeError(f"Chat failed with HTTP {response.status_code}")
                    result = response.json()
                    answer = result["answer"]
                    citations = result["citations"]
                    if source:
                        assert citations[0]["filename"] == source
                        assert expected in citations[0]["excerpt"]
                        assert citations[0]["chunk"] == 1 and citations[0]["page"] is None
                    else:
                        assert not citations
                    if (expected not in answer or result["source"] != source
                            or "think>" in answer.lower() or len(answer) > 180):
                        raise RuntimeError(f"Unexpected answer or citation for {question}")
                    print(f"PASS {question} ({monotonic() - start:.1f}s) source={source}", flush=True)
        finally:
            engine.dispose()


if __name__ == "__main__":
    check()
