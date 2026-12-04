"""Apply the repeatable owner-scoped crop image migration."""

from pathlib import Path

from backend.database.connection import database_engine

SCHEMA = Path(__file__).resolve().parents[1] / "backend/images/schema.sql"


def main():
    engine = database_engine()
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(SCHEMA.read_text(encoding="utf-8"))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
