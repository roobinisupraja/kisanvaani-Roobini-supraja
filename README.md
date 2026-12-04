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

PostgreSQL is the source for structured facts. A separate vector index will support evidence retrieval from versioned documents. The first application slice is a cited Hindi market or order answer. This workspace uses the email schedule and the 54 supplied evaluation questions as the baseline.

See [the implementation checklist](IMPLEMENTATION_PLAN.md) for incomplete phases.
