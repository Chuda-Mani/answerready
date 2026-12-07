"""AI client: asks an open-source model for a JSON answer, with backups.

Groq, OpenRouter and Ollama all speak the same "OpenAI-style" chat API, so one small
client talks to all three. It tries them in order:

    1. Groq        main: fast, free tier, open-weight models (needs GROQ_API_KEY)
    2. OpenRouter  backup: free models (needs OPENROUTER_API_KEY)
    3. Ollama      on my laptop, for testing offline (needs OLLAMA_MODEL)

If Groq says "too many requests" (429), we wait briefly and try once more before moving
on. If a provider fails or sends back something that isn't valid JSON, we try the next.
Error messages name the provider and the problem, never the key.
"""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

import httpx

from app.config import Settings, get_settings

GROQ_BASE_URL = "https://api.groq.com/openai/v1"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
REQUEST_TIMEOUT = 60.0  # seconds; AI answers can take a while
MAX_RETRY_WAIT = 10.0  # never wait longer than this after a 429
JSON_INSTRUCTION = "Reply with one valid JSON object only, no other text."


class AIError(Exception):
    """No AI provider could give a usable answer."""


@dataclass(frozen=True)
class Provider:
    name: str
    base_url: str
    model: str
    api_key: str = ""  # Ollama needs none

    def __repr__(self) -> str:  # never show the key
        return f"Provider({self.name!r}, model={self.model!r})"


def providers_from_settings(settings: Settings) -> list[Provider]:
    providers = []
    if settings.groq_api_key:
        providers.append(
            Provider("groq", GROQ_BASE_URL, settings.groq_model, settings.groq_api_key)
        )
    if settings.openrouter_api_key:
        providers.append(
            Provider(
                "openrouter",
                OPENROUTER_BASE_URL,
                settings.openrouter_model,
                settings.openrouter_api_key,
            )
        )
    if settings.ollama_model:
        providers.append(Provider("ollama", settings.ollama_base_url, settings.ollama_model))
    return providers


def parse_json_object(text: str) -> dict:
    """Pull the JSON object out of a model's answer, even if it added extra text."""
    cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)  # reasoning models
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned.strip())
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("the answer contained no JSON object")
    data = json.loads(cleaned[start : end + 1])  # raises ValueError if broken
    if not isinstance(data, dict):
        raise ValueError("the answer was not a JSON object")
    return data


class AIClient:
    def __init__(
        self,
        providers: list[Provider],
        *,
        http: httpx.AsyncClient | None = None,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    ):
        self.providers = providers
        self._http = http
        self._sleep = sleep  # tests pass a fake so they don't really wait

    @classmethod
    def from_env(cls, **kwargs) -> AIClient:
        return cls(providers_from_settings(get_settings()), **kwargs)

    @property
    def configured(self) -> bool:
        return bool(self.providers)

    async def complete_json(
        self, system: str, user: str, *, max_tokens: int = 2000, temperature: float = 0.2
    ) -> dict:
        """Ask the first working provider; return its answer as a dict. Raises AIError."""
        if not self.providers:
            raise AIError("No AI provider is set up. Add GROQ_API_KEY to the .env file.")
        messages = [
            {"role": "system", "content": f"{system}\n\n{JSON_INSTRUCTION}"},
            {"role": "user", "content": user},
        ]
        problems = []
        http = self._http or httpx.AsyncClient(timeout=REQUEST_TIMEOUT, trust_env=False)
        try:
            for provider in self.providers:
                try:
                    text = await self._ask(http, provider, messages, max_tokens, temperature)
                    return parse_json_object(text)
                except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
                    problems.append(f"{provider.name}: {_describe(exc)}")
        finally:
            if self._http is None:
                await http.aclose()
        raise AIError("All AI providers failed (" + "; ".join(problems) + ")")

    async def _ask(
        self,
        http: httpx.AsyncClient,
        provider: Provider,
        messages: list[dict],
        max_tokens: int,
        temperature: float,
    ) -> str:
        headers = {"Content-Type": "application/json"}
        if provider.api_key:
            headers["Authorization"] = f"Bearer {provider.api_key}"
        if provider.name == "openrouter":
            headers["X-Title"] = "AnswerReady"
        body = {
            "model": provider.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "response_format": {"type": "json_object"},
        }
        url = f"{provider.base_url}/chat/completions"

        response = await http.post(url, headers=headers, json=body)
        if response.status_code == 429:  # too many requests: wait a little, try once more
            await self._sleep(_retry_wait(response))
            response = await http.post(url, headers=headers, json=body)
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]


def _retry_wait(response: httpx.Response) -> float:
    try:
        return min(float(response.headers.get("retry-after", "2")), MAX_RETRY_WAIT)
    except ValueError:
        return 2.0


def _describe(exc: Exception) -> str:
    """Short, key-free description of what went wrong."""
    if isinstance(exc, httpx.HTTPStatusError):
        return f"HTTP {exc.response.status_code}"
    if isinstance(exc, httpx.TimeoutException):
        return "timed out"
    if isinstance(exc, httpx.HTTPError):
        return "could not connect"
    return f"unusable answer ({exc})"[:120]
