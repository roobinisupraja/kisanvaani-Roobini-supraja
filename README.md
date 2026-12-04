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

With PostgreSQL and the Qdrant knowledge collection ready, load `DATABASE_URL` and the RAG settings into the process environment. Install and start the API.

```powershell
python -m pip install -r backend/requirements-assistant.txt
python -m scripts.initialize_assistant
python -m scripts.initialize_handoff
python -m scripts.initialize_images
python -m uvicorn backend.gateway.main:app --host 127.0.0.1 --port 8000
```

Set `JWT_SECRET_KEY` to a random secret of at least 32 bytes before startup. For a local test shell, assign `$env:JWT_SECRET_KEY = python -c "import secrets; print(secrets.token_urlsafe(36))"` and keep the server and test client on the same value. `scripts.initialize_assistant` uses the owner URL to grant the non-login assistant role access to the dataset. For deployment, set `ASSISTANT_DATABASE_URL` to a dedicated login granted membership in `kisanvaani_assistant`. Each request uses `SET LOCAL ROLE` and transaction-local identity settings. The backend reloads role and district from PostgreSQL using the verified JWT subject.

- `POST /api/assistant` uses a bearer token and accepts `text`, optional `language` and optional `farmer_id`. Responses include the outcome, answer language, agent routes, cited evidence, confidence and safety decisions. For a farmer escalation, the response includes a persisted ticket reference, status and localized confirmation.
- `GET /api/agents/health` lists configured agents and safety validation. `GET /api/status` checks PostgreSQL and Qdrant. Swagger is at `/docs`.
- For local demo use on the synthetic dataset, assign a short-lived token with `$token = python -m scripts.issue_demo_token F0001`. Example: `Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/assistant -Headers @{Authorization = "Bearer $token"} -ContentType application/json -Body '{"text":"Soybean price in Indore","language":"hi"}'`.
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

Voice shares the text assistant's JWT, agent workflow, safety gate and ticket persistence. The backend verifies the account before sending audio for transcription. Only the final assistant reply and an actual ticket confirmation, when present, go to text-to-speech. The provider receives the submitted audio and the reply to be spoken. Keep `SARVAM_API_KEY` in your ignored `.env` or server process environment. Never expose it to browser code.

| Setting | Default |
| --- | --- |
| `VOICE_STT_PROVIDER`, `VOICE_TTS_PROVIDER` | `sarvam`; set either to `disabled` independently |
| `SARVAM_API_KEY` | Empty; text stays available and voice recognition returns a configuration error |
| `SARVAM_STT_MODEL`, `SARVAM_STT_MODE` | `saaras:v4`, `codemix` |
| `SARVAM_TTS_MODEL`, `SARVAM_TTS_SPEAKER` | `bulbul:v3`, provider default speaker |
| `VOICE_LANGUAGES` | `en,hi,mr,ta,te,hi-en` |
| `VOICE_MAX_UPLOAD_BYTES`, `VOICE_MAX_DURATION_SECONDS` | 3 MiB, 29 seconds |
| `VOICE_MIN_LANGUAGE_PROBABILITY`, `VOICE_MIN_SPEECH_CONFIDENCE` | 0.65 and 0.60, applied when the provider supplies the corresponding score |

