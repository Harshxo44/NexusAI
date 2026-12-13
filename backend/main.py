import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from backend.config import get_settings
from llm.providers import ProviderError
from llm.schemas import ChatRequest, ChatResponse, StructuredChatRequest
from llm.service import LLMService

settings = get_settings()
llm = LLMService(settings)

app = FastAPI(title=settings.app_name, version="0.1.0")
frontend_path = Path(__file__).resolve().parent.parent / "frontend"
app.mount("/static", StaticFiles(directory=frontend_path), name="static")


@app.get("/", include_in_schema=False)
async def home() -> FileResponse:
    return FileResponse(frontend_path / "index.html")


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "environment": settings.app_env}


@app.get("/providers")
async def providers() -> dict:
    return {
        "available": llm.provider_names(),
        "primary": settings.llm_primary_provider,
        "fallback": settings.llm_fallback_provider,
    }


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    try:
        return await llm.chat(request)
    except ProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/chat/structured")
async def structured_chat(request: StructuredChatRequest) -> dict:
    chat_request = ChatRequest(
        messages=request.messages,
        provider=request.provider,
        model=request.model,
        temperature=request.temperature,
        max_tokens=request.max_tokens,
    )
    try:
        result = await llm.chat(chat_request, request.json_schema)
        parsed = json.loads(result.content)
        if not isinstance(parsed, dict):
            raise HTTPException(status_code=502, detail="Provider returned non-object JSON")
        return {
            "data": parsed,
            "metadata": {
                "provider": result.provider,
                "model": result.model,
                "usage": result.usage.model_dump(),
                "latency_ms": result.latency_ms,
                "estimated_cost_usd": result.estimated_cost_usd,
            },
        }
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=502, detail="Provider returned invalid JSON") from exc
    except ValidationError as exc:
        raise HTTPException(status_code=502, detail=f"Invalid structured response: {exc}") from exc
    except ProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/chat/stream")
async def chat_stream(request: ChatRequest) -> StreamingResponse:
    provider_name = request.provider or settings.llm_primary_provider
    provider = llm.providers.get(provider_name)
    if provider is None:
        raise HTTPException(status_code=400, detail=f"Unknown provider: {provider_name}")

    async def event_stream():
        try:
            async for delta in provider.stream(request):
                yield f"data: {json.dumps({'delta': delta})}\n\n"
        except ProviderError as exc:
            yield f"data: {json.dumps({'error': str(exc)})}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")

