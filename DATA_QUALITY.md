# Data Quality

The supplied dataset is synthetic and is preserved as supplied. The evaluation clock is `2026-12-01T21:30:00+05:30`.

| Source | Finding | Disposition |
| --- | --- | --- |
| `staff.csv` | 13 rows are present. The pack README describes 14. | Retain the supplied rows. Do not create an account to match the README. |
| `prices_latest.json` | The Erode groundnut record is dated 24 November and carries the stale marker. | Retain for historical use. Market integration must qualify its date and freshness. |
| `knowledge/manifest.csv` | The 2025 drip circular is scanned and superseded by the 2026 circular. | Keep both files. OCR the archived copy and exclude it from active answers about current policy. |
| `chemicals.csv` | The alias list includes the banned-product alias `lal dawa`. | Retain the UTF-8 aliases as an array. Safety integration must resolve aliases before advice. |
| `knowledge/manifest.csv` | Crop guidance omits turmeric. | Escalate unsupported turmeric disease questions when the assistant is integrated. |
| `feeds/weather/nashik.json` | The 2 December forecast contains 80% rain probability. | Retain the forecast. The spraying safety service must check it. |
| `depot_inventory.csv` | Restock dates are blank for 115 rows. Zero-stock rows can have future restock dates. | Store blank dates as NULL and retain zero stock as a meaningful value. |
| `orders.csv`, `insurance_claims.csv`, `subsidy_applications.csv`, `ledger.csv` | Delivery dates, claim assessments, subsidy disbursements and ledger references may be absent. | Store blank optional fields as NULL. Preserve blank versus zero. |
| `msp_procurement.csv` | Several commodities lack a cooperative procurement rate. | Preserve NULL for the absent rates. Keep synthetic MSP and cooperative rates separate. |

The live PostgreSQL audit matched each table's row count to its source CSV. The data validation script returned two warnings for the stale Erode price and archived drip circular, and no errors. The importer reports malformed rows, violated database constraints and conflicting primary keys by filename and line number.

## Knowledge extraction

The final audit imported 983 rows across 17 tables, with zero rejects. A repeat import found 983 exact duplicates and inserted zero rows. The PostgreSQL integration test passed foreign-key and role-scoped RLS checks. Qdrant indexed 66 passages from 12 documents, retained all 66 on repeat ingestion, and reopened with all 66 after a native process restart. These persistence checks used native services.

- The 2026 drip circular's rate table is read from its cited section and checked independently before numeric fields enter the response. An upper estimate combines those rates with the requested acreage and the farmer's scoped holding record. It does not establish an entitlement. Archived OCR remains available through the RAG audit path.
- Ledger descriptions can contain the only recorded payment-status wording. Scoped ledger answers retain that wording without treating a blank reference as a payment status. An order-linked debit still requires the exact order reference.

- The manifest matched all 12 discovered documents. The corpus contains five text PDFs, one scanned PDF, three DOCX files and three Markdown files. Ten documents are English, one Hindi, and one Marathi.
- The 2025 drip circular has no searchable text layer. Tesseract recovered its title and key passages from page 1. Scan noise produced stray characters and some distorted words. The OCR excerpts carry an extraction-method label and are available only through explicit audit retrieval. Use the source image when exact wording matters.
- Some Devanagari PDF headings contain joined words because of the PDF text layout. The extractor preserves the text as supplied, joins consecutive heading lines, and retains the manifest title. The affected documents were retained and retrieval was verified with the English crop query examples.
- PDF page numbers are physical, one-based pages. DOCX and Markdown are cited by section because those formats do not provide stable page numbers.

## Expert assignment

The supplied staff records contain expert domains and supported languages. They have no availability schedule and leave the experts' district field blank. Matching treats blank as no district restriction, requires the recorded language and domain, and orders equally suitable candidates by staff ID. No expert in the supplied records lists Marathi. Marathi tickets therefore remain pending unless the staff data gains a qualified match. The original staff CSV is preserved.

## Photo fixtures

The clear synthetic leaf passed the deterministic quality gate. The blurry and dark fixtures were flagged for retake. Generated white, gray and small PNGs exercised overexposure, visibility and resolution checks. These fixtures test the upload and quality boundaries. They provide no evidence of real-world crop or disease recognition accuracy.

Q036 requires a rust photo, which is absent from the supplied pack. The final evaluation used the synthetic leaf with vision disabled, and the app escalated the case.
