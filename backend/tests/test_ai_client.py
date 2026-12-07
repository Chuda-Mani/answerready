"""Tests for the AI client, using a fake AI server: no key and no internet needed."""

import json

import httpx
import pytest

from app.ai.client import AIClient, AIError, Provider, parse_json_object, providers_from_settings
from app.config import Settings, get_settings

FAKE_KEY = "gsk_TEST_SECRET_123"
GROQ = Provider("groq", "https://api.groq.com/openai/v1", "llama-3.3-70b-versatile", FAKE_KEY)
BACKUP = Provider("openrouter", "https://openrouter.ai/api/v1", "openrouter/free", "or-key")


def chat_reply(content: str) -> httpx.Response:
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})


async def no_wait(seconds: float) -> None:
    waits.append(seconds)


waits: list[float] = []


def ai_client(handler, providers=(GROQ, BACKUP)) -> AIClient:
    waits.clear()
    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return AIClient(list(providers), http=http, sleep=no_wait)


# ---------- reading the model's answer ----------


@pytest.mark.parametrize(
    "text",
    [
        '{"ok": true}',
        '```json\n{"ok": true}\n```',
        'Sure! Here it is:\n{"ok": true}\nHope that helps.',
        '<think>Let me think about this {not json}</think>{"ok": true}',
    ],
)
def test_parse_json_object_handles_extra_text(text):
    assert parse_json_object(text) == {"ok": True}


@pytest.mark.parametrize("text", ["no json here", "[1, 2, 3]", '{"broken": }'])
def test_parse_json_object_rejects_bad_answers(text):
    with pytest.raises(ValueError):
        parse_json_object(text)


# ---------- talking to providers ----------


@pytest.mark.anyio
async def test_asks_groq_for_json():
    seen = []

    def handler(request):
        seen.append(request)
        return chat_reply('{"questions": ["Q1"]}')

    result = await ai_client(handler).complete_json("You are helpful.", "List questions.")

    assert result == {"questions": ["Q1"]}
    request = seen[0]
    assert str(request.url) == "https://api.groq.com/openai/v1/chat/completions"
    assert request.headers["authorization"] == f"Bearer {FAKE_KEY}"
    body = json.loads(request.content)
    assert body["model"] == "llama-3.3-70b-versatile"
    assert body["response_format"] == {"type": "json_object"}
    assert "JSON" in body["messages"][0]["content"]  # JSON mode needs the word in the prompt
    assert body["messages"][1] == {"role": "user", "content": "List questions."}


@pytest.mark.anyio
async def test_too_many_requests_waits_and_retries_once():
    replies = [httpx.Response(429, headers={"retry-after": "3"}), chat_reply('{"ok": 1}')]

    result = await ai_client(lambda request: replies.pop(0)).complete_json("s", "u")

    assert result == {"ok": 1}
    assert waits == [3.0]


@pytest.mark.anyio
async def test_long_retry_after_is_capped():
    replies = [httpx.Response(429, headers={"retry-after": "120"}), chat_reply('{"ok": 1}')]
    await ai_client(lambda request: replies.pop(0)).complete_json("s", "u")
    assert waits == [10.0]


@pytest.mark.anyio
@pytest.mark.parametrize(
    "groq_reply",
    [
        httpx.Response(500),
        httpx.Response(401),
        chat_reply("Sorry, I can't answer in JSON."),
        httpx.Response(200, json={"unexpected": "shape"}),
    ],
)
async def test_falls_back_to_the_next_provider(groq_reply):
    def handler(request):
        if request.url.host == "api.groq.com":
            return groq_reply
        return chat_reply('{"from": "backup"}')

    assert await ai_client(handler).complete_json("s", "u") == {"from": "backup"}


@pytest.mark.anyio
async def test_all_providers_failing_gives_a_clear_error_without_the_key():
    def handler(request):
        if request.url.host == "api.groq.com":
            raise httpx.ConnectTimeout("slow", request=request)
        return httpx.Response(503)

    with pytest.raises(AIError) as error:
        await ai_client(handler).complete_json("s", "u")

    message = str(error.value)
    assert "groq: timed out" in message
    assert "openrouter: HTTP 503" in message
    assert FAKE_KEY not in message


@pytest.mark.anyio
async def test_no_provider_set_up():
    with pytest.raises(AIError, match="GROQ_API_KEY"):
        await AIClient([]).complete_json("s", "u")


# ---------- settings ----------


def test_providers_only_for_keys_that_are_set():
    settings = Settings(groq_api_key="k1", ollama_model="llama3.2")
    assert [p.name for p in providers_from_settings(settings)] == ["groq", "ollama"]
    assert providers_from_settings(Settings()) == []


def test_settings_ignore_placeholders_and_never_show_keys(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", FAKE_KEY)
    monkeypatch.setenv("OPENROUTER_API_KEY", "your-openrouter-key-here")  # the placeholder
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    settings = get_settings()

    assert settings.groq_api_key == FAKE_KEY
    assert settings.groq_model == "llama-3.3-70b-versatile"
    assert settings.openrouter_api_key == ""
    assert FAKE_KEY not in repr(settings)
    assert FAKE_KEY not in repr(Provider("groq", "u", "m", FAKE_KEY))
