# Implementation Plan

- [x] Inspect workspace, brief, dataset README, CSV schemas, manifest, feed inventory, supplied evaluation rows and image samples.
- [x] Apply the PostgreSQL schema, verify all 17 imported tables, and test repeat ingestion, foreign keys, and database privacy.
- [x] Extract all 12 knowledge documents, OCR the scanned circular, and verify multilingual, version-aware Qdrant retrieval and citations.
- [ ] Deliver a Hindi market or order flow with structured evidence, safety validation, STT and TTS.
- [x] Implement all seven specialist agents, the LangGraph workflow, the independent response gate, and the authenticated text API.
- [x] Integrate JWT-scoped expert tickets, verify ticket row-level security, and test assignment, resolution and audit history. Prepare the dashboard API contracts.
- [ ] Complete multilingual voice, image quality and model integration, and responsive role dashboards.
- [ ] Dockerize and verify startup, then add CI, Terraform and cost estimates.
- [ ] Run all 54 evaluation cases and record actual outcomes.
- [ ] Verify a fresh clone and prepare the submission demo.

The service role must be separate from the database owner. Keep the fixed evaluation clock separate from real authentication and audit timestamps.
