# Implementation Plan

- [x] Inspect workspace, brief, dataset README, CSV schemas, manifest, feed inventory, supplied evaluation rows and image samples.
- [x] Apply the PostgreSQL schema, verify all 17 imported tables, and test repeat ingestion, foreign keys, and database privacy.
- [x] Extract all 12 knowledge documents, OCR the scanned circular, and verify multilingual, version-aware Qdrant retrieval and citations.
- [x] Verify the Hindi market flow with live Sarvam STT/TTS and a synthesized question. The audit returned a cited Hindi answer with audio ready.
- [ ] Capture or attach reproducible evidence of a physical microphone run on the demo device. The final audit used a synthetic browser microphone and a separate synthesized input for the live Sarvam check.
- [x] Implement all seven specialist agents, the LangGraph workflow, the independent response gate, and the authenticated text API.
- [x] Integrate JWT-scoped expert tickets, verify ticket row-level security, and test assignment, resolution and audit history. Prepare the dashboard API contracts.
- [x] Implement the authenticated multilingual voice API, code-mixed handling, provider abstraction, safe playback and text fallback. Verify with mocked providers and live local HTTP.
- [x] Implement owner-scoped crop photo upload and history, deterministic retake checks, configurable vision observations, cited guidance, and the crop photo UI. Verify with mocked vision and live local HTTP.
- [x] Build and verify the farmer dashboard, role-scoped support views, browser recording and playback, and photo history.
- [x] Verify live Gemini on the supplied synthetic leaf. Field-photo diagnostics are outside the supplied fixture evaluation.
- [x] Add production images, repeatable Compose initialization, CI checks, validated AWS Terraform and a reference cost estimate.
- [x] Verify container build, full Compose startup, readiness and repeat initialization in hosted CI. [GitHub Actions run](https://github.com/roobinisupraja/kisanvaani-Roobini-supraja/actions/runs/47642370307)
- [ ] Verify Docker volume persistence across a full Compose restart on a Docker host. Native PostgreSQL and Qdrant restart checks passed during the audit.
- [x] Run all 54 evaluation cases and record actual outcomes.
- [x] Prepare the submission demo and rehearse the authenticated API workflow.
- [x] Rehearse farmer-to-expert escalation, owner resolution and role-scoped access in live browser profiles.
- [ ] Complete the documented fresh-clone startup on the demo Docker host. The audit verified fresh-clone Compose configuration, frontend dependency installation and production build.

The service role must be separate from the database owner. Keep the fixed evaluation clock separate from real authentication and audit timestamps.