The Sarvam adapter uses automatic language detection with code-mixed transcription. It keeps the recognized text and preserves mixed-script terms. The REST contract reports language probability and does not supply an independent transcription confidence field. Other providers can implement `STTProvider` and `TTSProvider` and supply them to `VoiceService`. [Sarvam STT REST reference](https://docs.sarvam.ai/api-reference/speech-to-text/transcribe) · [Sarvam TTS REST reference](https://docs.sarvam.ai/api-reference/text-to-speech/convert)

- `POST /api/voice/transcribe` returns the transcript, detected language, code-mix marker and a recognition status. Empty or low-confidence speech returns a repeat or language clarification prompt.
- `POST /api/voice/ask` also returns the same structured answer as the text API and optional playback. Both endpoints accept a raw `audio/wav` body or multipart field `file`. Send 16-bit PCM WAV, mono or stereo, at 8–48 kHz. Use query parameter `language` to override the answer language and `playback=false` on `/ask` for text-only results.
- Playback is base64 WAV in `audio.data`, with `audio.media_type` and `audio.encoding` for a client to decode. If synthesis fails, `audio_status=unavailable` and the text answer and ticket reference remain available. Voice responses use `Cache-Control: no-store`.

```powershell
$token = python -m scripts.issue_demo_token F0001
curl.exe -X POST "http://127.0.0.1:8000/api/voice/ask?language=hi" -H "Authorization: Bearer $token" -F "file=@question.wav;type=audio/wav"
$env:RUN_VOICE_TESTS = '1'
python -m unittest discover -s tests/voice -v
```

The voice tests use synthetic WAV files and simulated provider responses. English, Hindi, Marathi, Tamil, Telugu and code-mixed language handling have mock coverage. Real speech recognition accuracy and synthesis quality need live evaluation. The assistant page supports browser recording, WAV upload and audio playback.

## Crop photos

Run `python -m scripts.initialize_images` after initializing the assistant and handoff tables. Set `IMAGE_VISION_PROVIDER=gemini`, `IMAGE_VISION_MODEL=gemini-3.5-flash-lite`, and a server-only `GEMINI_API_KEY` to enable inference. Use `IMAGE_VISION_PROVIDER=disabled` to turn off inference. With no key, users can still upload images and see quality results. Analysis requests on usable images can create an expert ticket when the vision provider is unavailable. [Gemini image input](https://aistudio.google.com/docs/image-understanding) · [Structured outputs](https://aistudio.google.com/docs/structured-output)

Authenticated endpoints accept a farmer JWT. Image access is scoped to the owner in PostgreSQL. The app stores a re-encoded JPEG with metadata stripped, the quality assessment, and analysis history. The API never exposes source paths on the server or returns the stored image bytes. Expert tickets contain the question and safe citations. The uploaded photo remains private to the farmer.

| Endpoint | Purpose |
| --- | --- |
| `POST /api/images` | Upload raw JPEG/PNG or a multipart `file` and get an image ID, quality results and localized retake guidance |
| `GET /api/images` and `GET /api/images/{image_id}` | List your uploads and retrieve a quality assessment |
| `POST /api/images/{image_id}/analyze` | Analyze with optional `crop`, `question` and `language` |
| `GET /api/images/{image_id}/analyses` | List your prior analyses for the image |

Pass an `image_id` with a text follow-up to `POST /api/assistant`, or as a query parameter to `POST /api/voice/ask` for a spoken question with the saved photo. Both paths reuse the LangGraph safety gate. Image analysis and any ticket are committed together. The image provider supplies only enumerated plant parts and visible symptoms. Crop- and location-filtered guidance comes from the existing Qdrant index. A valid photo is still insufficient to confirm a disease or authorize treatment.

`IMAGE_MAX_UPLOAD_BYTES`, `IMAGE_MAX_PIXELS` and `IMAGE_MIN_SIDE` default to 5 MiB, 16 megapixels and 256 pixels. Deterministic checks cover file type, readability, sharpness, underexposure, overexposure and a simple center-color visibility heuristic. This heuristic can miss plants or affected areas under unusual lighting or backgrounds. `IMAGE_MIN_VISION_CONFIDENCE` defaults to 0.65. Provider confidence describes visual uncertainty and does not establish diagnostic accuracy or approve the answer.

The Next.js `/crop-photo` page supports camera or file selection, preview, upload progress, retake instructions, cited guidance, photo history and ticket confirmation. Use a local demo farmer session token. The token stays in page memory. Set `KISANVAANI_API_ORIGIN` before running or building Next.js to change the same-origin API proxy target. The default is `http://127.0.0.1:8000`.

For local integration tests, set `RUN_IMAGE_TESTS=1` and run `python -m unittest discover -s tests/images -v` with PostgreSQL and the Qdrant index available. The tests mock Gemini and need no API key.

## Farmer dashboard

Start the FastAPI application with the database, assistant role, handoff and image migrations applied. Keep the backend on port 8000 or set `KISANVAANI_API_ORIGIN` before starting Next.js. Run `npm ci` and `npm run dev` in `frontend/`, then open `http://localhost:3000`. Issue a local demo token with `python -m scripts.issue_demo_token F0001` in a server-configured shell and paste it into the sign-in form. This flow uses the existing short-lived JWT issuer. Self-service registration and password sign-in are outside this milestone.

| Frontend route | Purpose |
| --- | --- |
| `/` | Farmer dashboard with account district, sourced weather and market snapshots, relevant schemes, recent activity and quick actions |
| `/assistant` | Text and voice interaction, citations, safety messages and photo-linked follow-ups |
| `/crop-photo` | Upload or capture photos, review quality and analysis history, and ask follow-up questions |
| `/market`, `/weather`, `/schemes` | Read the available district and crop records with citations and source dates |
| `/support` | Role-scoped tickets, responses and resolution history |
| `/profile` | Authenticated account identity and district |

`GET /api/session` resolves the profile from the verified JWT and the dataset. `GET /api/dashboard` uses the existing assistant agents and scheme table for the caller's profile. It does not create tickets. The overview uses the assignment's fixed clock and supplied sources. Current values may be unavailable for the account's crops or district.

The frontend keeps the JWT, preferred UI language and up to 20 assistant turns in memory. Sign-out, expiration detected through a 401, and a full reload clear the session. The assistant API handles each new question independently. Edit the previous question to carry context forward, or attach a saved photo using the link from its analysis page. Photo and ticket histories stay in PostgreSQL.

Farmers see their own views and have no ticket assignment controls. Assigned experts can move permitted tickets into review, respond and close answered tickets. District officers can read tickets in their own district. Admins can assign eligible experts by staff ID and close answered tickets. The backend remains authoritative for every read and mutation. Pending Marathi tickets display the roster limitation.

The navigation, common labels and answer selection support English, Hindi, Marathi, Tamil and Telugu. Untranslated auxiliary prompts, source names and field labels use an English fallback. Expert responses keep the submitted wording.

### Browser verification

Open `/assistant` on localhost or HTTPS. Select **Record question**, grant microphone access, speak, stop recording, and select **Send audio**. The browser records at most 25 seconds and packages mono 16-bit WAV at 16 kHz. Deny microphone permission to check the WAV upload and text fallback. Answer audio uses native playback controls. Sarvam is required for real transcription and synthesis. A separate Gemini key is needed for live crop photo observations.

Run browser tests against mocked API responses after building the frontend.

```powershell
npm ci
npx playwright install chromium
npm run build
npm test
```

Set `PLAYWRIGHT_CHROMIUM_EXECUTABLE` to a local Chrome or Chromium binary if using an existing installation.
To manage the test server yourself, start the production frontend on the loopback port selected by `PLAYWRIGHT_PORT` and run the suite with `PLAYWRIGHT_EXTERNAL_SERVER=1`.

The browser suite uses mocked API responses and a synthetic microphone to verify recording and playback. Testing with a physical microphone or camera and live speech or vision providers remains separate.
