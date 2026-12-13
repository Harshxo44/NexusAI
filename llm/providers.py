import json
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from typing import Any

import httpx

from .schemas import ChatRequest, Usage


class ProviderError(Exception):
    pass


class BaseProvider(ABC):
    name: str
    model: str

    @abstractmethod
    async def generate(self, request: ChatRequest, json_schema: dict | None = None) -> tuple[str, Usage, str]:
        pass

    @abstractmethod
    async def stream(self, request: ChatRequest) -> AsyncIterator[str]:
        pass


class OpenAIProvider(BaseProvider):
    name = "openai"

    def __init__(self, api_key: str, model: str, base_url: str, timeout: float) -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

    def _body(self, request: ChatRequest, json_schema: dict | None = None) -> dict[str, Any]:
        body: dict[str, Any] = {
            "model": request.model or self.model,
            "messages": [message.model_dump() for message in request.messages],
            "temperature": request.temperature,
            "stream": False,
        }
        if request.max_tokens is not None:
            body["max_tokens"] = request.max_tokens
        if json_schema is not None:
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "nexusai_output", "schema": json_schema, "strict": True},
            }
        return body

    async def generate(self, request: ChatRequest, json_schema: dict | None = None) -> tuple[str, Usage, str]:
        if not self.api_key:
            raise ProviderError("OpenAI API key is not configured")
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=self._body(request, json_schema),
            )
        if response.status_code >= 400:
            raise ProviderError(f"OpenAI request failed with HTTP {response.status_code}")
        payload = response.json()
        content = payload["choices"][0]["message"]["content"]
        usage_payload = payload.get("usage") or {}
        usage = Usage(
            input_tokens=usage_payload.get("prompt_tokens", 0),
            output_tokens=usage_payload.get("completion_tokens", 0),
            total_tokens=usage_payload.get("total_tokens", 0),
        )
        return content, usage, payload["model"]

    async def stream(self, request: ChatRequest) -> AsyncIterator[str]:
        if not self.api_key:
            raise ProviderError("OpenAI API key is not configured")
        body = self._body(request)
        body["stream"] = True
        async with httpx.AsyncClient(timeout=None) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=body,
            ) as response:
                if response.status_code >= 400:
                    raise ProviderError(f"OpenAI stream failed with HTTP {response.status_code}")
                async for line in response.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    data = line[6:]
                    if data == "[DONE]":
                        break
                    payload = json.loads(data)
                    delta = payload["choices"][0].get("delta", {}).get("content")
                    if delta:
                        yield delta


class GeminiProvider(BaseProvider):
    name = "gemini"

    def __init__(self, api_key: str, model: str, base_url: str, timeout: float) -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _body(self, request: ChatRequest, json_schema: dict | None = None) -> dict[str, Any]:
        system_parts = [m.content for m in request.messages if m.role == "system"]
        contents = [
            {
                "role": "model" if message.role == "assistant" else "user",
                "parts": [{"text": message.content}],
            }
            for message in request.messages
            if message.role != "system"
        ]
        body: dict[str, Any] = {
            "contents": contents,
            "generationConfig": {
                "temperature": request.temperature,
                **({"maxOutputTokens": request.max_tokens} if request.max_tokens else {}),
            },
        }
        if system_parts:
            body["systemInstruction"] = {"parts": [{"text": "\n".join(system_parts)}]}
        if json_schema is not None:
            body["generationConfig"]["responseMimeType"] = "application/json"
            body["generationConfig"]["responseJsonSchema"] = json_schema
        return body

    async def generate(self, request: ChatRequest, json_schema: dict | None = None) -> tuple[str, Usage, str]:
        if not self.api_key:
            raise ProviderError("Gemini API key is not configured")
        model = request.model or self.model
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(
                f"{self.base_url}/models/{model}:generateContent",
                params={"key": self.api_key},
                json=self._body(request, json_schema),
            )
        if response.status_code >= 400:
            raise ProviderError(f"Gemini request failed with HTTP {response.status_code}")
        payload = response.json()
        candidates = payload.get("candidates") or []
        if not candidates:
            raise ProviderError("Gemini returned no candidates")
        content = "".join(
            part.get("text", "")
            for part in candidates[0].get("content", {}).get("parts", [])
        )
        usage_payload = payload.get("usageMetadata") or {}
        usage = Usage(
            input_tokens=usage_payload.get("promptTokenCount", 0),
            output_tokens=usage_payload.get("candidatesTokenCount", 0),
            total_tokens=usage_payload.get("totalTokenCount", 0),
        )
        return content, usage, model

    async def stream(self, request: ChatRequest) -> AsyncIterator[str]:
        if not self.api_key:
            raise ProviderError("Gemini API key is not configured")
        model = request.model or self.model
        async with httpx.AsyncClient(timeout=None) as client:
            async with client.stream(
                "POST",
                f"{self.base_url}/models/{model}:streamGenerateContent",
                params={"alt": "sse", "key": self.api_key},
                json=self._body(request),
            ) as response:
                if response.status_code >= 400:
                    raise ProviderError(f"Gemini stream failed with HTTP {response.status_code}")
                async for line in response.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    payload = json.loads(line[6:])
                    for candidate in payload.get("candidates", []):
                        for part in candidate.get("content", {}).get("parts", []):
                            if text := part.get("text"):
                                yield text
