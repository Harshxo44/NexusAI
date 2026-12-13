# NexusAI

NexusAI is a local-first AI workspace with optional external-provider chat, local
knowledge lookup, PDF-grounded conversations, and an offline WordNet dictionary.
Semantic RAG, persistent application memory, tool execution, and agent workflows
remain planned work.

## Current Capabilities

NexusAI has direct OpenAI and Gemini integrations, bounded retries and fallback,
streaming and structured output, a cosmic browser chat, an offline Kaggle Q&A
provider, a WordNet-backed offline dictionary API, PDF-grounded chat, and persistent
recent conversations.

## Architecture Proposal

- **API layer:** FastAPI routes validate requests and expose health, chat, and provider
  status endpoints.
- **LLM layer:** A common async provider interface supports OpenAI and Gemini.
- **Reliability layer:** Bounded retries use exponential backoff; provider fallback is
  selected by configuration.
- **Observability layer:** Responses include provider, latency, usage, and estimated
  cost without API keys or private prompts.
- **Local knowledge:** A 49-row Kaggle Q&A sample is searched locally; uploaded PDF
  text is extracted and stored in SQLite. Configured LLMs receive relevant excerpts
  as untrusted reference material.
- **Offline dictionary:** WordNet 3.0 synsets, definitions, examples, synonyms,
  antonyms, and canonical sense ordering are imported into SQLite and served without
  an LLM call.
- **Conversation history:** Recent chats are saved in browser local storage across
  restarts. PDF text remains in the local `.nexusai` SQLite database.
- **Later phases:** Semantic embeddings, full RAG, and LangGraph orchestration remain
  future work.

```mermaid
flowchart LR
    C[Client] --> A[FastAPI]
    A --> D[Local WordNet dictionary]
    D --> S[(SQLite)]
    A --> U[Unified LLM Service]
    U --> O[OpenAI Provider]
    U --> G[Gemini Provider]
    U --> R[Retry and Fallback]
    R --> O
    R --> G
```

## Local-First Migration Plan

The existing provider routes remain available. Migration is incremental so local
tools can be tested before external-provider routing changes:

1. **Phase 1 — Offline dictionary (current):** ingest licensed WordNet data into
   SQLite and expose exact word lookup with definitions, examples, synonyms, and
   antonyms. No model or external API is required.
2. **Phase 2 — Local NLP:** normalization, POS handling, lemmatization, and
   confidence-aware spelling suggestions.
3. **Phase 3 — Semantic retrieval:** evaluate a small local embedding model and
   hybrid keyword/vector search; report model size before downloading it.
4. **Phase 4 — Intent classification and routing:** evaluate traditional ML models,
   route deterministic tasks locally, and use external LLMs only for suitable
   remaining requests.
5. **Phase 5 — Document intelligence and memory:** local extractive summaries,
   grounded retrieval, user-approved persistent memory, then optional local LLM.
6. **Phase 6 — Evaluation and operations:** benchmark actual local completion,
   quality, latency, memory, and cost before considering agent orchestration or
   deployment changes.

Dictionary lookup is currently an API capability; automatic chat routing and a
dedicated dictionary screen are intentionally deferred to later phases.

## Local Storage and API Requirements

- Local storage: application files, the Kaggle CSV, WordNet dictionary database,
  uploaded PDF text, and browser-stored chat history. Uploaded PDFs are limited to
  10 MB and 50 pages.
- API requirements: an OpenAI or Gemini key is needed only for external-provider
  modes; the dictionary endpoint works without one.
- The Local knowledge provider works without an API key for matching Kaggle Q&A and
  uploaded PDF excerpts; it does not generate new text.

## Existing Provider Capabilities Preserved

The local-first work does not remove OpenAI or Gemini support. The unified provider
service, configured fallback, streaming, structured output, usage, latency, and cost
metadata remain available for requests that use those providers.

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

To install the offline dictionary, run this once before starting the API:

```powershell
python -m backend.dictionary_ingest
```

The command downloads the checksum-verified 10.8 MB WordNet archive and imports it
to `.nexusai/nexusai.sqlite3`; see [data/README.md](./data/README.md) for its license,
schema, and measured database details.

Open `http://127.0.0.1:8000/docs`.
The chat workspace is available at `http://127.0.0.1:8000/`. It calls the local API;
provider credentials remain on the server in `.env` and are never sent to the browser.

## API

- `GET /health`
- `GET /providers`
- `GET /dictionary/{word}?limit=50`
- `POST /chat`
- `GET /documents?session_id=<uuid>`
- `POST /documents` (multipart PDF upload)
- `DELETE /documents/{document_id}?session_id=<uuid>`
- `POST /chat/structured`
- `POST /chat/stream`

Example offline lookup:

```powershell
Invoke-RestMethod -Uri http://127.0.0.1:8000/dictionary/resilient
```

The response contains every matching sense up to `limit`, with definitions,
available examples, synonyms, antonyms, and WordNet source attribution.

Example:

```powershell
$body = @{ messages = @(@{ role = "user"; content = "Explain RAG simply." }); temperature = 0.2 } | ConvertTo-Json -Depth 5
Invoke-RestMethod -Uri http://127.0.0.1:8000/chat -Method Post -ContentType application/json -Body $body
```

## Environment Variables

See `.env.example`. Provider keys must remain in `.env` and must never be committed.

## Knowledge Sources and PDF Limits

The bundled LLM Q&A sample comes from [Kaggle's LLM_QA_Synthetic_Dataset](https://www.kaggle.com/datasets/pratikdavidson/llm-qa-synthetic-dataset), published under CC0 1.0; see [data/README.md](./data/README.md). Local matching returns source answers and does not fabricate a response when nothing matches.

The offline dictionary uses Princeton WordNet 3.0. It returns exact lexical matches
and preserves WordNet sense distinctions; it does not yet correct spelling or
retrieve semantically similar words. Its complete license and source metadata are
retained locally; see [data/README.md](./data/README.md).

PDFs are text-extracted locally (maximum 10 MB and 50 pages). Scanned/image-only PDFs need OCR, which is not included. With OpenAI or Gemini selected, relevant PDF excerpts are sent to that provider with the chat request. The Local knowledge option keeps retrieval on this machine and returns matching excerpts without generation.

Chat history is stored in this browser's local storage (up to 25 recent conversations). PDF text is stored in the local `.nexusai` SQLite file. The app has no authentication; keep it bound to localhost and do not expose it publicly.

## Known Limitations

- Cost estimates use configurable public-plan assumptions and are not billing records.
- Gemini streaming requires provider support and may need an API-enabled key.
- No authorization or user isolation is implemented in the initial local prototype.

