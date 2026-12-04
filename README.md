# KisanVaani

Multilingual voice assistant for farmers. The supplied KrishiSathi data is fictional. Dataset and evaluation calculations use `2026-12-01T21:30:00+05:30`.

## Frontend scaffold

From `frontend/`, run `npm ci` and then `npm run dev`. Open `http://localhost:3000`.

## PostgreSQL foundation

With Docker and Python 3.11 or newer installed, run these commands from the project root in PowerShell.

```powershell
docker compose up -d --wait postgres
python -m pip install -r backend/requirements.txt
$env:DATABASE_URL = 'postgresql+psycopg://kisanvaani_owner:local-demo-only@localhost:5432/kisanvaani'
python -m scripts.initialize_db
python -m scripts.validate_data
python -m scripts.ingest_csv
```

The owner URL is for schema setup and ingestion. The eventual API must connect as a separate role that is subject to row-level security. The local PostgreSQL example binds to loopback.

The importer reads the original UTF-8 CSVs, converts values using reflected PostgreSQL types, and emits a JSON summary. Repeating an import counts matching records as duplicates. A reused key with different values is reported as a conflict. Source rows with recoverable errors are reported with their line numbers and produce a nonzero exit status.

## Design and milestones

PostgreSQL is the source for structured facts. Qdrant indexes evidence from versioned documents. The first application slice is a cited Hindi market or order answer. This workspace uses the email schedule and the 54 supplied evaluation questions as the baseline.

## Knowledge ingestion and retrieval

Install Python 3.11+ and Tesseract with the English language pack. The Python dependencies for this milestone are separate from the database dependencies. Start Qdrant, index the pack, and inspect a cited search result.

```powershell
python -m pip install -r backend/requirements-rag.txt
docker compose up -d qdrant
python -m scripts.ingest_documents
python -m scripts.query_knowledge "What is the current drip subsidy policy?" --domain schemes
```

- The default embedding provider runs the quantized multilingual E5-small checkpoint locally on CPU. Its 384-dimensional cosine embeddings support retrieval across the target languages, and ingestion and queries use the model's separate passage and query prefixes. The first run downloads the model weights and tokenizer. Set `RAG_EMBEDDING_DIR` for an existing local copy with `tokenizer.json` and `onnx/model_quantized.onnx`, or configure a compatible model and revision with `RAG_EMBEDDING_MODEL`, `RAG_EMBEDDING_REVISION` and `RAG_EMBEDDING_FILE`. [E5 model card](https://huggingface.co/intfloat/multilingual-e5-small) · [ONNX weights](https://huggingface.co/Xenova/multilingual-e5-small/tree/main/onnx)
- For an explicitly configured remote embedding provider, set `RAG_EMBEDDING_PROVIDER=http`, `RAG_EMBEDDING_ENDPOINT` to its full embeddings endpoint, `RAG_EMBEDDING_MODEL`, `RAG_EMBEDDING_DIMENSION` and, if required, `RAG_EMBEDDING_API_KEY`. This sends the supplied passages and queries to that provider. Keep credentials in your local environment or ignored `.env` and load them into the command's process environment. Re-index after changing embeddings. Use a new collection when the vector dimension changes.
- `QDRANT_URL` defaults to `http://127.0.0.1:6333`. A managed service can use `QDRANT_API_KEY`. `QDRANT_LOCAL_PATH` selects persistent embedded Qdrant for a single local process. The collection is dedicated to this knowledge pack. Run one ingestion process at a time. Re-ingestion retains unchanged chunks and removes stale points after replacement.
- The manifest provides document versions, domains, languages and effective dates. The normal search uses the fixed evaluation date and excludes superseded material. Use `--audit --doc-id KB-SCH-DRIP-2025` for an archival lookup. The 2025 circular is processed with Tesseract and cited separately from the current 2026 circular. DOCX and Markdown citations use section titles and leave page numbers empty.
- Search supports `--domain`, `--state`, `--crop`, `--source-language`, and `--doc-id`. Use the domain and crop filters when the caller knows them. In testing, an unfiltered turmeric query could match other crop guides. A missing crop match yields insufficient evidence. Similarity scores are heuristic and do not establish that a passage answers every part of a question. Use structured data for numeric claims.
- Configure chunk size and overlap via `RAG_CHUNK_SIZE` and `RAG_CHUNK_OVERLAP` or command flags (defaults 700 and 100 characters). Configure `RAG_SCORE_THRESHOLD` or use `--threshold` (default 0.80). The CLI returns excerpts, citations, scores, and an evidence status.

For Windows without a native Tesseract executable, the OCR adapter also supports Tesseract.js. Set `TESSERACT_JS_MODULE` to the installed Node module directory and `TESSERACT_JS_LANG_PATH` to a directory containing uncompressed Tesseract language data. The local verification used English `eng.traineddata` and set `TESSERACT_JS_CACHE_PATH` to that writable directory. To use the native adapter with a custom installation path, set `TESSERACT_CMD`.

Run the integration tests with the same model, OCR and Qdrant configuration.

```powershell
$env:RUN_RAG_TESTS = '1'
python -m unittest discover -s tests/rag -v
```

See [the implementation checklist](IMPLEMENTATION_PLAN.md) for incomplete phases.
