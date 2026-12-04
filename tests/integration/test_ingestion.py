"""Exercise repeat imports and private-row policies on a disposable PostgreSQL database."""

import os
import unittest
from pathlib import Path
from uuid import uuid4

from sqlalchemy import MetaData, select, text
from sqlalchemy.exc import IntegrityError

from backend.database.connection import database_engine
from backend.database.models import TABLE_KEYS
from scripts.ingest_csv import DATA_ROOT, ingest_table

SCHEMA = Path(__file__).resolve().parents[2] / "backend/database/schema.sql"
PRIVATE_TABLES = (
    "farmers", "orders", "loans", "ledger", "insurance_claims",
    "subsidy_applications", "storage_bookings",
)


@unittest.skipUnless(os.getenv("RUN_POSTGRES_TESTS") == "1", "requires PostgreSQL")
class IngestionTests(unittest.TestCase):
    def test_ingestion_and_access(self):
        engine = database_engine()
        try:
            with engine.connect() as connection:
                # Closing the connection rolls back the fixtures, schema and role.
                suffix = uuid4().hex
                schema = f"test_ingestion_{suffix}"
                reader = f"test_reader_{suffix}"
                connection.exec_driver_sql(f"CREATE SCHEMA {schema}")
                connection.exec_driver_sql(f"SET LOCAL search_path TO {schema}")
                connection.exec_driver_sql(SCHEMA.read_text(encoding="utf-8"))
                metadata = MetaData()
                metadata.reflect(bind=connection, schema=schema, only=list(TABLE_KEYS))
                tables = {table.name: table for table in metadata.tables.values()}
                total = 0
                for name in TABLE_KEYS:
                    table = tables[name]
                    path = DATA_ROOT / f"{name}.csv"
                    first = ingest_table(connection, table, path)
                    self.assertEqual(first.rejected, 0, first.errors)
                    self.assertEqual(first.inserted, first.source_rows)
                    total += first.inserted
                    repeat = ingest_table(connection, table, path)
                    self.assertEqual(repeat.inserted, 0)
                    self.assertEqual(repeat.duplicates, first.inserted)
                    self.assertEqual(repeat.rejected, 0, repeat.errors)
                self.assertEqual(total, 983)

                foreign_keys_checked = 0
                for table in metadata.tables.values():
                    for foreign_key in table.foreign_keys:
                        with self.subTest(foreign_key=foreign_key.constraint.name):
                            first_row = connection.execute(select(table).limit(1)).mappings().one()
                            key = [column == first_row[column.name] for column in table.primary_key]
                            with self.assertRaises(IntegrityError) as error, connection.begin_nested():
                                connection.execute(table.update().where(*key).values(
                                    {foreign_key.parent.name: "missing-integration-test-parent"}
                                ))
                            self.assertEqual(error.exception.orig.sqlstate, "23503")
                            self.assertEqual(error.exception.orig.diag.constraint_name,
                                             foreign_key.constraint.name)
                            foreign_keys_checked += 1
                self.assertEqual(foreign_keys_checked, 12)

                district_farmers = set(connection.execute(text(
                    "SELECT farmer_id FROM farmers WHERE district = 'Indore'"
                )).scalars())
                owners = {
                    name: set(connection.execute(select(tables[name].c.farmer_id)).scalars())
                    for name in PRIVATE_TABLES
                }
                connection.exec_driver_sql(f"CREATE ROLE {reader} NOLOGIN")
                connection.exec_driver_sql(f"GRANT USAGE ON SCHEMA {schema} TO {reader}")
                connection.exec_driver_sql(f"GRANT SELECT ON {', '.join(PRIVATE_TABLES)} TO {reader}")
                connection.exec_driver_sql(f"SET LOCAL ROLE {reader}")

                def identity(role, subject="", district=""):
                    connection.execute(text("""
                        SELECT set_config('kisanvaani.role', :role, true),
                               set_config('kisanvaani.subject', :subject, true),
                               set_config('kisanvaani.district', :district, true)
                    """), dict(role=role, subject=subject, district=district))

                def check_scope(allowed):
                    for name in PRIVATE_TABLES:
                        with self.subTest(private_table=name):
                            actual = set(connection.execute(
                                select(tables[name].c.farmer_id)
                            ).scalars())
                            self.assertEqual(actual, owners[name] & allowed)

                check_scope(set())
                identity("farmer", "F0001")
                check_scope({"F0001"})
                identity("field_officer", "S001", "Indore")
                check_scope(district_farmers)
                for role in ("expert", "admin"):
                    identity(role)
                    check_scope(set())
        finally:
            engine.dispose()
