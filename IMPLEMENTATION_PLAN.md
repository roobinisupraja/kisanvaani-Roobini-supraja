# Implementation Plan

- [x] Inspect workspace, brief, dataset README, CSV schemas, manifest, feed inventory, supplied evaluation rows and image samples.
- [x] Apply the PostgreSQL schema, verify all 17 imported tables, and test repeat ingestion, foreign keys, and database privacy.
- [x] Extract all 12 knowledge documents, OCR the scanned circular, and verify multilingual, version-aware Qdrant retrieval and citations.
- [ ] Verify the Hindi market or order flow with a real recording and live STT/TTS. The flow and safety checks pass with mocked providers.
- [x] Implement all seven specialist agents, the LangGraph workflow, the independent response gate, and the authenticated text API.
- [x] Integrate JWT-scoped expert tickets, verify ticket row-level security, and test assignment, resolution and audit history. Prepare the dashboard API contracts.
- [x] Implement the authenticated multilingual voice API, code-mixed handling, provider abstraction, safe playback and text fallback. Verify with mocked providers and live local HTTP.
- [x] Implement owner-scoped crop photo upload and history, deterministic retake checks, configurable vision observations, cited guidance, and the crop photo UI. Verify with mocked vision and live local HTTP.
- [x] Build and verify the farmer dashboard, role-scoped support views, browser recording and playback, and photo history.
- [x] Verify live Gemini on the supplied synthetic leaf. Field-photo diagnostics are outside the supplied fixture evaluation.
- [x] Add production images, repeatable Compose initialization, CI checks, validated AWS Terraform and a reference cost estimate.
- [ ] Verify full container startup and volume persistence on a host with a running Docker engine. Observe a hosted CI run before deployment.
- [x] Run all 54 evaluation cases and record actual outcomes.
- [x] Prepare the submission demo and rehearse the authenticated API workflow.
- [ ] Rehearse across all live browser profiles and verify a fresh clone on a Docker host.

The service role must be separate from the database owner. Keep the fixed evaluation clock separate from real authentication and audit timestamps.
