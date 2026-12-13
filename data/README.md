# Kaggle LLM Q&A sample

`llm_qa_synthetic_dataset.csv` is the 49-row public Q&A dataset by
`pratikdavidson`, downloaded from Kaggle and included under its CC0 1.0 Public
Domain dedication.

- Dataset: https://www.kaggle.com/datasets/pratikdavidson/llm-qa-synthetic-dataset
- License: CC0 1.0

NexusAI uses lexical matching over the Question and Answer columns for its local
knowledge provider and as optional reference context for configured LLM providers.

## Offline dictionary: Princeton WordNet 3.0

The offline dictionary is built from the English WordNet 3.0 corpus distributed
through the NLTK data index. The verified archive is 10,775,600 bytes (about
10.3 MiB), expands to 36,353,991 bytes (about 34.7 MiB), and has SHA-256
`cbda5ea6eef7f36a97a43d4a75f85e07fccbb4f23657d27b4ccbc93e2646ab59`.
The generated SQLite dictionary is stored locally in `.nexusai/nexusai.sqlite3`;
the downloaded archive stays in `.nexusai/datasets/wordnet.zip` and is not committed.
The imported application database measured 41,861,120 bytes (about 39.9 MiB) in
this workspace. The retained archive plus database therefore use about 50.2 MiB;
the 36.4 MB expanded archive is read directly and is not separately extracted.

The four lexical data files contain synset offsets, parts of speech, lemmas,
definitions, examples in glosses, and lexical pointers. `index.sense` supplies
canonical sense order and frequency-tag counts. Antonyms are derived from WordNet's
lexical antonym pointers. Pronunciation is not included.

The NLTK data index records WordNet's royalty-free permission license with notice
requirements. The importer verifies the archive SHA-256 and stores the complete
license text in the local database. A copy is also included in
[WORDNET_LICENSE.txt](./WORDNET_LICENSE.txt).
The importer uses Python's standard library and does not require the NLTK package
at runtime.

- Corpus distribution: https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/corpora/wordnet.zip
- NLTK package index: https://github.com/nltk/nltk_data/blob/gh-pages/index.xml
- WordNet documentation: https://www.nltk.org/howto/wordnet.html
- Princeton WordNet site and license: https://wordnet.princeton.edu/

This release is a lexical reference, not a modern usage-frequency benchmark.
It has no pronunciation fields, and exact lookup does not perform spelling
correction or semantic matching.
