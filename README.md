# KisanVaani

## Project Overview

KisanVaani is a multilingual AI-powered voice assistant for farmers. It brings spoken and typed questions, crop photos, cited agricultural references, and cooperative expert review into one browser workspace. This hackathon implementation uses the fictional KrishiSathi dataset and a fixed evaluation clock of `2026-12-01T21:30:00+05:30`.

For the hackathon walkthrough, use the [demo checklist](DEMO_CHECKLIST.md), [demo script](DEMO_SCRIPT.md) and [synthetic account guide](DEMO_DATA.md). Start with the guest dashboard, then open Support or Profile to demonstrate cooperative sign-in with a short-lived synthetic account token.

## Key Features

- **Multilingual questions and answers.** Ask in Hindi, Tamil or English. The application also supports Marathi, Telugu and basic Romanized or mixed Hindi. Auto uses the current question or transcript, and users can select an answer language. A Hindi-language question arriving with an English override still uses the existing Hindi response path. Photo follow-ups inherit the earlier response language unless the user supplies a different one.
- **Voice interaction.** Record with a live microphone waveform, press Stop to submit, or upload a PCM WAV. Sarvam transcribes the audio and can synthesize the final response for playback. Longer recordings are split into ordered requests at the backend.
- **Crop Photo Advisory.** Upload a JPEG or PNG, check its quality, and use Gemini to extract visible symptoms. The advisory compares signs with reviewed guide sections, suggests inspection steps, and asks crop-specific follow-up questions when relevant. Follow-up answers reuse the saved observations.
- **Retrieval and reasoning.** Qdrant supplies versioned knowledge references. A LangGraph workflow routes questions to specialist agents that use those references, PostgreSQL records and the bundled feeds. The response includes eligible citations and safety decisions.
- **Expert review.** Signed-in farmers can receive cooperative tickets for qualifying escalations. Guest users can use the public tools and receive guidance to seek review.

## Architecture

1. The **Next.js frontend** sends requests to same-origin `/api` routes. Next.js proxies them to the FastAPI origin configured by `KISANVAANI_API_ORIGIN`. Provider credentials stay on the backend.
2. The **FastAPI gateway** handles public and authenticated routes, validates uploads and sessions, and passes questions to the LangGraph orchestrator. Sarvam turns submitted audio into text. Gemini receives a re-encoded JPEG and returns structured visual observations.
3. **LangGraph** resolves language, intent and access scope, dispatches specialist agents, and applies a separate safety gate before generating a localized response. Agents read structured records or retrieve relevant document passages. Answer text is composed from application templates.
4. **PostgreSQL** stores structured cooperative data, authenticated crop photos, analysis history and expert tickets. Access to private records is scoped using transaction-local role and identity settings. Guest photo history and write limits are held in the API process.
5. **Qdrant** stores embeddings and citation metadata for the knowledge pack. The backend applies document scope and relevance filters, then checks evidence against the manifest. Sarvam can synthesize the final approved or safely escalated text for playback.

See [DESIGN.md](DESIGN.md) for the broader system design.

## Technology Stack

| Layer | Technologies in the repository |
| --- | --- |
| Frontend | Next.js, React, TypeScript, CSS Modules, Web Audio API and AudioWorklet |
| API and orchestration | Python, FastAPI, Uvicorn, Pydantic, LangGraph, PyJWT |
| Data and retrieval | PostgreSQL, SQLAlchemy, psycopg, Qdrant, multilingual E5, ONNX Runtime |
| Documents and media | PyMuPDF, python-docx, Tesseract OCR, Pillow, NumPy |
| AI providers | Sarvam AI STT/TTS, Google Gemini vision through HTTPX |
| Testing and deployment | Python unittest, Playwright, Docker Compose, GitHub Actions, Terraform |

## Project Structure

```text
backend/
  agents/          Specialist agents and crop-photo sign matching
  auth/            JWT validation and browser session support
  database/        PostgreSQL schema, access roles and scoped queries
  expert_handoff/  Ticket assignment, review and responses
  feeds/           Bundled synthetic feed adapters
  gateway/         FastAPI entry point and public/authenticated routes
  images/          Upload validation, vision, and photo analysis history
  orchestrator/    LangGraph workflow, intent routing and response rendering
  rag/             Document loading, embedding, indexing and retrieval
  safety/          Evidence, privacy and advisory checks
  shared/          Shared configuration such as the evaluation clock
  voice/           WAV validation and Sarvam speech adapters
frontend/
  app/             Next.js routes and workspace styles
  components/      Assistant, recording, evidence and session UI
  lib/             API client, localization and shared types
  public/          Browser assets and PCM capture worklet
  tests/           Playwright browser regressions
data/              Bundled kisanvaani-data-pack
scripts/           Setup, data import, indexing, demo and evaluation commands
tests/             Backend assistant, image, voice, RAG, handoff and integration tests
infrastructure/    Docker deployment overlay and Terraform reference
.github/workflows/ CI definitions
```

With the backend dependencies installed and the synthetic PostgreSQL and Qdrant data initialized, run `python -m scripts.evaluate_application .venv/evaluation-local.json` from the repository root with the same server environment variables. Create the ignored output directory if needed. The runner uses synthetic audio and mocked voice responses. The clear leaf uses your configured vision provider. Set `IMAGE_VISION_PROVIDER=disabled` for a local run without a paid vision request. The report contains synthetic private responses and should stay off Git.

