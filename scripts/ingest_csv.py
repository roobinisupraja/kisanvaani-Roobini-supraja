"""Load the original UTF-8 CSV tables and report each row's disposition."""

import argparse
import csv
import json
from dataclasses import asdict, dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from sqlalchemy import ARRAY, Boolean, Date, DateTime, Integer, Numeric, Table, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import Connection
from sqlalchemy.exc import DataError, IntegrityError

from backend.database.connection import database_engine
from backend.database.models import TABLE_KEYS, reflect_tables

DATA_ROOT = Path(__file__).resolve().parents[1] / "data/kisanvaani-data-pack/structured"


@dataclass
class Summary:
    table: str
    filename: str
    source_rows: int = 0
    inserted: int = 0
    duplicates: int = 0
    rejected: int = 0
    errors: list[str] = field(default_factory=list)


def convert(column, value: str):
    """Convert an original CSV field according to its PostgreSQL column type."""
    if not value.strip():
        if not column.nullable:
            raise ValueError("required value is blank")
        return None
    if isinstance(column.type, ARRAY):
        parts = [part.strip() for part in value.split("|")]
        if not all(parts):
            raise ValueError("empty list element")
        return parts
    if isinstance(column.type, DateTime):
        timestamp = datetime.fromisoformat(value)
        if timestamp.utcoffset() is None:
            raise ValueError("timestamp requires a timezone")
        return timestamp
    if isinstance(column.type, Date):
        return date.fromisoformat(value)
    if isinstance(column.type, Integer):
        return int(value)
    if isinstance(column.type, Numeric):
        number = Decimal(value)
        if not number.is_finite():
            raise ValueError("number must be finite")
        return number
    if isinstance(column.type, Boolean):
        options = {"yes": True, "no": False}
        if value not in options:
            raise ValueError("expected yes or no")
        return options[value]
    return value


def convert_row(table: Table, raw: dict) -> dict:
    if None in raw or any(value is None for value in raw.values()):
        raise ValueError("field count differs from header")
    row = {}
    for column in table.columns:
        try:
            row[column.name] = convert(column, raw[column.name])
        except (ValueError, InvalidOperation) as exc:
            raise ValueError(f"invalid field {column.name}") from exc
    return row


def ingest_table(connection: Connection, table: Table, source: Path) -> Summary:
    summary = Summary(table.name, source.name)
    keys = TABLE_KEYS[table.name]
    with source.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        if reader.fieldnames != list(table.columns.keys()):
            raise ValueError(f"{source.name}: unexpected CSV header")
        for raw in reader:
            summary.source_rows += 1
            try:
                row = convert_row(table, raw)
                with connection.begin_nested():
                    statement = (
                        insert(table).values(row).on_conflict_do_nothing(index_elements=keys)
                        .returning(table.c[keys[0]])
                    )
                    if connection.execute(statement).scalar_one_or_none() is not None:
                        summary.inserted += 1
                        continue
                    filters = [table.c[key] == row[key] for key in keys]
                    existing = connection.execute(select(table).where(*filters)).mappings().one()
                    if dict(existing) != row:
                        raise ValueError("primary key already exists with different values")
                    summary.duplicates += 1
            except (ValueError, IntegrityError, DataError) as exc:
                summary.rejected += 1
                if isinstance(exc, ValueError):
                    reason = str(exc)
                else:
                    diagnostic = getattr(exc.orig, "diag", None)
                    reason = getattr(diagnostic, "constraint_name", None) or type(exc).__name__
                summary.errors.append(f"line {reader.line_num}: {reason}")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DATA_ROOT)
    args = parser.parse_args()
    engine = database_engine()
    try:
        with engine.begin() as connection:
            metadata = reflect_tables(connection)
            reports = [ingest_table(connection, metadata.tables[name], args.source / f"{name}.csv")
                       for name in TABLE_KEYS]
    finally:
        engine.dispose()
    print(json.dumps([asdict(report) for report in reports], indent=2))
    return int(any(report.rejected for report in reports))


if __name__ == "__main__":
    raise SystemExit(main())
