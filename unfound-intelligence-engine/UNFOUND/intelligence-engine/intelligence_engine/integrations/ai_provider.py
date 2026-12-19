"""Optional AI provider interface and Groq REST implementation."""

from __future__ import annotations

import hashlib
import json
import logging
from abc import ABC, abstractmethod
from typing import Any, Optional

import httpx

from intelligence_engine.config import EngineConfig
from intelligence_engine.storage.repositories import CacheRepository

logger = logging.getLogger(__name__)


class AIProviderError(RuntimeError):
    """Raised when an AI provider call fails or returns invalid output."""


class AIProvider(ABC):
    """Abstract provider interface for structured JSON completions."""

    @property
    @abstractmethod
    def is_available(self) -> bool:
        ...

    @property
    @abstractmethod
    def model_name(self) -> str:
        ...

    @abstractmethod
    def complete_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        cache_key: Optional[str] = None,
    ) -> dict[str, Any]:
        ...


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    text = raw_text.strip()
    if text.startswith("```"):
        lines = [line for line in text.splitlines() if not line.strip().startswith("```")]
        text = "\n".join(lines).strip()
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        try:
            parsed = json.loads(text[start : end + 1])
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError as exc:
            raise AIProviderError(f"Malformed JSON from AI provider: {exc}") from exc

    raise AIProviderError("AI provider did not return a JSON object.")


class GroqAIProvider(AIProvider):
    """Optional Groq Chat Completions provider using environment-configured key & model."""

    def __init__(
        self,
        config: EngineConfig,
        cache_repo: Optional[CacheRepository] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> None:
        self._api_key = config.groq_api_key
        self._model = config.groq_model
        self._base_url = config.groq_base_url.rstrip("/")
        self._timeout = config.groq_timeout_seconds
        self._cache_repo = cache_repo
        self._transport = transport

    @property
    def is_available(self) -> bool:
        return bool(self._api_key)

    @property
    def model_name(self) -> str:
        return self._model

    def complete_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        cache_key: Optional[str] = None,
    ) -> dict[str, Any]:
        if not self._api_key:
            raise AIProviderError("GROQ_API_KEY is not configured.")

        full_cache_key = None
        if cache_key and self._cache_repo is not None:
            digest = hashlib.sha256(f"{self._model}:{cache_key}".encode("utf-8")).hexdigest()
            full_cache_key = digest
            cached = self._cache_repo.get_ai_cache(digest)
            if cached is not None:
                return cached

        endpoint = f"{self._base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self._model,
            "temperature": 0.2,
            "max_tokens": 700,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }

        try:
            with httpx.Client(timeout=self._timeout, transport=self._transport) as client:
                resp = client.post(endpoint, headers=headers, json=payload)
        except httpx.HTTPError as exc:
            raise AIProviderError(f"Groq network error: {type(exc).__name__}") from exc

        if resp.status_code == 429:
            raise AIProviderError("Groq rate limit exceeded (HTTP 429).")
        if resp.status_code >= 400:
            raise AIProviderError(f"Groq API error (HTTP {resp.status_code}).")

        try:
            body = resp.json()
            content = body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise AIProviderError("Unexpected Groq response structure.") from exc

        parsed = _extract_json_object(str(content))
        if full_cache_key and self._cache_repo is not None:
            self._cache_repo.set_ai_cache(full_cache_key, self._model, parsed)
        return parsed