## Docker Compose quick start

Install Docker Engine or Docker Desktop with Compose v2. From the repository root, copy `.env.example` to `.env`. Replace `POSTGRES_PASSWORD` and `APP_DB_PASSWORD` with two distinct random passwords of at least 16 characters, and set a random `JWT_SECRET_KEY` of at least 32 bytes. Provider keys are optional. If you use a native database alongside Compose, the native `DATABASE_URL` field is separate from the container passwords.

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
# Edit .env, then build and start the stack.
docker compose up --build --wait --wait-timeout 360
```

Open the frontend at `http://127.0.0.1:3000` and the API docs at `http://127.0.0.1:8000/docs`. The farmer dashboard and its public tools open without signing in. Cooperative sign-in is available through Expert support or Profile.

PostgreSQL and Qdrant are on an internal network. A one-shot initialization container applies the migrations, imports the supplied CSVs, creates the restricted application database login and indexes the documents. The API starts after setup succeeds, and the frontend waits for API readiness. Only the setup container receives the database owner password. PostgreSQL, Qdrant and model-cache data use named volumes. The first RAG run downloads public embedding model weights. Set `ASSISTANT_RAG_ENABLED=0` for a text-only offline demo after the images are available. Document-dependent questions will escalate in that mode.

```powershell
docker compose config --quiet
docker compose build backend frontend
docker compose ps
docker compose logs --tail 80 init backend frontend
curl.exe -fsS http://127.0.0.1:8000/healthz
curl.exe -fsS http://127.0.0.1:8000/readyz
curl.exe -fsS http://127.0.0.1:8000/api/status
docker compose exec postgres pg_isready -U kisanvaani_owner -d kisanvaani
docker compose run --rm init
docker compose down
```

`/healthz` checks the running API process. `/readyz` also checks the database migrations and the Qdrant collection when RAG is enabled. Use the setup logs to identify a failed migration, import or document indexing step. A successful repeat import retains existing records and counts exact matches as duplicates. `docker compose down` preserves data. Use `docker compose down -v` only to intentionally erase this project's database, Qdrant and model cache. Keep the initial PostgreSQL owner credentials for an existing volume. Editing `.env` alone does not rotate the PostgreSQL owner password. After a runtime password change, rerun `init` and recreate the backend.

For a PostgreSQL backup with the default database name and owner, run `docker compose exec postgres pg_dump -U kisanvaani_owner -Fc -f /tmp/kisanvaani.dump kisanvaani` and `docker compose cp postgres:/tmp/kisanvaani.dump ./kisanvaani.dump`. Store the dump in encrypted storage. It includes uploaded photos and tickets. To test restoration, use a separate database and create its roles before restoring.

## Setup and Installation

For native Windows development, install Python 3.12, Node.js 24 with npm, and PostgreSQL. These Python and Node versions match CI. For RAG, start Qdrant or provide a reachable Qdrant endpoint. Install Tesseract with English language data to ingest the bundled scanned documents.

From the repository root, run the following in PowerShell. If the Windows Python launcher is unavailable, use your installed Python 3.12 executable to create the virtual environment.

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
py -3.12 -m venv backend/.venv
$Python = (Resolve-Path .\backend\.venv\Scripts\python.exe).Path
& $Python -m pip install -r backend/requirements-assistant.txt
Push-Location frontend
npm ci
Pop-Location
```

Create the PostgreSQL database using your local PostgreSQL administration tools. Edit the ignored root `.env` with the owner connection URL, a persistent random JWT secret of at least 32 UTF-8 bytes, and the settings for any enabled providers. Use a separate login granted the assistant role for deployed API processes.

Standalone setup and ingestion scripts read their process environment. This PowerShell helper loads the root `.env` for each command while preserving any existing process overrides. Run it from the repository root.

```powershell
function Invoke-KisanModule {
    param([string]$Module)
    @'
import runpy
import sys
from dotenv import load_dotenv

load_dotenv(".env", override=False, interpolate=False, encoding="utf-8-sig")
runpy.run_module(sys.argv.pop(1), run_name="__main__", alter_sys=True)
'@ | & $Python - $Module @args
}

