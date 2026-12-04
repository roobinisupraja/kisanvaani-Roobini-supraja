# Implementation Plan

- [x] Inspect workspace, brief, dataset README, CSV schemas, manifest, feed inventory, supplied evaluation rows and image samples.
- [ ] Finish foundation. Apply the PostgreSQL schema, ingest and re-ingest all tables, and verify constraints and data quality findings. Schema and importer are drafted.
- [ ] Extract document text and OCR the scanned PDF. Index current versions for multilingual retrieval.
- [ ] Deliver a Hindi market or order flow with structured evidence, safety validation, STT and TTS.
- [ ] Implement all seven specialist agents and independent safety validation.
- [ ] Integrate JWT roles, verify database row-level security, and implement expert tickets.
- [ ] Complete multilingual voice, image quality and model integration, and responsive role dashboards.
- [ ] Dockerize and verify startup, then add CI, Terraform and cost estimates.
- [ ] Run all 54 evaluation cases and record actual outcomes.
- [ ] Verify a fresh clone and prepare the submission demo.

The service role must be separate from the database owner. Keep the fixed evaluation clock separate from real authentication and audit timestamps.
