"""Create a SQLAlchemy engine for the configured PostgreSQL database."""

import os

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine


def database_engine() -> Engine:
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("Set DATABASE_URL to the PostgreSQL SQLAlchemy connection URL.")
    return create_engine(url, pool_pre_ping=True)
