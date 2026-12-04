"""Exercise repeat imports and private-row policies on a disposable PostgreSQL database."""

import os
import unittest
from pathlib import Path

from sqlalchemy import text

from backend.database.connection import database_engine
from backend.database.models import TABLE_KEYS, reflect_tables
from scripts.ingest_csv import DATA_ROOT, ingest_table

SCHEMA = Path(__file__).resolve().parents[2] / "backend/database/schema.sql"


@unittest.skipUnless(os.getenv("RUN_POSTGRES_TESTS") == "1", "requires disposable PostgreSQL")
class IngestionTests(unittest.TestCase):
    def test_ingestion_and_access(self):
        engine = database_engine()
        try:
            with engine.connect() as connection, connection.begin() as transaction:
                connection.exec_driver_sql(SCHEMA.read_text(encoding="utf-8"))
                metadata = reflect_tables(connection)
                total = 0
                for name in TABLE_KEYS:
                    table = metadata.tables[name]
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

                connection.exec_driver_sql("CREATE ROLE kisanvaani_test_reader NOLOGIN")
                connection.exec_driver_sql("GRANT USAGE ON SCHEMA public TO kisanvaani_test_reader")
                connection.exec_driver_sql("GRANT SELECT ON farmers, orders TO kisanvaani_test_reader")
                connection.exec_driver_sql("SET LOCAL ROLE kisanvaani_test_reader")

                def identity(role, subject="", district=""):
                    connection.execute(text("""
                        SELECT set_config('kisanvaani.role', :role, true),
                               set_config('kisanvaani.subject', :subject, true),
                               set_config('kisanvaani.district', :district, true)
                    """), dict(role=role, subject=subject, district=district))

                def order_owners():
                    return set(connection.execute(text("SELECT farmer_id FROM orders")).scalars())

                self.assertEqual(order_owners(), set())
                identity("farmer", "F0001")
                self.assertEqual(order_owners(), {"F0001"})
                identity("field_officer", "S001", "Indore")
                districts = set(connection.execute(text("""
                    SELECT DISTINCT farmers.district
                    FROM orders JOIN farmers USING (farmer_id)
                """)).scalars())
                self.assertEqual(districts, {"Indore"})
                for role in ("expert", "admin"):
                    identity(role)
                    self.assertEqual(order_owners(), set())
                transaction.rollback()
        finally:
            engine.dispose()
