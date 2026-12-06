"""Parameterized dataset reads performed under transaction-local PostgreSQL RLS."""

import os
from contextlib import contextmanager

from sqlalchemy import MetaData, create_engine, select, text
from sqlalchemy.engine import Connection

from backend.database.connection import database_engine
from backend.database.models import TABLE_KEYS
from backend.orchestrator.state import Actor

READABLE_TABLES = tuple(TABLE_KEYS)


class ScopeDenied(Exception):
    pass


def assistant_engine():
    url = os.getenv("ASSISTANT_DATABASE_URL")
    return create_engine(url, pool_pre_ping=True) if url else database_engine()


class Database:
    def __init__(self, engine):
        self.engine = engine
        self.tables = MetaData()
        with self.engine.connect() as connection:
            connection.exec_driver_sql("SET LOCAL ROLE kisanvaani_assistant")
            self.tables.reflect(bind=connection, only=READABLE_TABLES, resolve_fks=False)

    @contextmanager
    def session(self, subject: str, *, write: bool = False):
        with (self.engine.begin() if write else self.engine.connect()) as connection:
            connection.exec_driver_sql("SET LOCAL ROLE kisanvaani_assistant")
            queries = Queries(connection, self.tables.tables)
            yield queries, queries.identify(subject)

    @contextmanager
    def public_session(self):
        with self.engine.connect() as connection:
            connection.exec_driver_sql("SET LOCAL ROLE kisanvaani_assistant")
            queries = PublicQueries(connection, self.tables.tables)
            queries._identity(Actor(subject="", role="guest"))
            yield queries


class Queries:
    def __init__(self, connection: Connection, tables):
        self.connection = connection
        self.tables = tables

    def _identity(self, actor: Actor):
        self.connection.execute(text("""
            SELECT set_config('kisanvaani.role', :role, true),
                   set_config('kisanvaani.subject', :subject, true),
                   set_config('kisanvaani.district', :district, true)
        """), {"role": actor.role, "subject": actor.subject, "district": actor.district or ""})

    def identify(self, subject: str) -> Actor:
        if subject.startswith("F"):
            actor = Actor(subject=subject, role="farmer")
            self._identity(actor)
            rows = self.rows("farmers", ("district", "preferred_language"), farmer_id=subject)
            if not rows:
                raise ScopeDenied
            actor = actor.model_copy(update={"district": rows[0]["district"],
                                              "language": rows[0]["preferred_language"]})
        else:
            rows = self.rows("staff", ("district", "role", "languages"), staff_id=subject)
            if not rows:
                raise ScopeDenied
            row = rows[0]
            actor = Actor(subject=subject, role=row["role"], district=row["district"],
                          language=row["languages"][0])
        self._identity(actor)
        return actor

    def rows(self, table: str, fields: tuple[str, ...], *, order: tuple[str, ...] = (),
             limit: int | None = None, **filters):
        columns = self.tables[table].c
        query = select(*(columns[name] for name in fields))
        for key, value in filters.items():
            query = query.where(columns[key] == value)
        for name in order:
            query = query.order_by(columns[name.removeprefix("-")].desc()
                                   if name.startswith("-") else columns[name].asc())
        if limit is not None:
            query = query.limit(limit)
        return [dict(row) for row in self.connection.execute(query).mappings()]

    def private_rows(self, actor: Actor, target: str | None, table: str, fields: tuple[str, ...], **kwargs):
        """Authorize the target before querying any private table and attach its owner."""
        if actor.role == "farmer":
            if target and target != actor.subject:
                raise ScopeDenied
            target = actor.subject
        elif actor.role != "field_officer" or not target:
            raise ScopeDenied
        if not self.rows("farmers", ("farmer_id",), farmer_id=target):
            raise ScopeDenied
        return self.rows(table, fields, farmer_id=target, **kwargs), target


class PublicQueries(Queries):
    TABLES = frozenset({"mandi_prices", "schemes", "glossary", "chemicals", "dose_limits"})

    def rows(self, table, fields, **kwargs):
        if table not in self.TABLES:
            raise ScopeDenied
        return super().rows(table, fields, **kwargs)

    def private_rows(self, *args, **kwargs):
        raise ScopeDenied
