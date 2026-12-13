import asyncio
import time

from backend.config import Settings
from .providers import BaseProvider, GeminiProvider, OpenAIProvider, ProviderError
from .schemas import ChatRequest, ChatResponse, Usage


class LLMService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.providers: dict[str, BaseProvider] = {
            "openai": OpenAIProvider(
                settings.openai_api_key,
                settings.openai_model,
                settings.openai_base_url,
                settings.llm_timeout_seconds,
            ),
            "gemini": GeminiProvider(
                settings.gemini_api_key,
                settings.gemini_model,
                settings.gemini_base_url,
                settings.llm_timeout_seconds,
            ),
        }

    def provider_names(self) -> list[str]:
        return [
            name
            for name, provider in self.providers.items()
            if bool(getattr(provider, "api_key", ""))
        ]

    def estimate_cost(self, provider: str, usage: Usage) -> float:
        rates = {
            "openai": (0.00000015, 0.00000060),
            "gemini": (0.00000010, 0.00000040),
        }
        input_rate, output_rate = rates.get(provider, (0.0, 0.0))
        return round(usage.input_tokens * input_rate + usage.output_tokens * output_rate, 8)

    async def chat(self, request: ChatRequest, json_schema: dict | None = None) -> ChatResponse:
        requested = request.provider or self.settings.llm_primary_provider
        provider_names = [requested]
        if self.settings.llm_fallback_provider:
            provider_names.append(self.settings.llm_fallback_provider)
        provider_names = list(dict.fromkeys(provider_names))

        errors: list[str] = []
        started = time.perf_counter()
        for provider_name in provider_names:
            provider = self.providers.get(provider_name)
            if provider is None:
                errors.append(f"{provider_name}: unknown provider")
                continue
            for attempt in range(self.settings.llm_max_retries + 1):
                try:
                    content, usage, model = await provider.generate(request, json_schema)
                    latency_ms = round((time.perf_counter() - started) * 1000)
                    return ChatResponse(
                        content=content,
                        provider=provider_name,
                        model=model,
                        usage=usage,
                        latency_ms=latency_ms,
                        estimated_cost_usd=self.estimate_cost(provider_name, usage),
                    )
                except (ProviderError, asyncio.TimeoutError, TimeoutError) as exc:
                    errors.append(f"{provider_name} attempt {attempt + 1}: {exc}")
                    if attempt < self.settings.llm_max_retries:
                        await asyncio.sleep(2 ** attempt)
        raise ProviderError("All configured providers failed. " + " | ".join(errors))

