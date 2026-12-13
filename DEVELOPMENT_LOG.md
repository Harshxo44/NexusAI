# Development Log

## Phase 1

### Objective

Create a minimal, testable foundation for direct provider integration.

### Concepts

- A provider interface hides API differences behind one async method.
- Retries handle transient failures; fallback handles provider failure.
- Usage and latency metadata enable later cost and performance analysis.
- Structured output relies on provider JSON formatting plus local schema validation.

### Files

- `backend/main.py`, `backend/config.py`
- `llm/providers.py`, `llm/service.py`, `llm/schemas.py`
- `tests/test_llm.py`
- `README.md`, `.env.example`, `requirements.txt`

### Validation

Validated with `python -m pytest -q`: 4 tests passed.
Python source compilation also passed for `backend`, `llm`, and `tests`.

### Known Limitations

See README Phase 1 limitations.

### Local Chat UI Follow-up

Added a responsive browser chat interface backed by the local `/chat` API. Provider
choices include only providers with a configured API key. The key stays server-side
in the ignored `.env` file and is not included in browser requests. The local OpenAI
key was moved out of the tracked `.env.example` template.

### Chat UI Polish

Refined the chat workspace with a warm neutral palette, system-font UI typography,
editorial serif welcome heading, and text-first assistant messages. No remote font
service or additional frontend dependency is required.

