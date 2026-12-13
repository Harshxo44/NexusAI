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

### Local Knowledge, PDF Context, and History

- Bundled the CC0 Kaggle LLM Q&A sample and added local keyword retrieval with visible
  dataset citations and an API-free Local knowledge option.
- Added PDF text upload/extraction, session-scoped SQLite storage, and cited matching
  passages. Configured LLM requests receive only relevant excerpts as untrusted data.
- Added persistent browser chat history across reloads and recent-chat switching.
- PDF constraints: 10 MB, 50 pages, text-based PDFs only; OCR is not implemented.

### Offline WordNet Dictionary

- Verified the NLTK data index entry for WordNet 3.0: 10,775,600-byte archive,
  36,353,991-byte expanded source, and SHA-256
  `cbda5ea6eef7f36a97a43d4a75f85e07fccbb4f23657d27b4ccbc93e2646ab59`.
- Imported 117,659 synsets, 206,978 lemma entries, and 7,979 antonym links into the
  ignored `.nexusai/nexusai.sqlite3` database. Definitions, examples, source/license
  metadata, lemma relationships, sense ordering, and tag counts remain local.
- Added `GET /dictionary/{word}`. The endpoint performs exact local lookup and
  returns distinct senses, definitions, examples, synonyms, antonyms, and source
  attribution without calling an LLM.
- Verified 20 representative exact lookups against the imported corpus: 20/20
  returned entries. This is a smoke-test hit rate on known words, not a general
  dictionary-accuracy benchmark.
- The importer uses only Python's standard library, verifies the downloaded
  archive checksum, and is safe to rerun. No embedding model or additional Python
  dependency was added.
- Limitations: no pronunciation, fuzzy spelling correction, semantic search, or
  automatic chat routing yet. Those remain later phases in the local-first plan.

#### Phase 1 Concepts and Interview Questions

- A WordNet synset groups lemmas that share a meaning; separate synsets preserve
  distinct meanings for polysemous words such as “bank.”
- Exact lexical lookup uses normalized indexed lemmas. Synonyms come from the
  matched synset; antonyms are explicit lexical pointers. This is a dictionary
  lookup, not a trained or generative model.
- How does a synset-based schema preserve multiple meanings without merging them?
- Why are antonyms modeled as lexical links instead of assuming they are synsets?
- How do a checksum-verified, transactional import and unique keys protect data
  integrity while allowing an import to be safely repeated?

