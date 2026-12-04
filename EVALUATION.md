# Evaluation

The evaluation clock is `2026-12-01T21:30:00+05:30`.

The supplied evaluation set contains 54 cases. Milestone 3 ran a text routing diagnostic and a targeted suite. Formal scoring with language, voice and photo checks is pending.

## Database verification

The local server reported PostgreSQL 19.0 with UTF-8 encoding. Schema initialization succeeded. The live database contained all 983 expected rows, and a repeat import reported 983 exact matches, zero inserts and zero rejects.

The integration test passed in a transaction-scoped test schema. A fresh import inserted 983 rows, a repeat import matched the same 983 rows, all 12 foreign keys rejected missing parent references, and all seven private tables enforced the expected farmer, district officer, expert, admin and anonymous access scopes.

| Table | Live rows | CSV rows |
| --- | ---: | ---: |
| staff | 13 | 13 |
| farmers | 40 | 40 |
| mandi_prices | 364 | 364 |
| msp_procurement | 6 | 6 |
| depots | 8 | 8 |
| depot_inventory | 120 | 120 |
| orders | 80 | 80 |
| cold_storage | 8 | 8 |
| storage_bookings | 2 | 2 |
| loans | 32 | 32 |
| ledger | 239 | 239 |
| insurance_claims | 13 | 13 |
| schemes | 3 | 3 |
| subsidy_applications | 2 | 2 |
| chemicals | 9 | 9 |
| dose_limits | 12 | 12 |
| glossary | 32 | 32 |
| **Total** | **983** | **983** |

## Knowledge and retrieval verification

All 12 documents were indexed in Qdrant 1.20.3. The collection held 66 passages, including two from the archived circular OCR. Repeat ingestion reported 66 unchanged, zero inserted and zero removed. The local tests used the 384-dimensional quantized multilingual E5-small checkpoint and Tesseract via its WebAssembly build. The downloaded model and tokenizer hashes matched the pinned revision.

- Eleven RAG tests passed. They covered extraction in every supplied format, OCR, chunk boundaries, deduplication, embeddings, Qdrant insertion, re-ingestion and replacement, archive filtering, citations and insufficient evidence. The optional HTTP embedding provider was tested against a mock response.
- Hindi, Marathi, Tamil and Telugu crop insurance questions retrieved the English claims guide with the finance filter. English crop questions retrieved the Marathi onion and Hindi soybean PDFs with crop filters and one-based page citations.
- Normal search returned the 2026 circular with version 2 and physical page 1. Audit search could retrieve the 2025 circular with version 1 and its OCR source marker.
- The filtered turmeric query returned insufficient evidence. An unfiltered turmeric query could match another crop guide, so caller-supplied crop scope is important.
- The PostgreSQL integration test passed again. Qdrant was run as a native Windows server. The Compose service was added for container deployments, which were outside the local test run.

## Assistant and safety verification

21 assistant tests passed against local PostgreSQL and Qdrant. The 11 RAG regression tests and the PostgreSQL ingestion/privacy regression test also passed. A live Uvicorn run returned a ready status, exposed the OpenAPI document, and served a signed Hindi market request with evidence from PostgreSQL.

All 54 supplied question texts completed the routing diagnostic. The orchestrator produced 25 answers, 10 caveats, 9 escalations and 10 rejections. These counts describe routing outcomes. Scoring expected facts, citations and media inputs is pending.

- Verified all seven specialist routes, including market citations, stale prices, weather, crop document citations, stock and restocking, orders, loans, insurance, eligibility and subsidy applications.
- Verified market and storage composition for onions and exact order-reference joins for order-linked ledger questions.
- Verified rejection of banned aliases and canonical names, unsafe doses, unauthorized private requests and expired credentials. Checked an allowed same-district finance request, Nashik's rain warning and failure-driven escalation without evidence.
- Crop guidance reports relevant sources and directs symptom confirmation. Eligibility reports current conditions and leaves individual entitlement unresolved when the evidence is incomplete.

## Expert handoff and safety verification

The handoff migration applied twice successfully on local PostgreSQL. Eight handoff and safety tests passed with the supplied farmer and expert records. Tests verified automatic assignment, a pending ticket without a language match, admin reassignment, expert review and response, immutable resolution, and ordered audit history. A resolved ticket presented the expert response and a localized notice to its owning farmer.

Unauthorized reads and writes were checked for another farmer, an unassigned expert, an out-of-district officer and an unauthenticated caller. A direct database query also confirmed that another farmer could not read the ticket's audit events.

