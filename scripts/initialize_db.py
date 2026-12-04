"""Initialize the dataset schema using the PostgreSQL owner connection."""

from pathlib import Path

from backend.database.connection import database_engine

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    engine = database_engine()
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql((ROOT / "backend/database/schema.sql").read_text(encoding="utf-8"))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
