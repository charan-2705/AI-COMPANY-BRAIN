import json

import pytest


@pytest.fixture
def accounts(client):
    from uuid import uuid4
    from app.core.database import SessionLocal
    from app.core.security import create_access_token
    from app.models.user import User

    def headers(role):
        with SessionLocal() as db:
            user = User(name=role, email=uuid4().hex + "@example.org",
                        role=role, password="disabled")
            db.add(user)
            db.commit()
            return {"Authorization": "Bearer " + create_access_token(user)}

    return headers("employee"), headers("admin")


URL = "/api/chat/conversations"


def ask(client, headers, question, key=None):
    return client.post("/api/chat/", headers=headers,
                       json={"question": question, "conversation_id": key})


def test_invalid_question_is_not_echoed(client, accounts):
    user, _ = accounts
    response = ask(client, user, "private question" * 600)
    assert response.status_code == 422
    assert "private question" not in response.text


def test_private_responses_are_not_cacheable(client, accounts):
    user, _ = accounts
    response = ask(client, user, "hello")
    path = URL + "/" + response.json()["conversation_id"]
    for result in (response, client.get(URL, headers=user), client.get(path, headers=user),
                   client.get("/api/documents/", headers=user)):
        assert result.headers.get("cache-control") == "no-store"


def test_private_threads(client, accounts):
    from app.core.database import engine

    user, admin = accounts
    first = ask(client, user, "hello").json()
    key = first["conversation_id"]
    path = URL + "/" + key
    assert ask(client, user, "hi").json()["conversation_id"] != key
    engine.dispose()
    assert len(client.get(URL, headers=user).json()) == 2
    assert client.get(path, headers=user).json()[0]["answer"] == first["answer"]
    assert client.get(URL).status_code == client.get(path).status_code == 401
    assert client.get(URL, headers=admin).json() == []
    assert client.get(path, headers=admin).status_code == 404
    assert ask(client, admin, "hello", key).status_code == 404
    assert len(client.get(path, headers=user).json()) == 1


def test_follow_up_and_deleted_source(client, accounts, monkeypatch):
    from app.services import rag_service

    user, admin = accounts
    prompts = []
    echo = rag_service.ask_llm

    def capture(prompt):
        prompts.append(json.loads(prompt))
        return echo(prompt)

    monkeypatch.setattr(rag_service, "ask_llm", capture)
    for name in ("apple", "pear"):
        response = client.post("/api/upload/", headers=admin,
                               files={"file": (name + ".txt", name.encode() + b" secret")})
        assert response.status_code == 200
    try:
        first = ask(client, user, "pear").json()
        key = first["conversation_id"]
        path = URL + "/" + key
        follow = ask(client, user, "What about it?", key).json()
        assert prompts[-1]["previous_turns"][0]["answer"] == "pear secret"
        assert follow["citations"] == first["citations"]
        assert client.get(path, headers=user).json()[1]["citations"] == first["citations"]
        ask(client, user, "What about it?")
        assert "previous_turns" not in prompts[-1]
        doc = "/api/documents/" + str(first["citations"][0]["document_id"])
        assert client.delete(doc, headers=user).status_code == 403
        assert client.delete(doc, headers=admin).status_code == 200
        from app.core.database import SessionLocal
        from app.models.chat import Turn
        with SessionLocal() as db:
            stored = db.query(Turn).filter_by(conversation_id=key).all()
            assert len(stored) == 2
            assert all(not row.citations and "secret" not in row.answer for row in stored)
        turns = client.get(path, headers=user).json()
        assert all(not t["citations"] and "secret" not in t["answer"] for t in turns)
        assert "pear secret" not in ask(client, user, "Explain it", key).text
        assert "previous_turns" not in prompts[-1]
    finally:
        for item in client.get("/api/documents/", headers=admin).json():
            client.delete("/api/documents/" + str(item["id"]), headers=admin)
