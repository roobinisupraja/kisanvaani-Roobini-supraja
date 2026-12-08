Evaluation Report
1. Evaluation setup
- Evaluation clock: 2026-12-01T21:30:00+05:30
- Data: supplied synthetic KrishiSathi data pack and knowledge
  documents.
- Final audit commit recorded in the audit material:
  8129b850321843f0c8e352b21ca5b151c66244cf
- Results below are tied to their recorded run and test scope. They
  are not interchangeable totals.
The dataset is synthetic. Evaluation results demonstrate behavior
against the supplied fixtures and test environment, not production
accuracy or live agricultural advice.
2. Final submission audit --- 7 December 2026
The final audit recorded:
  Area                                Result
  Backend automated tests             76 passed across
assistant/session, handoff/safety,
voice, image, RAG/OCR, and
PostgreSQL/RLS coverage

  Browser tests                       18 Playwright tests passed
using fixture APIs

  TypeScript                          Passed

  Next.js production build            Passed

  Fixed evaluation set                47/54

  Database                            983 rows across 17 tables; repeat
import produced 983 duplicates,
zero new inserts, zero rejects

  Qdrant                              66 passages from 12 documents;
re-ingestion and native restart
checks passed

  HTTP evaluation                     54/54 requests returned HTTP 200
and the requested locale

  Voice fixture checks                34/34 fixture voice-audio checks
returned audio-ready results

  Live speech probe                   One live Sarvam Hindi round-trip
returned a Hindi answer with
citation and generated audio
Hosted CI                           Hosted workflow built and started
the Compose stack, checked
readiness/frontend HTTP, and reran
initialization
The hosted CI result is distinct from local Windows Docker testing.
Local Docker volume persistence was not verified because the local
Windows Docker CLI/engine was unavailable during the recorded checks.
3. Evaluation score and remaining misses
The final recorded score was 47/54 (approximately 87%).

The audit identifies remaining misses in Q031--Q036 and Q042: -
Q031--Q035 and Q036 remain evaluation misses. - Q036 is affected by the
absence of the required rust-photo fixture; it should not be interpreted
as a valid visual-accuracy measurement. - Q042 was withheld under the
safety rule because the evidence did not support providing the requested
dose.

The score reflects the fixed synthetic evaluation set. A withheld answer
can be the safer behavior even when it is counted as a rubric miss.
Historical milestone results
  Milestone                          Recorded result Context
  Baseline                                     24/54 Initial evaluation
before the major
routing/evidence
corrections

  Milestone 10                                 45/54 Intermediate result;
nine misses recorded
at that stage

  Milestone 10.1 /                             47/54 Improved result;
later milestone                                    seven misses remained
Final audit, 7 Dec                           47/54 Same score reported
in the final
submission audit
Do not combine the test counts from different milestones into one total.
The final audit and later README verification run used different test
selections.
4. Backend and domain coverage
The final audit's 76 backend tests covered: - Assistant routing and
session behavior. - Specialist handoff and safety policy. - Voice
request handling and audio processing. - Crop-image upload and
vision-adapter behavior. - RAG retrieval and OCR/document ingestion. -
PostgreSQL persistence, ownership, and row-level security.

Earlier milestone notes separately report 71 backend tests, including 24
assistant, 11 RAG, 8 handoff/safety, 12 voice, 11 image, and 1
PostgreSQL test. Those are historical scope counts, not an additional 71
tests to add to the final 76.

The fixed 54-question diagnostic was also classified by outcome as: - 25
answers, - 10 caveats, - 9 escalations, - 10 rejections.

These categories describe the diagnostic response handling and should
not be mistaken for separate pass counts.
5. Language and voice checks
- The fixed HTTP evaluation recorded 54/54 successful HTTP
  responses with the requested locale.
- Fixture voice checks recorded 34/34 audio-ready responses.
- The final audit recorded one live Sarvam Hindi speech round-trip
  using a synthesized public-market question. It returned a Hindi
  answer, citation, and generated audio.
- A separate earlier live probe found that a mixed Hindi clip did not
  consistently preserve English terms as Latin-script strings.
- Most multilingual browser and backend coverage used fixtures/mocks.
  The single live Hindi probe does not establish accuracy for all
  supported languages, accents, code-switching patterns, or noisy
  outdoor recordings.
- Physical microphone testing was not repeated in the final audit.
6. RAG, documents, and retrieval
- The knowledge collection contains 12 documents and 66 indexed
  passages.
- Embeddings use multilingual E5-small with 384 dimensions.
- OCR is used for the scanned document; the archived 2025 circular is
  retained for historical/audit context and should not outrank the
  superseding 2026 circular.
- Re-ingestion and native restart checks were recorded as successful.
- Retrieval tests include cross-language and metadata-filtered
  retrieval.
