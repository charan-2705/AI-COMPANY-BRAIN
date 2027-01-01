"""Non-streaming, local-only Ollama chat. Never forward raw provider output."""
import os
import re
from urllib.parse import urlsplit

import httpx
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.services.prompt_service import SYSTEM_PROMPT


class Evidence(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    source: int = Field(ge=1, le=3)
    quote: str = Field(min_length=1, max_length=500)


class Answer(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    answer: str
    evidence: list[Evidence] = Field(max_length=3)


def _settings():
    model = os.getenv("OLLAMA_MODEL", "qwen3:4b").strip()
    host = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434").strip().rstrip("/")
    try:
        url = urlsplit(host)
        timeout = float(os.getenv("OLLAMA_TIMEOUT_SECONDS", "120"))
        if (url.scheme != "http" or url.hostname not in {"localhost", "127.0.0.1", "::1"}
                or url.username is not None or url.path or url.query or url.fragment
                or not url.port or not 1 <= timeout <= 600
                or not model or model.lower().endswith((":cloud", "-cloud"))):
            raise ValueError
    except ValueError:
        raise HTTPException(503, "Check local Ollama host, model and timeout settings.") from None
    return host, model, timeout


def _parse_answer(response):
    if response.get("done") is not True or response.get("done_reason") == "length":
        raise ValueError
    # Ollama may send a separate thinking field or inline Qwen reasoning.
    content = response["message"]["content"]
    if not isinstance(content, str):
        raise ValueError
    content = re.sub(r"^\s*<think>.*?</think>\s*", "", content, flags=re.I | re.S)
    result = Answer.model_validate_json(content)
    text = re.sub(r"^\s*<think>.*?</think>\s*", "", result.answer, flags=re.I | re.S).strip()
    if re.search(r"<\s*/?\s*(?:think|thinking|analysis)\b", text, re.I):
        raise ValueError
    if result.evidence and not text:
        raise ValueError
    return Answer(answer=text, evidence=result.evidence)


def ask_llm(prompt: str) -> Answer:
    host, model, timeout = _settings()
    try:
        with httpx.Client(base_url=host, trust_env=False, follow_redirects=False,
                          timeout=httpx.Timeout(timeout, connect=min(5, timeout))) as client:
            # Check for missing and cloud-backed aliases before sending any excerpts.
            info = client.post("/api/show", json={"model": model}).raise_for_status().json()
            if not isinstance(info, dict) or info.get("remote_model") or info.get("remote_host"):
                raise HTTPException(503, "Select a locally installed Ollama model.")
            response = client.post("/api/chat", json={
                "model": model,
                "stream": False,
                "think": False,
                "format": Answer.model_json_schema(),
                "options": {"temperature": 0, "num_ctx": 4096, "num_predict": 512},
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
            })
            return _parse_answer(response.raise_for_status().json())
    except httpx.TimeoutException:
        raise HTTPException(504, "Ollama timed out. Please try again.") from None
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            raise HTTPException(503, "Model unavailable. Check OLLAMA_MODEL and ollama list.") from None
        raise HTTPException(502, "Ollama could not process this question.") from None
    except httpx.RequestError:
        raise HTTPException(503, "Cannot reach local Ollama. Check that it is running.") from None
    except (KeyError, TypeError, AttributeError, ValueError, ValidationError):
        raise HTTPException(502, "Ollama returned an invalid or incomplete answer. Please retry.") from None
