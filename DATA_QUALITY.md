Data Quality Report
Scope and provenance
The project uses the supplied synthetic KrishiSathi data pack.
Farmers, staff, prices, loans, products, doses, and other records are
fictional test data. They must not be represented as live agricultural,
market, medical, or financial advice.

The fixed evaluation time is 2026-12-01 21:30:00 IST. Time-sensitive
checks should use this reference time so that evaluation results are
reproducible.
Structured data
Dataset size and import
- The supplied pack contains 17 CSV files and 983 data rows.
- The database import produced the expected 983 rows across 17 tables.
- A repeat import detected the same 983 records as duplicates, with
  zero additional inserts and zero rejects.
- Missing optional values are preserved as NULL; they are not
  silently converted to zero.
- A zero stock quantity is meaningful and must remain distinct from an
  unknown/missing stock value.
Table row counts
  Table                       Rows
  staff                         13
farmers                       40
mandi_prices                 364
msp_procurement                6
depots                         8
depot_inventory              120
orders                        80
cold_storage                   8
storage_bookings               2
loans                         32
ledger                       239
insurance_claims              13
schemes                        3
subsidy_applications           2
chemicals                      9
dose_limits                   12
glossary                      32
Total                983
Known issues and handling
  Source / field          Issue found             Handling
  staff.csv             Contains 13 staff       Retain the 13 supplied
records, while an       records. Do not
earlier project note    fabricate a missing
said 14.                staff member.

  prices_latest / Erode The Erode groundnut     Treat it as historical,
groundnut               record is dated 24      display its date, and
November and is stale   qualify freshness. Do
relative to the fixed   not present it as a
evaluation date.        live quote.

  Scanned drip-irrigation A 2025 scanned circular Retain the older
circular                is superseded by a 2026 circular for
circular. OCR also      audit/history only;
introduces noise.       exclude it from
current-policy answers.
Prefer the 2026 source.

  chemicals.csv         The alias lal dawa    Resolve aliases before
maps to a banned        generating advice and
chemical entry.         preserve the
prohibition. Do not
recommend the banned
product.

  Crop knowledge manifest Turmeric has no         Treat retrieval as
corresponding guide in  insufficient evidence
the supplied pack.      and escalate; do not
invent a
turmeric-specific
recommendation.

  Weather feed            Nashik forecast         Apply the
indicates 80% rain on 2 spraying/weather safety
December in the         check and communicate
synthetic feed.         the dated forecast with
its synthetic-feed
context.

  depot_inventory       115 restock-date values Preserve blanks as
are blank.              unknown. Do not infer a
restock date.

  Optional dates and      Some optional values    Store as NULL and
fields                  are absent.             explain when the
missing field affects
an answer.
msp_procurement       Procurement rates are   Preserve missing rates
missing for some        as NULL; do not
commodities.            substitute mandi prices
or cooperative rates.
Keep MSP procurement
distinct from other
price sources.
Knowledge documents and OCR
- The document collection contains 12 documents: 5 text PDFs, 1
  scanned PDF, 3 DOCX files, and 3 Markdown files.
- The collection languages are recorded as 10 English, 1 Hindi, and
  1 Marathi documents.
- The ingestion pipeline uses text extraction for digital documents
  and Tesseract OCR for the scanned PDF.
- The Qdrant collection contains 66 passages.
- OCR quality issues include fragmented Devanagari headings and
  character/noise distortions. The extractor joins broken lines where
  possible and retains manifest titles and source references to aid
  retrieval.
- Page references for PDFs are physical, one-based page numbers. DOCX
  and Markdown references use section-level references.
- Two passages originate from the archived OCR circular and should not
  be treated as current policy evidence.
Expert directory and escalation data
- The expert roster does not provide a complete availability schedule
  or district field for every expert.
- A blank district value is treated as no district restriction, not as
  proof of local presence.
- Matching uses the available language/domain information and a stable
  staff identifier for tie-breaking.
- No Marathi-language expert match was available in the supplied
  roster during the recorded checks. Marathi cases without a suitable
  match remain pending for manual follow-up rather than being assigned
  to an unsuitable expert.
Image fixtures and crop-photo evidence
- Supplied image fixtures are synthetic and support upload/workflow
  testing only.
- They do not establish real-world crop-disease recognition accuracy.
- Evaluation question Q036 lacks the required rust-photo fixture, so
  that case cannot be treated as a valid visual-accuracy test.
- The vision workflow is designed to report visible observations and
  uncertainty, ask follow-up questions, and escalate when evidence is
  insufficient. It must not turn uncertain visual signs into a
  definitive diagnosis or unsupported chemical recommendation.
Data-quality limitations
1. The pack is synthetic and does not represent live prices, weather,
   farmer records, expert availability, or current government schemes.
2. Some dates and rates are missing or stale; freshness must be visible
   in answers.
3. OCR-derived text can be noisy, particularly in scanned
   regional-language material.
4. The document set has limited regional-language coverage.
5. The expert roster has no Marathi match in the recorded test data.
6. Synthetic image fixtures do not validate performance on real farmer
   photographs.
These limitations should be surfaced to users whenever they materially
affect an answer.