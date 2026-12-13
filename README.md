# NexusAI

**A local-first AI workspace for chat, PDF-grounded answers, and offline knowledge.**

NexusAI is a Python/FastAPI application with a browser chat interface. Use the
Local knowledge provider without model credentials, or configure OpenAI or Gemini
for generated answers grounded in relevant local sources.

## Features

- **Chat providers:** OpenAI and Gemini adapters with configurable model names,
  timeout, retries, and optional fallback.
- **Local knowledge:** Keyword-based lookup over a bundled Kaggle LLM Q&A sample.
- **PDFs:** Upload and store text PDFs locally, retrieve matching passages with
  filename/page citations, or request a lightweight extractive summary in Local
  knowledge mode.
- **Offline dictionary:** Optional WordNet 3.0 API with definitions, examples,
  synonyms, and antonyms.
- **Browser workspace:** Responsive chat UI, local browser chat history, provider
  selection, PDF attachment management, and response source/usage metadata.
- **Structured output:** JSON-schema constrained chat endpoint for configured
  providers.

### Implemented vs. not implemented

The PDF and dataset search uses local keyword matching. **Vector embeddings and
semantic vector search are not implemented.** External model requests can receive
retrieved PDF passages as context; Local knowledge returns retrieved text or an
extractive summary and does not generate new text.

Chat history is persisted in browser local storage and PDF text in local SQLite.
There is no separate semantic memory or memory-extraction feature. Autonomous
agents, planning workflows, and model tool/function calling are not implemented.
Scanned-PDF OCR and production deployment configuration are not included.

## Quick start (Windows PowerShell)

Requires Python 3.11 or newer.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` to add an OpenAI or Gemini API key if you want to use an external
provider. To use the Local knowledge provider, no API key is required.

Start the app from the repository root:

```powershell
python -m uvicorn backend.main:app --reload
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000/) for the workspace or
[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) for the API docs.

### Optional: install the offline dictionary

Run once to download and checksum-verify the WordNet archive and import it into
the local database:

```powershell
python -m backend.dictionary_ingest
```

WordNet licensing and source details are in [data/README.md](data/README.md) and
[data/WORDNET_LICENSE.txt](data/WORDNET_LICENSE.txt).

## Configuration

The application reads configuration from environment variables and `.env`.
Available settings are listed in [.env.example](.env.example).

| Setting | Purpose |
|---|---|
| `OPENAI_API_KEY` | Enables the OpenAI provider |
| `OPENAI_MODEL` | OpenAI model name |
| `GEMINI_API_KEY` | Enables the Gemini provider |
| `GEMINI_MODEL` | Gemini model name |
| `LLM_PRIMARY_PROVIDER` | Default external provider |
| `LLM_FALLBACK_PROVIDER` | Optional fallback provider |
| `LLM_TIMEOUT_SECONDS` | Provider request timeout |
| `LLM_MAX_RETRIES` | Retry count before fallback/failure |

Never commit `.env` or expose API keys in the browser. The UI calls this local
backend; provider credentials stay server-side.

## API overview

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/health` | Application health |
| `GET` | `/providers` | Configured providers |
| `POST` | `/chat` | Chat with an optional provider, session, and PDF context |
| `POST` | `/chat/structured` | Structured JSON response |
| `POST` | `/chat/stream` | Stream provider output |
| `GET` | `/dictionary/{word}` | WordNet lookup |
| `GET` | `/documents?session_id=<uuid>` | List PDFs for a chat |
| `POST` | `/documents` | Upload a PDF as multipart form data |
| `DELETE` | `/documents/{document_id}?session_id=<uuid>` | Remove a chat PDF |

## PDF limits and storage

- Maximum upload size: **10 MB**
- Maximum pages: **50**
- Text extraction is capped at **120,000 characters** per PDF.
- PDFs must contain selectable text. Scanned or image-only PDFs need OCR, which
  is not supported.
- PDF text is stored in `.nexusai/nexusai.sqlite3`; browser chat history is stored
  in that browser's local storage (up to 25 recent chats).
- Documents are scoped to a chat session. The initial prototype does not provide
  user authentication or multi-user authorization.

## Tests

Run the full automated suite from the repository root:

```powershell
python -m pytest -q
```

The suite covers API/UI health, provider request formatting and cost estimates,
dictionary behavior, document upload and retrieval, session isolation, and local
PDF summary behavior. The current temporary validation results are recorded in
[TEMP_VALIDATION_REPORT.md](TEMP_VALIDATION_REPORT.md).

## Project layout

```text
backend/     FastAPI routes, local knowledge, SQLite storage, dictionary
data/        Bundled Q&A sample and data/license information
frontend/    Browser UI, styles, and NexusAI logo/favicon
llm/         Provider adapters, request schemas, and service
tests/       Pytest suite
```

## License and data

The bundled Kaggle LLM Q&A dataset is distributed under CC0 1.0; source and
attribution details are in [data/README.md](data/README.md). WordNet is separately
licensed; see [data/WORDNET_LICENSE.txt](data/WORDNET_LICENSE.txt).

## Security note

This prototype has no authentication. Keep the server bound to localhost and do
not expose it directly to the public internet.
