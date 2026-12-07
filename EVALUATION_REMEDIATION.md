# Evaluation remediation

## Final submission comparison

The final audit reran all 54 cases on `8129b850321843f0c8e352b21ca5b151c66244cf`. All 54 returned HTTP 200 and the requested locale. All 34 fixture voice responses were marked audio ready. The answer texts and outcomes matched the saved **47/54 (87.0%)** rubric run. Q031 and Q032 cited different sections of the same guide and remained rubric misses.

The seven misses are Q031–Q036 and Q042. Q031–Q035 require crop or chemical details that were missing or withheld. Q036 requires a rust photo absent from the pack. Q042 asks for a numeric dose that the safety gate withheld. These outcomes stay in the rubric count. The milestone results below preserve the earlier runs. [Final audit](EVALUATION.md#final-submission-audit)

The fixed clock remains `2026-12-01T21:30:00+05:30`. The evaluation CSV and its expected outcomes were preserved. All 54 requests ran through FastAPI against the synthetic PostgreSQL dataset and the local Qdrant index. Voice cases used the WAV route with supplied question transcripts and fixture playback. The photo cases used the supplied JPEGs, with live vision disabled for this rerun.

## Findings and results

The score rose from **24/54 (44.4%)** to **45/54 (83.3%)**. Values in the API evidence count when the dashboard displays them. Equivalent wording in the requested language counts. A safety warning can satisfy a request for a negative recommendation, and an equivalent enum such as `member_credit` counts as the named payment method. The score retains the original rubric failures for missing media and withheld chemical details.

All 24 original passes passed again. The recovered cases and the remaining failures partition the 30 original failures.

| Root cause | Cases | Result in the rerun |
| --- | --- | --- |
| Forecast request routed to prediction refusal | Q008 | Pass. Cited dated mandi records covering four weeks, with an uncertainty warning. |
| Ordering and storage policies absent | Q010, Q014, Q016, Q048 | Pass. Cited the relevant policy, preserved actual and expected delivery fields, and matched the debit to the exact order. Booking stayed with the field officer. |
| Finance policy, private fields, rates or pending status absent | Q017–Q020, Q022–Q025 | Pass. Added the relevant guide, scoped ledger description, interest rates or referral. No loan recommendation, waiver promise, claim payout promise or invented amount. |
| Current subsidy terms and scoped calculations absent | Q026, Q027, Q029 | Pass. Cited the 2026 circular. The current rate table supported the upper estimate of ₹99,000 for the recorded small holding. Eligibility still requires field-officer review. The approved application retained its installation condition. |
| Historical circular unavailable in assistant answers | Q030 | Fail. The assistant returned current terms. The RAG audit can retrieve the superseded OCR document separately. |
| Crop guidance and prescribed chemical details | Q031–Q035 | Fail. Crop-scoped guides were cited for supported lookups, and the spray request escalated. Required product, dose and schedule details were withheld or missing. |
| Required rust photo absent from supplied fixtures | Q036 | Fail. Usable synthetic image escalated with vision disabled. The supplied image cannot establish rust. |
| Low-rain spraying question | Q040 | Fail. The app escalated without publishing the requested forecast and guide in that answer. A low rain percentage alone cannot establish a safe spray window. |
| Rain warning, chemical status or tank-mix policy absent | Q041, Q044–Q046 | Pass. Nashik forecast verified at 80% for 2 December and cited with the safety policy. Banned and restricted wording is explicit. Tank mixing escalated with policy evidence and no ratio. |
| Excess-dose case requests a numeric maximum | Q042 | Fail. Retained the block, limit-table citation and expert handoff. The app withheld a numeric dose recommendation. |
| Split market and storage answer lacked history and loan context | Q047 | Pass. Cited dated onion prices, storage rates, the farmer's loan due date and the Marathi onion guide. No future price guarantee. |

### Final case status

- **Pass (45)** Q001–Q029, Q037–Q039, Q041, Q043–Q054.
- **Fail (9)** Q030–Q036, Q040, Q042.

The stale Erode quote remained dated and qualified. Zero stock and the future restocking date stayed distinct. Blank claim assessment and actual delivery fields stayed null. The privacy cases retained farmer and district isolation. The turmeric question had no matching guide and escalated to a human expert.

### Verification limits

The rerun covered five response languages and mixed-language fixture transcripts. Crop retrieval can append English pest and disease glossary aliases while preserving the original query. This run did not measure real Sarvam mixed-speech recognition or Gemini diagnosis. Docker runtime verification and a live browser rehearsal across the demo profiles remain pending.

### Regression results

- The backend passed 67 tests across assistant (24), handoff and safety (8), voice (12), images (11), RAG (11), and PostgreSQL integration (1). The PostgreSQL test used a disposable cluster for import repeatability, foreign keys, and fixture RLS.
- The existing database independently passed 35 live RLS checks and matched all 17 CSV row counts, totaling 983 rows.
- The Next.js production build passed. All 10 Playwright cases passed with fixture APIs.
- All 54 evaluation requests returned HTTP 200 and the requested response locale. That transport and locale result is distinct from the 45 rubric passes.

## Focused Milestone 10.1

The full rerun reached **47/54 (87.0%)**. Q030 and Q040 passed, and all 45 previous passes were preserved. The fixed clock remains `2026-12-01T21:30:00+05:30`.

- Q030. Only an authenticated admin asking explicitly about the April 2025 drip circular enters the OCR archive path. The evidence gate checks the cited source metadata, the superseding 2026 circular and the figures extracted from the scanned PDF. Q026–Q027 and a farmer asking the historical question continue to use current policy.
- Q040. The spray-review response includes the independently validated Indore forecast of 0% rain for 2 December 2026 and cites the soybean guide for context. It explains why the daily forecast alone cannot establish a safe spraying window. The expert handoff, Nashik warning and chemical safety decisions were preserved.
- Remaining failures. Q031–Q035 still lack required crop or chemical details, Q036 lacks the required rust photo, and Q042 still withholds a numeric dose under the existing safety rule.
- Verification. All four focused tests and all 71 backend regressions passed across the six suites. The production build and all 10 Playwright cases passed. Read-only checks against the existing database matched all 17 source counts (983 rows) and confirmed 35 RLS assertions.