Invoke-KisanModule scripts.initialize_db
Invoke-KisanModule scripts.validate_data
Invoke-KisanModule scripts.ingest_csv
Invoke-KisanModule scripts.initialize_assistant
Invoke-KisanModule scripts.initialize_handoff
Invoke-KisanModule scripts.initialize_images
```

The importer reads the original UTF-8 CSVs, converts values using reflected PostgreSQL types, and emits a JSON summary. Repeating an import counts matching records as duplicates. A reused key with different values is reported as a conflict. Source rows with recoverable errors are reported with their line numbers and produce a nonzero exit status.

## Environment Variables

See [`.env.example`](.env.example) for placeholders and defaults. Keep provider keys, database credentials and the JWT secret server-side. The gateway loads the root `.env` at startup, and process variables take precedence. Next.js reads its API origin from the environment in which it is started or built.

| Group | Variables and purpose |
| --- | --- |
| PostgreSQL | `DATABASE_URL` for setup and ingestion. `ASSISTANT_DATABASE_URL` for the restricted runtime login. Compose uses `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `APP_DB_PASSWORD`. |
| Authentication | `JWT_SECRET_KEY` is a persistent signing secret of at least 32 UTF-8 bytes. |
| Frontend and Compose | `KISANVAANI_API_ORIGIN` is the backend URL for Next.js. Compose accepts `FRONTEND_PORT`, `BACKEND_PORT`, `BACKEND_IMAGE`, and `FRONTEND_IMAGE`. |
| Qdrant and evidence | `QDRANT_URL`, `QDRANT_COLLECTION`, `QDRANT_API_KEY`, `ASSISTANT_RAG_ENABLED`, `ASSISTANT_MIN_CONFIDENCE`, `RAG_SCORE_THRESHOLD`, `RAG_CHUNK_SIZE`, `RAG_CHUNK_OVERLAP`. |
| Embeddings and OCR | `RAG_EMBEDDING_PROVIDER` selects the local or HTTP embedder. `RAG_EMBEDDING_DIR` points to local model files. `TESSERACT_CMD` can specify the native OCR executable. Additional documented settings appear below. |
| Sarvam voice | `SARVAM_API_KEY`, `VOICE_STT_PROVIDER`, `VOICE_TTS_PROVIDER`, `SARVAM_STT_MODEL`, `SARVAM_STT_MODE`, `SARVAM_TTS_MODEL`, `SARVAM_TTS_SPEAKER`, `VOICE_LANGUAGES`, and the limits listed under [Voice API](#voice-api). |
| Gemini and image checks | `GEMINI_API_KEY`, `IMAGE_VISION_PROVIDER`, `IMAGE_VISION_MODEL`, `IMAGE_MAX_UPLOAD_BYTES`, `IMAGE_MAX_PIXELS`, `IMAGE_MIN_SIDE`, `IMAGE_MIN_VISION_CONFIDENCE`. |

## Running the Application

For native local testing, run the backend on **8010** and set the frontend API origin to the same address. This is separate from Docker Compose, which publishes port 8000 by default.

**Backend PowerShell terminal**, from the repository root after setup and, if enabled, knowledge ingestion:

```powershell
& .\backend\.venv\Scripts\python.exe -m uvicorn backend.gateway.main:app --host 127.0.0.1 --port 8010
```

**Frontend PowerShell terminal**, from the repository root:

```powershell
Set-Location frontend
$env:KISANVAANI_API_ORIGIN = 'http://127.0.0.1:8010'
npm run dev
```

Open the app at `http://localhost:3000`, OpenAPI docs at `http://127.0.0.1:8010/docs`, or check the API with `Invoke-RestMethod http://127.0.0.1:8010/healthz`. Set the same API origin before `npm run build` if running a local production build. Restart Next.js after changing the origin.

## Knowledge Base and RAG

From the repository root, start or connect to Qdrant, then run these commands using the PowerShell helper from Setup.

```powershell
Invoke-KisanModule scripts.ingest_documents
Invoke-KisanModule scripts.query_knowledge "What is the current drip subsidy policy?" --domain schemes
```

Ingestion reads the knowledge manifest, extracts PDF, DOCX and Markdown sections, and performs OCR on designated scanned PDFs. It chunks section text, embeds each passage and upserts vectors with citation metadata into Qdrant. Retrieval embeds the question with the same model, applies scope and effective-date filters, and returns qualifying passages with source identifiers. The assistant checks this evidence before displaying citations.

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

## Multi-agent assistant API

The assistant uses a LangGraph state machine. Routing detects intent, language and target scope. Specialist agents read typed PostgreSQL queries, the bundled feeds, or current Qdrant documents. An independent safety node validates sources, evidence confidence and private ownership before response rendering.

| Agent | Evidence and scope |
| --- | --- |
| Market | Mandi prices, comparisons and cooperative procurement; stale-feed records are identified as historical |
| Supply chain | Scoped orders and bookings, depot inventory and cold storage availability |
| Finance | Scoped loans, ledger and insurance claims; decisions requiring advice go to the cooperative |
| Weather | Fixed-clock district forecasts with source timestamp and TTL checks |
| Inputs | Chemical aliases, crop limits, dose units, harvest intervals, seasonal limits and rain risk |
| Crop health | Crop-filtered current documents with section and page citations; symptoms require confirmation before treatment |
| Schemes | Current eligibility documents and scoped subsidy applications |

The onion question combines market and storage facts. Order payment questions resolve the order first and then query the ledger by that order reference. Unavailable data or conflicting evidence results in escalation or clarification. Numeric facts come from structured records or mock feeds. Scheme documents provide qualitative rules and citations. The assistant leaves individualized eligibility unresolved when title, lease or subsidy history is missing.

The text router uses deterministic language and keyword matching in English, Hindi, Marathi, Telugu and Tamil, with basic Romanized Hindi support. Multilingual E5 embeddings handle semantic document retrieval. The assistant uses fixed response templates for grounded facts and safety outcomes. Spray requests cannot yield a positive application recommendation. The weather check can flag rain risk, but the supplied forecast cannot establish a precise safe application window.

See [Setup and Installation](#setup-and-installation) and [Running the Application](#running-the-application) for the native startup sequence. Reuse the same JWT signing secret across restarts. If a legacy PowerShell session still has a temporary key, clear the override with `Remove-Item Env:JWT_SECRET_KEY -ErrorAction SilentlyContinue`.

`scripts.initialize_assistant` uses the owner URL to grant the non-login assistant role access to the dataset. For deployment, set `ASSISTANT_DATABASE_URL` to a dedicated login granted membership in `kisanvaani_assistant`. Each request uses `SET LOCAL ROLE` and transaction-local identity settings. The backend reloads role and district from PostgreSQL using the verified JWT subject.

- `POST /api/assistant` uses a bearer token and accepts `text`, optional `language` and optional `farmer_id`. Responses include the outcome, answer language, agent routes, cited evidence, confidence and safety decisions. For a farmer escalation, the response includes a persisted ticket reference, status and localized confirmation.
- `GET /api/agents/health` lists configured agents and safety validation. `GET /api/status` checks PostgreSQL and Qdrant. Swagger is at `/docs`.
- For the local synthetic demo, assign a short-lived token from the repository root with `$token = & .\backend\.venv\Scripts\python.exe -m scripts.issue_demo_token F0001`. Test a Hindi response with `Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8010/api/assistant -Headers @{Authorization = "Bearer $token"} -ContentType application/json -Body '{"text":"Soybean price in Indore","language":"hi"}'`.
- Use `ASSISTANT_MIN_CONFIDENCE` for the evidence gate. Set `ASSISTANT_RAG_ENABLED=0` to run without embeddings and Qdrant. Document-dependent questions will escalate.

Run the assistant tests with the supplied dataset, PostgreSQL assistant role, and indexed Qdrant collection.

```powershell
$env:RUN_ASSISTANT_TESTS = '1'
python -m unittest discover -s tests/assistant -v
```

## Expert handoff and safety

Every specialist result passes a deterministic gate. Decisions carry a code, reason and any validated supporting citations. The code is one of `APPROVED`, `APPROVED_WITH_CAVEAT`, `REJECTED`, `NEEDS_CLARIFICATION` or `ESCALATION_REQUIRED`. The gate cross-checks document versions against the manifest and forecast values against the fixed-clock feed. Discarded private facts and raw document passages are excluded from ticket evidence.

After `scripts.initialize_handoff` applies the repeatable migration, the assistant API saves qualifying farmer escalations. Matching requires the dataset's expert role, domain, assigned district when present, and requested language. Romanized Hindi uses the Hindi language qualification. The pack has no availability indicator, so assignments use a deterministic staff order among qualified experts. A ticket remains pending when no recorded expert matches.

| Authenticated role | Ticket access |
| --- | --- |
| Farmer | Own tickets and resolution messages |
| Expert | Assigned tickets in the expert's domain and district; review and respond |
| Field officer | Read tickets for their district |
| Admin | Read and manage assignments; close answered tickets |

Use `GET /api/escalations` and `GET /api/escalations/{ticket_id}` for lists and details. Admin assignment uses `POST /api/escalations/{ticket_id}/assign` with `expert_id`. The assigned expert can enter review with `POST /api/escalations/{ticket_id}/status` and submit a response through `POST /api/escalations/{ticket_id}/respond`. A response marks the ticket answered. The assigned expert or an admin can close it. The database locks the ticket while changing its status and records each transition and assignment in an audit table. Ticket responses keep the expert's original wording.

Ticket list and detail endpoints return a localized message when a response is available. The support page shows current status on load and can refresh the ticket list. Delivery is in-app through these API contracts.

Run `python -m unittest discover -s tests/handoff -v` with `RUN_HANDOFF_TESTS=1`, the PostgreSQL environment, and the handoff migration applied. CI runs the handoff and full assistant suites against the supplied data.

## Voice API

Voice shares the text assistant's workflow and safety gate. Authenticated requests use the JWT and may create tickets. Public voice uses the guest routes and their write limits. Sarvam receives the submitted audio for transcription and the final reply, including a ticket confirmation when present, for synthesis. Keep `SARVAM_API_KEY` in your ignored `.env` or server process environment.

| Setting | Default |
| --- | --- |
| `VOICE_STT_PROVIDER`, `VOICE_TTS_PROVIDER` | `sarvam`; set either to `disabled` independently |
| `SARVAM_API_KEY` | Empty; text stays available and voice recognition returns a configuration error |
| `SARVAM_STT_MODEL`, `SARVAM_STT_MODE` | `saaras:v4`, `codemix` |
| `SARVAM_TTS_MODEL`, `SARVAM_TTS_SPEAKER` | `bulbul:v3`, provider default speaker |
| `VOICE_LANGUAGES` | `en,hi,mr,ta,te,hi-en` |
| `VOICE_MAX_UPLOAD_BYTES`, `VOICE_MAX_DURATION_SECONDS` | 3 MiB per upload, 29 seconds per Sarvam request |
| `VOICE_MIN_LANGUAGE_PROBABILITY`, `VOICE_MIN_SPEECH_CONFIDENCE` | 0.65 and 0.60, applied when the provider supplies the corresponding score |

The Sarvam adapter uses automatic language detection with code-mixed transcription. It keeps the recognized text and preserves mixed-script terms. The REST contract reports language probability and does not supply an independent transcription confidence field. Other providers can implement `STTProvider` and `TTSProvider` and supply them to `VoiceService`. [Sarvam STT REST reference](https://docs.sarvam.ai/api-reference/speech-to-text/transcribe) · [Sarvam TTS REST reference](https://docs.sarvam.ai/api-reference/text-to-speech/convert)

- `POST /api/voice/transcribe` returns the transcript, detected language, code-mix marker and a recognition status. Empty or low-confidence speech returns a repeat or language clarification prompt.
- `POST /api/voice/ask` also returns the same structured answer as the text API and optional playback. Both endpoints accept a raw `audio/wav` body or multipart field `file`. Send 16-bit PCM WAV, mono or stereo, at 8–48 kHz. Use query parameter `language` to override the answer language and `playback=false` on `/ask` for text-only results.
- Playback is base64 WAV in `audio.data`, with `audio.media_type` and `audio.encoding` for a client to decode. If synthesis fails, `audio_status=unavailable` and the text answer and ticket reference remain available. Voice responses use `Cache-Control: no-store`.
- `GET /api/voice/limits` returns the configured upload size. The guest equivalents are under `/api/public/voice`. The recorder reads the size limit before opening the microphone.

```powershell
$token = & .\backend\.venv\Scripts\python.exe -m scripts.issue_demo_token F0001
curl.exe -X POST "http://127.0.0.1:8010/api/voice/ask?language=hi" -H "Authorization: Bearer $token" -F "file=@question.wav;type=audio/wav"
$env:RUN_VOICE_TESTS = '1'
python -m unittest discover -s tests/voice -v
```

The voice tests use synthetic WAV files and simulated provider responses. English, Hindi, Marathi, Tamil, Telugu and code-mixed language handling have mock coverage. Separate live checks are listed under [Testing and Verification](#testing-and-verification). Real-world recognition accuracy and synthesis quality still need broader evaluation.

Browser recording continues until you press Stop, which sends the captured audio, or the upload size is reached. At the default 3 MiB limit, 16 kHz mono browser audio holds about 98 seconds. The size limit depends on sample rate and channel count for uploaded WAV files. The backend sends longer WAV recordings to Sarvam in ordered chunks and combines the transcripts. Transcripts longer than the assistant's 1,500-character question limit can be read in full and submitted as shorter questions.

## Crop Photo Advisory Workflow

1. **Upload and quality check.** The API checks JPEG/PNG size and dimensions, decodes the image, strips metadata and re-encodes it as JPEG. Dark, blurry or otherwise unsuitable images prompt a retake.
2. **Visual observations.** Gemini returns structured plant parts and symptoms, with optional visible severity, affected-area count, distribution and image limitations. The response keeps observations distinct from possible causes.
3. **Evidence matching.** The crop-health agent uses reviewed sign mappings for selected cotton, paddy and soybean guide sections. It checks crop and region when available, preserves relevance thresholds, and requires a qualifying cited section before presenting a possible cause. The current mappings use labeled synthetic training references.
4. **Follow-up questions.** When appropriate, the analysis returns crop-specific questions. Submissions reference the saved analysis and reuse its observations. Structured answers can refine retrieval and matching. The advisory distinguishes image observations, signs reported present or absent, and signs still unverified. Optional notes are saved with the analysis.
5. **Next steps and escalation.** The card leads with possible causes when supported, explains remaining gaps, and suggests checks such as inspecting affected parts and taking clearer photos. Citations are expandable. Search similarity is not displayed as diagnostic confidence. Expert review remains available.

Run `python -m scripts.initialize_images` after initializing the assistant and handoff tables. Set `IMAGE_VISION_PROVIDER=gemini`, `IMAGE_VISION_MODEL=gemini-3.5-flash-lite`, and a server-only `GEMINI_API_KEY` to enable inference. Use `IMAGE_VISION_PROVIDER=disabled` to turn off inference. With no key, users can still upload images and see quality results. Analysis requests on usable images can create an expert ticket when the vision provider is unavailable. [Gemini image input](https://aistudio.google.com/docs/image-understanding) · [Structured outputs](https://aistudio.google.com/docs/structured-output)

The image adapter makes up to three attempts for transient Gemini errors, with exponential backoff and jitter. It honors a 429 `Retry-After` when the delay fits the retry window. Start Uvicorn with `--log-level debug` during development to see the stack frames for vision failures. Vision diagnostics include the model, attempt, duration, and upstream status when available. Retrieval errors have a separate log entry. Logs omit request and response data, credentials, and exception messages that could contain provider data.

### Planned verified crop-photo references

The bundled crop-health guides are synthetic. Photo Advisory uses their reviewed sign mappings as labeled training references. It limits immediate actions to inspecting and documenting damage and seeking field review. Verified reference ingestion is a separate rollout.

1. Start with a small, crop- and region-specific review set. Compare ICAR–Central Institute for Cotton Research publications, state agricultural university extension guides, and government plant-protection packages. Candidate sources for the cotton pilot are the [ICAR–CICR North Zone cotton guide](https://cicr.org.in/wp-content/uploads/2026/05/An-Illustrative-Guide-to-Cotton-Cultivation-in-the-North-Zone-of-India-12-03-2026-2.pdf#page=88), [TNAU cotton pest guide](https://agritech.tnau.ac.in/crop_protection/cotton/crop_prot_crop_insectpest%20_cotton_2.html), [TNAU boll-rot guide](https://agritech.tnau.ac.in/crop_protection/cotton_diseases/cotton_d5.html), and the [government cotton integrated pest management package hosted by NIPHM](https://niphm.gov.in/IPMPackages/Cotton.pdf). Have an agronomist verify regional applicability and currency before admitting any section.
2. Keep a source register and carry its identifiers into every indexed chunk. Record publisher, official URL, publication date or explicit unknown, crop, region, growth stage when relevant, language, version, validity dates, review date, superseding reference, and exact page or section. Record usage rights and a content checksum. Keep publication and effective dates distinct. Mark the provenance of each source explicitly.
3. Index reviewed sections in staging with crop, region, validity, and provenance filters. Annotate observable signs, alternative causes, and safe inspection steps against the exact section. Prioritize evidence gaps such as nutrient, water, weather, and mechanical damage. Require a specific applicable source before adding any field action beyond inspection and documentation. Route treatment guidance through a separate expert and safety review.
4. Verify citation accuracy, geography and validity filters, synthetic exclusion, and abstention on look-alike or unsupported cases before promotion. Keep the current relevance thresholds. Retain superseded versions for audit and remove them from active advisory retrieval.

Authenticated endpoints accept a farmer JWT. Image access is scoped to the owner in PostgreSQL. The app stores a re-encoded JPEG with metadata stripped, the quality assessment, and analysis history. The API never exposes source paths on the server or returns the stored image bytes. Expert tickets contain the question and safe citations. The uploaded photo remains private to the farmer.

| Endpoint | Purpose |
| --- | --- |
| `POST /api/images` | Upload raw JPEG/PNG or a multipart `file` and get an image ID, quality results and localized retake guidance |
| `GET /api/images` and `GET /api/images/{image_id}` | List your uploads and retrieve a quality assessment |
| `POST /api/images/{image_id}/analyze` | Analyze with optional `crop`, `question` and `language`, or submit a `follow_up` with the saved `analysis_id` and answers |
| `GET /api/images/{image_id}/analyses` | List your prior analyses for the image |

Pass an `image_id` with a text question to `POST /api/assistant`, or as a query parameter to `POST /api/voice/ask` for a spoken question with the saved photo. Both paths reuse the LangGraph safety gate. For signed-in farmers, image analysis and any ticket are committed together. Gemini supplies structured visual observations, and crop- and location-filtered guidance comes from Qdrant. A valid photo is still insufficient to confirm a disease or authorize treatment.

`IMAGE_MAX_UPLOAD_BYTES`, `IMAGE_MAX_PIXELS` and `IMAGE_MIN_SIDE` default to 5 MiB, 16 megapixels and 256 pixels. Deterministic checks cover file type, readability, sharpness, underexposure, overexposure and a simple center-color visibility heuristic. This heuristic can miss plants or affected areas under unusual lighting or backgrounds. `IMAGE_MIN_VISION_CONFIDENCE` defaults to 0.65. Provider confidence describes visual uncertainty and does not establish diagnostic accuracy or approve the answer.

The Next.js `/crop-photo` page supports camera or file selection, preview, upload progress, retake instructions, cited guidance and photo history. Guest access is available. Use a local demo farmer session token to demonstrate durable history and ticket confirmation. A validated browser session uses a Secure, HttpOnly cookie. See [Running the Application](#running-the-application) for the frontend API origin.

For local integration tests, set `RUN_IMAGE_TESTS=1` and run `python -m unittest discover -s tests/images -v` with PostgreSQL and the Qdrant index available. The tests mock Gemini and need no API key.

## Farmer dashboard

Start both services as shown under [Running the Application](#running-the-application). The frontend checks for an existing cooperative browser session at startup. The sign-in form accepts an already issued token. The terminal issuer is for local synthetic-data testing.

| Frontend route | Purpose |
| --- | --- |
| `/` | Farmer dashboard with account district, sourced weather and market snapshots, relevant schemes, recent activity and quick actions |
| `/assistant` | Text and voice interaction, citations, safety messages and photo-linked follow-ups |
| `/crop-photo` | Upload or capture photos, review quality and analysis history, and ask follow-up questions |
| `/market`, `/weather`, `/schemes` | Read the available district and crop records with citations and source dates |
| `/support` | Role-scoped tickets, responses and resolution history |
| `/profile` | Authenticated account identity and district |

`GET /api/session` resolves the profile from the verified JWT and the dataset. `GET /api/dashboard` uses the existing assistant agents and scheme table for the caller's profile. It does not create tickets. The overview uses the assignment's fixed clock and supplied sources. Current values may be unavailable for the account's crops or district.

The farmer dashboard opens immediately. A background `GET /api/session` check enables existing cooperative sessions on protected routes. `POST /api/session` exchanges an existing KisanVaani bearer JWT for a host-only, Secure, HttpOnly, SameSite=Lax cookie. Serve the frontend over HTTPS in production. `DELETE /api/session` clears the browser cookie. Browser writes authenticated by cookie require the same-origin `X-KisanVaani-Session: 1` header. Existing API clients can still send an explicit bearer token. Reload maintains a valid browser session. Assistant turns and the selected UI language remain in memory.

Guest tools use `/api/public/dashboard`, `/api/public/assistant`, `/api/public/voice/*`, and `/api/public/images*`. They use a public data allowlist and never create cooperative tickets. Guest images and analysis history are isolated by a Secure, HttpOnly cookie and are available for up to 30 minutes, subject to capacity and process restarts. Guest photo history and anonymous write limits are process-local. Use a single API worker for continuous guest photo history, or configure worker affinity for a multi-worker deployment. Apply shared ingress rate limits when scaling public provider traffic.

The repository does not include a cooperative email provider, callback or production token issuer. To enable browser sign-in from email, configure a trusted cooperative provider and server-side callback on the frontend origin. It must establish a session through `POST /api/session` using a short-lived JWT accepted by the existing verifier (HS256, issuer `kisanvaani`, audience `kisanvaani-assistant`, an existing farmer or staff subject, and valid `iat` and `exp`). The callback must relay the session cookie to the browser on the same HTTPS origin. Provider-specific tokens need a trusted server-side exchange. Keep signing credentials server-side and keep tokens out of URLs. The assistant API handles each new question independently. Edit the previous question to carry context forward, or attach a saved photo using the link from its analysis page. Photo and ticket histories stay in PostgreSQL.

Farmers see their own views and have no ticket assignment controls. Assigned experts can move permitted tickets into review, respond and close answered tickets. District officers can read tickets in their own district. Admins can assign eligible experts by staff ID and close answered tickets. The backend remains authoritative for every read and mutation. Pending Marathi tickets display the roster limitation.

The navigation, common labels and answer selection support English, Hindi, Marathi, Tamil and Telugu. Untranslated auxiliary prompts, source names and field labels use an English fallback. Expert responses keep the submitted wording.

## Testing and Verification

Run these backend suites from the repository root using the Python environment from Setup. They run unit and fixture tests by default. Service-backed integration tests require the matching opt-in variables and seeded dependencies, as shown in [CI](.github/workflows/ci.yml).

```powershell
foreach ($suite in @('assistant', 'images', 'voice', 'rag', 'handoff', 'integration')) {
    & $Python -B -m unittest discover -s "tests/$suite"
    if ($LASTEXITCODE -ne 0) { throw "Failed suite $suite" }
}
```

During this README update, **41 backend tests passed and 53 opt-in integration tests were skipped** with these suites. The native API returned HTTP 200 from both `/healthz` and `/readyz` on port 8010.

### Browser tests

Open `/assistant` on localhost or HTTPS. Select **Record question**, grant microphone access, and speak while the waveform is visible. Press **Stop recording** to submit the captured audio. If the upload size is reached first, the recorder explains the limit and retains the captured audio for **Send audio**. The browser packages mono 16-bit WAV at 16 kHz and keeps failed uploads available for retry.

Run browser tests from `frontend/` against mocked API responses after building.

```powershell
npm ci
npx playwright install chromium
npm run typecheck
npm run build
npm test
```

Set `PLAYWRIGHT_CHROMIUM_EXECUTABLE` to a local Chrome or Chromium binary if using an existing installation.
To manage the test server yourself, start the production frontend on the loopback port selected by `PLAYWRIGHT_PORT` and run the suite with `PLAYWRIGHT_EXTERNAL_SERVER=1`.

### Recorded checks and live verification

- **Frontend regression run:** 30 Playwright tests, TypeScript checks and a production build passed during the multilingual advisory update. Playwright used mocked API responses and a synthetic microphone. The frontend suite was not rerun for this documentation-only update.
- **Live provider checks:** Sarvam recognized synthesized Hindi speech and the Assistant replied in Hindi. A separate live check transcribed a 35-second synthesized clip through chunked Sarvam requests. Gemini returned visual observations for a synthetic leaf fixture. A separate read-only live Qdrant check with fixed cotton observations found the cited pink bollworm training section and retained expert escalation after follow-up.
- **Live Hindi fallback check:** The Hindi cotton question about yellow leaves and holes in green bolls returned a specific Hindi inspection checklist and expert escalation. Retrieval used the existing Qdrant threshold.
- **Historical submission audit:** 76 backend tests, 18 Playwright tests, TypeScript checks and a production build passed at that milestone. All 54 evaluation calls returned HTTP 200 in the requested locale, and 34 fixture voice responses were marked audio ready. The rubric result was **47/54**. See the [final submission audit](EVALUATION.md#final-submission-audit).

### CI and deployment verification

The [GitHub Actions workflow](.github/workflows/ci.yml) runs on pushes and pull requests. It runs the PostgreSQL import, RAG and mandatory safety/privacy suites, installs frontend dependencies, builds Next.js and runs Playwright. Separate jobs check secrets with redacted Gitleaks output, audit Python and production JavaScript dependencies, build and start the Compose stack with ephemeral credentials, and validate Terraform. External voice and vision tests use mocks. The workflow never deploys to production automatically.

## Safety and Limitations

- **Synthetic data.** The bundled KrishiSathi training documents, sample products and doses, records, and dated feeds are fictional or supplied for evaluation. Synthetic references are not verified agricultural guidance.
- **Evidence and diagnosis.** Visual symptoms and farmer-reported answers provide inspection clues. They do not confirm a pest or disease. The application does not invent diagnoses, pesticide names, doses or application instructions. The safety gate checks evidence, and the photo workflow can escalate when a source is missing, out of scope, or insufficient.
- **Practical safeguards.** Photo advice emphasizes inspecting, documenting and sharing symptoms with a field officer. Expert tickets require a qualifying signed-in farmer request. Guest interactions cannot create cooperative tickets.
- **Deployment limits.** Provider access depends on credentials, connectivity and available quota. Guest upload history is temporary. Physical microphone and camera checks on the target demo devices remain separate from synthetic browser tests.

## Future Improvements

- Review and ingest verified crop guidance. The [planned reference rollout](#planned-verified-crop-photo-references) lists candidate official sources and requirements for regional review, provenance and citation metadata.
- Expand reviewed symptom mappings for additional crops and regions while retaining evidence thresholds and expert escalation.
- Verify real-device microphone and camera behavior, and test Docker volume persistence across a restart on the target demo host.

## AWS demonstration deployment

The Terraform reference in `infrastructure/terraform` uses one Amazon Linux 2023 EC2 instance with encrypted gp3 storage, a dedicated VPC, a security group with no inbound rules by default, Session Manager access, private ECR repositories with immutable tags, and a short-retention CloudWatch Logs group. PostgreSQL and Qdrant run on that instance through Compose. Photos stay in PostgreSQL. An optional private S3 bucket is for backups. The base demo uses no load balancer, NAT gateway or managed database.

```shell
cd infrastructure/terraform
terraform fmt -check
terraform init -backend=false
terraform validate
```

For a deployment, copy `terraform.tfvars.example` to `terraform.tfvars`, configure AWS authentication outside Terraform, and use `terraform plan -out=demo.tfplan` to review proposed resources and costs. Apply the reviewed plan only after approval. Use an encrypted remote backend with locking for shared deployments. The Terraform code does not contain application secret values.

1. Build and push the backend and frontend images to the ECR outputs using a unique release tag. The frontend build argument `KISANVAANI_API_ORIGIN=http://backend:8000` addresses the Compose backend internally.
2. Connect to the instance using Session Manager. Install Docker Compose v2, then place the Compose files on the host. Store the passwords, signing key and optional provider keys under the deployment prefix as SSM SecureString parameters, or load them from your organization's secret manager. Populate a host-only `.env` with restrictive file permissions. The instance role can read only the five named application parameters in that prefix using the default SSM key. Set `BACKEND_IMAGE` and `FRONTEND_IMAGE` to the full tagged ECR references.
3. Configure Docker to authenticate to ECR with the instance role. Run `docker compose pull` and `docker compose up --no-build --wait --wait-timeout 360`. For CloudWatch shipping, set `AWS_LOG_GROUP` and add `-f docker-compose.yml -f infrastructure/docker/compose.aws.yml` to the Compose command. The AWS override ships API, frontend and setup logs. The base Compose configuration uses rotating local container logs.
4. Use SSM port forwarding to reach the loopback frontend on port 3000. For a public demo, configure DNS and a host HTTPS reverse proxy to that frontend, supply a trusted certificate, and explicitly allow the required IPv4 CIDRs on port 443. PostgreSQL and Qdrant remain unpublished. Use a documented retention and backup policy before handling real farmer data.

### AWS reference estimate

USD estimates checked against AWS pricing on **4 December 2026**, for Linux on demand in **US East (N. Virginia)**. The demo month assumes 40 running hours and 1,000 questions. The always-on comparison assumes 730 hours. Prices exclude taxes and credits.

| Component | Assumption | 40-hour month | 730-hour month |
| --- | --- | ---: | ---: |
| Compute | One t3.medium at $0.0418/hour | $1.67 | $30.51 |
| Database, Qdrant and images | Shared 40 GiB gp3 at $0.08/GiB-month | $3.20 | $3.20 |
| Public networking | One ephemeral public IPv4 at $0.005/hour while running | $0.20 | $3.65 |
| ECR registry | 3 GB stored at $0.10/GB-month | $0.30 | $0.30 |
| CloudWatch | 0.5 GB standard ingestion at $0.50/GB with 7-day storage, rounded | $0.26 | $0.26 |
| **Estimated base total** | Host, shared storage, registry, IPv4 and logs | **$5.63** | **$37.92** |

[EC2 T3 pricing](https://aws.amazon.com/ec2/instance-types/t3/) · [EBS pricing](https://aws.amazon.com/ebs/pricing/) · [Public IPv4 pricing](https://aws.amazon.com/vpc/pricing/) · [ECR pricing](https://aws.amazon.com/ecr/pricing/) · [CloudWatch pricing](https://aws.amazon.com/cloudwatch/pricing/)

At 1,000 demo questions the base allocation is about **$0.0056 per question**. PostgreSQL and Qdrant have no separate managed-service line items in this architecture. Optional S3 Standard backup storage adds about $0.023 per GB-month plus requests and transfer. Snapshots, DNS/domain registration, Internet egress and log queries can add charges. Local embeddings and OCR are included in compute. Sarvam speech recognition and synthesis and Gemini photo inference add variable usage costs when enabled. Estimate these separately from measured audio minutes, synthesis volume and image/token usage. Stopping the EC2 instance pauses compute and releases the ephemeral public IP. EBS, registry and any retained logs or backups continue billing. [S3 pricing](https://aws.amazon.com/s3/pricing/) · [Sarvam pricing](https://www.sarvam.ai/api-pricing) · [Gemini pricing](https://aistudio.google.com/docs/pricing)

The browser suite uses mocked API responses and a synthetic microphone to verify recording and playback. Testing with a physical microphone or camera and live speech or vision providers remains separate.
