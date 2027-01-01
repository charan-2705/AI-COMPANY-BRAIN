"""Offline Ollama protocol and API tests. No external model or server required."""
import json

import httpx
import pytest
from fastapi import HTTPException

from app.services import llm_service as llm


@pytest.fixture(autouse=True)
def local_settings(monkeypatch):
    for key in ("OLLAMA_HOST", "OLLAMA_MODEL", "OLLAMA_TIMEOUT_SECONDS"):
        monkeypatch.delenv(key, raising=False)


def test_local_protocol(monkeypatch):
    monkeypatch.setenv("OLLAMA_TIMEOUT_SECONDS", "31")
    requests = []
    original = httpx.Client

    def handle(request):
        assert request.url.host == "127.0.0.1"
        assert request.extensions["timeout"]["read"] == 31
        data = json.loads(request.content)
        requests.append(request.url.path)
        assert data["model"] == "qwen3:4b"
        if request.url.path == "/api/show":
            assert "messages" not in data
            return httpx.Response(200, json={"details": {}})
        assert data["think"] is False and data["stream"] is False
        assert data["format"]["type"] == "object"
        return httpx.Response(200, json={
            "done": True,
            "message": {"thinking": "hidden", "content": '<think>hidden</think>{"answer":"17 days","evidence":[{"source":1,"quote":"17 days"}]}'}
        })

    monkeypatch.setattr(httpx, "Client", lambda **kw: original(transport=httpx.MockTransport(handle), **kw))
    assert llm.ask_llm("synthetic") == llm.Answer(answer="17 days", evidence=[{"source": 1, "quote": "17 days"}])
    assert requests == ["/api/show", "/api/chat"]


@pytest.mark.parametrize("reply", [
    {"done": False}, {"done": True, "message": {}},
    {"done": True, "done_reason": "length", "message": {"content": '{"answer":"short","evidence":[{"source":1,"quote":"17 days"}]}'}},
    {"done": True, "message": {"content": '{"answer":"<think>not finished","evidence":[{"source":1,"quote":"17 days"}]}'}},
    {"done": True, "message": {"content": '{"answer":"hidden</think>answer","evidence":[{"source":1,"quote":"17 days"}]}'}},
    {"done": True, "message": {"content": '{"answer":"","evidence":[{"source":1,"quote":"17 days"}]}'}},
    {"done": True, "message": {"content": '{"answer":"invalid","evidence":[{"source":4,"quote":"bad"}]}'}},
    {"done": True, "message": {"content": "unstructured response"}},
])
def test_invalid_responses_are_not_returned(monkeypatch, reply):
    def post(self, path, **kwargs):
        return httpx.Response(200, request=httpx.Request("POST", "http://localhost"),
                              json=reply if path == "/api/chat" else {"details": {}})
    monkeypatch.setattr(httpx.Client, "post", post)
    with pytest.raises(HTTPException) as exc:
        llm.ask_llm("internal document")
    assert exc.value.status_code == 502
    assert "internal" not in exc.value.detail and "hidden" not in exc.value.detail


@pytest.mark.parametrize("key,value", [
    ("OLLAMA_HOST", "http://example.org:11434"),
    ("OLLAMA_HOST", "http://localhost:11434/other"),
    ("OLLAMA_TIMEOUT_SECONDS", "nan"),
    ("OLLAMA_TIMEOUT_SECONDS", "0"),
    ("OLLAMA_MODEL", "example:cloud"),
])
def test_bad_configuration_fails_locally(monkeypatch, key, value):
    monkeypatch.setenv(key, value)
    monkeypatch.setattr(httpx.Client, "post", lambda *a, **kw: pytest.fail("unexpected request"))
    with pytest.raises(HTTPException) as exc:
        llm.ask_llm("internal document")
    assert exc.value.status_code == 503


@pytest.mark.parametrize("failure,status", [
    (httpx.ReadTimeout("private"), 504),
    (httpx.ConnectError("private"), 503),
    (404, 503), (500, 502), ("remote", 503),
])
def test_unavailable_provider(monkeypatch, failure, status):
    def post(self, path, **kwargs):
        assert path == "/api/show"
        if isinstance(failure, Exception):
            raise failure
        request = httpx.Request("POST", "http://localhost")
        if failure == "remote":
            return httpx.Response(200, request=request, json={"remote_host": "private"})
        return httpx.Response(failure, request=request, text="private")

    monkeypatch.setattr(httpx.Client, "post", post)
    with pytest.raises(HTTPException) as exc:
        llm.ask_llm("private")
    assert exc.value.status_code == status
    assert "private" not in exc.value.detail


def test_strip_inline_reasoning():
    content = json.dumps({"answer": "<think>\nhidden\n</think>\n17 days", "evidence": [{"source": 1, "quote": "17 days"}]})
    result = llm._parse_answer({"done": True, "message": {"content": content}})
    assert result.answer == "17 days"