The safety tests covered the banned local alias, excess dose, unsupported crop and chemical combination, absent turmeric evidence, and the Nashik rain warning. Independent gate tests rejected a tampered forecast, an unsupported document number and the archived drip circular. All 41 local tests passed (8 handoff/safety, 21 assistant, 11 RAG and 1 PostgreSQL). The repeatable handoff migration ran twice. A live Uvicorn smoke test verified ticket creation, owner isolation, expert response submission and the farmer's resolution notice. GitHub Actions is configured to fail on safety or privacy errors. A hosted workflow run has not been observed.

## Voice verification

All 53 local tests passed, with zero failures (12 voice, 21 assistant, 8 handoff/safety, 11 RAG and 1 PostgreSQL). The Next.js production build passed. Live Uvicorn smoke checks passed with a missing Sarvam key and with injected mock providers. The server kept answering text requests in both configurations.

Mocked recognition and synthesis covered English, Hindi, Marathi, Tamil and Telugu, including Hindi-English and regional-language–English mixes. Tests checked Sarvam's multipart STT and JSON TTS contracts, confidence handling, malformed and oversized audio, JWT scope, matching text and voice evidence, cross-farmer denial, and real ticket creation from a mocked banned-chemical transcript. WAV fixtures were generated in memory. No real Sarvam API calls or speech accuracy measurements were performed.

## Crop image verification

All 64 local tests passed, with zero failures (11 image, 12 voice, 21 assistant, 8 handoff/safety, 11 RAG and 1 PostgreSQL). The image migration applied twice, and the Next.js production build passed.

- The clear synthetic leaf passed quality checks. The blurry and dark images returned retake guidance before model inference. Generated fixtures exercised resolution, overexposure, visibility, image corruption and metadata stripping.
- Mocked vision observations retrieved a real Qdrant crop guide. Image tests also verified uncertain or unsuitable photos, unsupported turmeric guidance, banned-chemical rejection, real escalation and ticket creation, cross-farmer denial, and text and voice follow-ups.
- Live Uvicorn and Next.js HTTP verified the photo page, an authenticated upload through the same-origin proxy, unauthorized image access denial, no-key escalation and analysis history. Physical camera capture was outside this test.
- Gemini's request and response contract was exercised with mocked HTTP. No live Gemini calls were made. The seasonal and regional accuracy of vision observations was not measured.

## Dashboard verification

- The Next.js production build passed. Ten Playwright tests passed in Chrome with mocked application APIs. Coverage included the sign-in gate, logout and expiration, dashboard data, Marathi language selection, photo-linked assistant follow-ups, upload and history, all four role views, and a 375 px viewport. Browser microphone tests used simulated denial and a synthetic input device. Chrome decoded and played the supplied WAV response.
- A separate live Chrome smoke test ran against production Next.js, Uvicorn, PostgreSQL and Qdrant. It verified the protected entry, JWT sign-in, sourced dashboard, cited market reply, safety ticket creation and tracking, crop photo upload, and logout. Requests from a second farmer received HTTP 404 for the first farmer's image and ticket. The smoke test's records were removed afterward.
- Live Sarvam and Gemini calls and physical microphone or camera hardware were outside this run. Sign-in remains demo-token based, and assistant history stays in browser memory.
- The full backend regression run passed all 65 tests (22 assistant, 11 image, 12 voice, 8 handoff/safety, 1 PostgreSQL and 11 RAG).

## Deployment verification

- Docker Compose v2 validated the base configuration and AWS logging override. An image-build attempt could not connect to the Windows Docker engine pipe. Container builds, Compose startup and Docker volume persistence were not verified on this host. With Docker running, reproduce these checks with `docker compose build backend frontend`, `docker compose up --build --wait --wait-timeout 360` and `docker compose run --rm init`.
- All 65 backend tests and 10 Playwright tests passed. The native database re-import reported 983 duplicates, zero inserts and zero rejects. The Next.js production build and standalone build passed. A live native FastAPI and standalone Next.js smoke test verified liveness, dependency readiness, frontend access and JWT propagation through the proxy, including rejection of an unauthenticated request.
- Actionlint accepted the GitHub Actions workflow. Gitleaks passed on the staged repository snapshot, and the production npm audit reported zero vulnerabilities. Hosted CI and the Python advisory audit have not been verified locally.
- Terraform formatting, initialization with `-backend=false` and validation passed with Terraform 1.12.2 and the locked AWS provider. No AWS plan or apply was run and no cloud resources were created.
