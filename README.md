# NexusAI

NexusAI is a production-oriented, modular personal AI workspace for grounded chat,
RAG, persistent memory, tool execution, and bounded agent workflows.

## Phase 1 Status

Phase 1 provides direct LLM integration with a provider interface, OpenAI and Gemini
implementations, fallback and retry behavior, usage/cost metadata, streaming,
structured JSON output, FastAPI endpoints, and a local browser chat workspace.

## Architecture Proposal

- **API layer:** FastAPI routes validate requests and expose health, chat, and provider
  status endpoints.
- **LLM layer:** A common async provider interface supports OpenAI and Gemini.
- **Reliability layer:** Bounded retries use exponential backoff; provider fallback is
  selected by configuration.
- **Observability layer:** Responses include provider, latency, usage, and estimated
  cost without API keys or private prompts.
- **Later phases:** SQLAlchemy and SQLite will persist conversations and memory;
  ChromaDB will support RAG; LangGraph will coordinate agent state.

```mermaid
flowchart LR
    C[Client] --> A[FastAPI]
    A --> U[Unified LLM Service]
    U --> O[OpenAI Provider]
    U --> G[Gemini Provider]
    U --> R[Retry and Fallback]
    R --> O
    R --> G
```

## Local Storage and API Requirements

- Initial local storage: less than 100 MB for the application and virtual environment.
- SQLite and RAG indexes are planned for later phases.
- API requirements: an OpenAI or Gemini API key.
- No large local model is required.

## Development Milestones

1. Phase 1: project setup and direct LLM integration — current
2. Phase 2: conversations and structured outputs
3. Phase 3: ingestion and basic RAG
4. Phase 4: hybrid retrieval and reranking
5. Phase 5: persistent memory
6. Phase 6: tool calling and single-agent execution
7. Phase 7: LangGraph orchestration
8. Phase 8: specialized agents
9. Phase 9: FastAPI and frontend
10. Phase 10: evaluation and security
11. Phase 11: Docker and CI/CD

## Installation

```powershell
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set at least one provider key in `.env`.

```powershell
python -m uvicorn backend.main:app --reload
```

Open `http://127.0.0.1:8000/docs`.
The chat workspace is available at `http://127.0.0.1:8000/`. It calls the local API;
provider credentials remain on the server in `.env` and are never sent to the browser.

## API

- `GET /health`
- `GET /providers`
- `POST /chat`
- `POST /chat/structured`
- `POST /chat/stream`

Example:

```powershell
$body = @{ messages = @(@{ role = "user"; content = "Explain RAG simply." }); temperature = 0.2 } | ConvertTo-Json -Depth 5
Invoke-RestMethod -Uri http://127.0.0.1:8000/chat -Method Post -ContentType application/json -Body $body
```

## Environment Variables

See `.env.example`. Provider keys must remain in `.env` and must never be committed.

## Known Phase 1 Limitations

- Cost estimates use configurable public-plan assumptions and are not billing records.
- Gemini streaming requires provider support and may need an API-enabled key.
- Conversation persistence is not implemented until Phase 2.
- No authorization or user isolation is implemented in the initial local prototype.

