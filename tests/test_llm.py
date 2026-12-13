import pytest
from fastapi.testclient import TestClient

from backend.config import Settings
from backend.main import app
from llm.providers import OpenAIProvider
from llm.schemas import ChatRequest, Message
from llm.service import LLMService


def test_health_endpoint():
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_chat_ui_is_served():
    client = TestClient(app)
    response = client.get("/")
    assert response.status_code == 200
    assert "NexusAI" in response.text


def test_chat_ui_assets_are_served():
    client = TestClient(app)
    response = client.get("/static/app.js")
    assert response.status_code == 200
    assert "JSON.stringify" in response.text


def test_openai_request_shape():
    provider = OpenAIProvider("test-key", "test-model", "https://example.com/v1", 30)
    request = ChatRequest(messages=[Message(role="user", content="Hello")], temperature=0.3)
    body = provider._body(request)
    assert body["model"] == "test-model"
    assert body["messages"][0]["content"] == "Hello"
    assert body["temperature"] == 0.3


def test_structured_request_schema():
    provider = OpenAIProvider("test-key", "test-model", "https://example.com/v1", 30)
    request = ChatRequest(messages=[Message(role="user", content="Return JSON")])
    schema = {"type": "object", "properties": {"answer": {"type": "string"}}}
    body = provider._body(request, schema)
    assert body["response_format"]["json_schema"]["schema"] == schema


def test_cost_estimation():
    settings = Settings(openai_api_key="", gemini_api_key="")
    service = LLMService(settings)
    cost = service.estimate_cost("openai", __import__("llm.schemas", fromlist=["Usage"]).Usage(
        input_tokens=1000,
        output_tokens=500,
        total_tokens=1500,
    ))
    assert cost == 0.00045


def test_only_configured_providers_are_available():
    settings = Settings(
        openai_api_key="configured-for-test",
        gemini_api_key="",
    )
    service = LLMService(settings)
    assert service.provider_names() == ["openai"]