- A turmeric-filtered query did not have sufficient supporting
  evidence because the supplied manifest has no turmeric guide. The
  correct behavior is to state the evidence gap and escalate rather
  than invent a recommendation.
- Crop/source filters matter: answers should use the relevant crop and
  source context rather than relying on a superficially similar
  passage.
7. Database, persistence, and access control
- PostgreSQL contains 17 tables and 983 imported rows.
- Repeat import was idempotent: 983 duplicate records detected, zero
  additional inserts, zero rejects.
- Foreign-key and row-level security checks passed in the recorded
  database audit.
- A native restart preserved records and ticket data.
- Role isolation tests covered farmer ownership, officer district
  scope, and expert escalation boundaries.
- Blank optional values remain NULL; they are not converted to zero.
- The supplied data's 13 staff rows were retained as-is.
8. Crop-photo workflow
- Automated tests cover upload validation, adapter behavior,
  structured observations, and safe response handling.
- A separate live Gemini adapter probe returned HTTP 200 in the
  recorded isolated test. Another app-level probe produced uncertain
  leaf-spot observations and created an expert ticket.
- Most image tests used mocked Gemini HTTP responses. These checks
  establish integration behavior, not field-level diagnostic accuracy.
- Physical camera testing was not performed in the final audit.
- The workflow intentionally distinguishes visible observations from
  possible causes and uncertainty. It should not provide a definitive
  disease diagnosis or pesticide recommendation when evidence is
  insufficient.
9. Frontend and browser checks
- Final audit: 18 Playwright tests passed using fixture APIs.
- TypeScript and the Next.js production build passed.
- Earlier milestone records reported 10 Playwright checks; this is a
  historical smaller test scope.
- The README update on 8 December documented separate frontend/backend
  startup and the native backend port 8010.
- The README update's own verification run reported 41 backend tests
  passed and 53 opt-in tests skipped, with /healthz and /readyz
  returning HTTP 200 on port 8010.
- That 8 December README run is not a replacement for, or an additive
  total to, the 7 December final audit's 76 backend tests. It used a
  different test selection.
10. Safety, privacy, and security
The recorded checks cover: - Role-based data isolation and PostgreSQL
row-level security. - Expert escalation when evidence or a suitable
expert match is unavailable. - Withholding unsupported chemical-dose or
spraying recommendations. - Preserving the distinction between unknown
values and zero. - Avoiding unsupported crop diagnoses from uncertain
image observations. - A staged-snapshot Gitleaks check reported no
detected secrets. - An npm audit reported zero vulnerabilities in the
checked dependency set.

These checks are bounded by the tested code, fixtures, and snapshot.
They do not constitute a full independent security audit or a guarantee
of production security.
11. CI, Docker, and Terraform
- The hosted CI run recorded in the final audit built and started the
  Docker Compose stack, checked service readiness/frontend HTTP, and
  reran initialization.
- Local Windows Docker Engine access was unavailable during local
  checks; local Docker volume persistence therefore remains
  unverified.
- Terraform formatting, initialization, and validation were recorded
  as passing.
- No Terraform plan/apply or AWS resource deployment was performed. Do
  not describe cloud infrastructure as deployed.
- The project includes deployment scaffolding, but the audit does not
  establish production deployment or production-scale resilience.
12. Performance and cost limitations
- Performance measurements in the audit are local test-environment
  measurements and should not be generalized to production latency.
- Provider latency, quotas, and availability can vary.
- No verified production cost-per-question measurement is established
  by the available audit notes. Any cost estimate should be labelled
  as an estimate and should state the assumed model, token/audio/image
  usage, and provider pricing date.
13. Known limitations and next verification steps
1. Resolve or explicitly retain the seven fixed-evaluation misses; do
   not hide Q042's safety-driven withholding.
2. Add the missing Q036 rust-photo fixture before treating that case as
   a visual evaluation.
3. Expand live speech testing across languages, mixed speech, accents,
   and noisy environments.
4. Test with a physical microphone and camera.
5. Verify local Docker volume persistence on a machine with Docker
   Engine available.
6. If deployment is pursued, run and review a Terraform plan before any
   apply; no AWS deployment is claimed here.
7. Expand regional-language document coverage and improve OCR review
   for scanned material.
8. Add a suitable Marathi expert fixture or clearly retain pending
   escalation behavior.
9. Add a reproducible, dated cost-per-question estimate if the
   submission requires it.
14. Reproducibility notes
Use the fixed evaluation timestamp 2026-12-01T21:30:00+05:30 and the
supplied synthetic data pack. Record the exact commit, test command,
selected test scope, environment, and whether provider calls are live or
mocked for every future run. Do not compare scores or test totals
without checking that the evaluation set and test selection are the
same.