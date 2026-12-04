# AI Usage Log

- Initial review and scaffold. Codex inspected the assignment, created the directory scaffold, and verified the Next.js production build.
- 4 December 2026. Codex inspected the dataset and generated the PostgreSQL schema, repeatable importer, audit script, checklist, and database CI test. The staff count was corrected to 13 based on the actual CSV. PowerShell verified 983 rows against the schema's required fields, scalar types, primary keys and foreign keys. SHA-256 checks matched all 44 extracted files with the source ZIP. Python and PostgreSQL execution remain pending on this host.
- 4 December 2026. Codex configured the local environment connection and ran the PostgreSQL schema, validation and imports. A fresh-schema test caught incorrect insert counts with the installed database driver. Codex switched insert detection to PostgreSQL's RETURNING result and reran the integration test, including foreign-key and private-row checks. Live counts matched all 17 CSVs.
