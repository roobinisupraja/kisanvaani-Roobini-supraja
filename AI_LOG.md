AI Usage Log
This log records AI-assisted work, the tasks delegated to AI tools,
observed errors, and the human corrections or verification performed.
Entries are chronological; early blockers are retained as historical
notes rather than presented as current status.
4 December 2026 --- Data inspection and database foundation
- Used AI assistance to inspect the supplied data pack, draft the
  PostgreSQL schema and CSV ingestion/validation scripts, and identify
  data-quality issues.
- The initial staff count was described inconsistently in project
  notes. Inspection of the supplied staff.csv confirmed 13
  records, and the supplied data was retained rather than inventing
  a fourteenth staff member.
- A PowerShell validation pass reported 983 CSV rows across 17
  files and produced file-hash evidence.
- Early notes recorded that Python/PostgreSQL execution was still
  pending on that host. This was a temporary milestone status; later
  entries document successful PostgreSQL schema creation, import, and
  validation.
4 December 2026 --- PostgreSQL import and validation
- Used AI assistance to refine the schema and import scripts,
  including a correction to use RETURNING where generated database
  identifiers were needed.
- Created the 17-table schema and imported the supplied dataset.
- Verified the expected 983 rows across the tables. A repeat
  import was idempotent: the existing 983 rows were detected as
  duplicates, with no additional inserts or rejects.
- Preserved meaningful NULL values rather than converting missing
  information to zero.
4 December 2026 --- Document ingestion, OCR, embeddings, and Qdrant
- Used AI assistance to build the document extraction and retrieval
  pipeline.
- The pipeline handled text PDFs, DOCX, Markdown, and a scanned PDF
  using Tesseract OCR; generated multilingual E5-small embeddings (384
  dimensions); and indexed the extracted passages in Qdrant.
- The indexed knowledge set contained 12 documents and 66
  passages.
- OCR review identified fragmented Devanagari headings and noisy text
  in the scanned circular. The affected material was retained with
  quality caveats and treated as archived/audit material where
  appropriate, not as current policy.
- Corrected test cleanup and extraction-path issues discovered during
  implementation.
4 December 2026 --- Agents, orchestration, authentication, and assistant routing
- Used AI assistance to implement specialist-agent routing and the
  LangGraph orchestration flow, including crop health, inputs,
  weather, market, supply chain, finance, schemes, and safety-related
  handling.
- Added JWT-based API authentication and role-aware access checks.
- Initial tests exposed routing gaps involving Tamil/Marathi insurance
  queries, chemical aliases, dose expressions, and order references.
  These were corrected through targeted changes and tests.
- Retained the policy that the assistant must not invent chemical
  doses or provide unsupported spraying instructions.
4 December 2026 --- Human handoff, audit trail, and access controls
- Used AI assistance to implement expert handoff, ticket APIs, audit
  events, and PostgreSQL row-level security checks.
- Testing showed that the available expert roster did not contain a
  Marathi-language match. The system was kept honest: unmatched
  tickets remain pending rather than being assigned to an unsuitable
  expert.
- Verified role isolation and ownership boundaries in the available
  test environment.
4 December 2026 --- Voice pipeline
- Used AI assistance to integrate the Sarvam speech API path and
  browser audio capture/playback.
- Early milestone tests used mocked or synthetic audio; they did not
  establish real-world microphone accuracy.
- Later work added chunking for longer audio, playback handling, and
  clearer UI error reporting. A later live Hindi round-trip is
  recorded under 7 December.
4 December 2026 --- Crop-photo workflow
- Used AI assistance to build the image-upload and Gemini vision
  adapter.
- Constrained the vision response to visible observations and
  uncertainty rather than presenting a definitive disease diagnosis.
- Early tests used mocked Gemini HTTP responses. A separate live
  adapter probe was performed later; it does not establish broad field
  accuracy.
- Preserved expert escalation when the evidence is insufficient.
4 December 2026 --- Dashboard and browser workflow
- Used AI assistance to develop the Next.js dashboard and browser
  workflows.
- A logout/route-announcer issue was found and corrected.
- Browser checks covered role-specific views and cross-farmer access
  attempts using test fixtures.
4 December 2026 --- Deployment and infrastructure
- Used AI assistance to draft Dockerfiles, Docker Compose
  configuration, readiness checks, CI workflow configuration, and
  AWS/Terraform scaffolding.
- Local Windows Docker Engine access was unavailable during the local
  checks, so local Docker volume persistence was not claimed as
  verified.
- Terraform formatting and validation were checked; no cloud
  infrastructure was applied.
5 December 2026 --- Evaluation and response corrections
- Used AI assistance to run and interpret the fixed evaluation set.
- Early evaluation surfaced 30 baseline failures, including policy
  citation gaps and subsidy-figure handling. The response logic and
  evidence handling were refined.
- A fixed evaluation timestamp was used to keep time-sensitive answers
  reproducible.
- Console encoding issues affected the display of non-Latin text;
  output handling was corrected to preserve Unicode.
- Incorrect delivery phrasing and an unrelated election question were
  identified and corrected.
- The system continued to withhold chemical advice when the available
  evidence did not support a safe answer.
5 December 2026 --- OCR, weather safety, and milestone evaluation
- Further OCR and weather/spraying-safety checks were added.
- A later milestone evaluation reached 47/54. The earlier
  milestone result of 45/54 is retained in EVALUATION.md as
  historical progress.
- At that milestone, the recorded test scope included 71 backend tests
  and 10 Playwright checks, along with TypeScript and production-build
  checks.
7 December 2026 --- Final submission audit
- Final audit commit recorded in the evaluation material:
  8129b850321843f0c8e352b21ca5b151c66244cf.
- The audit reported 76 backend tests passed and 18 Playwright tests
  passed; TypeScript and the Next.js production build also passed.
- The audit reported a 47/54 evaluation result.
- A live Sarvam Hindi speech round-trip returned a Hindi answer with
  citation and generated audio. This is a single live probe, not proof
  of accuracy across all languages, accents, or noisy field
  conditions.
- Hosted CI built and started the Compose stack and checked readiness.
  Local Windows Docker volume persistence remained unverified.
- Physical microphone and camera testing remained open.
- A Chromium runtime log ignore rule was added, and the demo sign-in
  path was made accessible from the Support/Profile area.
8 December 2026 --- Documentation and final verification notes
- Updated the root README to document the architecture, supported
  workflows, Windows setup, environment variables, separate service
  startup, and the native backend port 8010.
- The README update reported 41 backend tests passed and 53 opt-in
  tests skipped in that specific run, with /healthz and /readyz
  returning HTTP 200 on port 8010.
- This README verification run has a different test selection from the
  7 December final audit. The counts are intentionally not merged into
  a single total; see EVALUATION.md for scope and chronology.
- Physical microphone/camera behavior, provider quotas/availability
  beyond the recorded probes, and local Docker volume persistence
  remain limitations to disclose.