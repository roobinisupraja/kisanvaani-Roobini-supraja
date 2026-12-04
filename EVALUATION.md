# Evaluation

The evaluation clock is `2026-12-01T21:30:00+05:30`.

The supplied evaluation set contains 54 cases. No assistant evaluation cases have been executed yet. Application-level correctness, language, citations, safety and escalation results are pending.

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
