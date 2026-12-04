"""Provision the read-only PostgreSQL role used by the assistant."""

from backend.database.connection import database_engine
from backend.database.assistant_queries import READABLE_TABLES


def main():
    engine = database_engine()
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("""
                DO $setup$
                BEGIN
                    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'kisanvaani_assistant') THEN
                        CREATE ROLE kisanvaani_assistant NOLOGIN NOSUPERUSER NOBYPASSRLS NOINHERIT;
                    END IF;
                    IF EXISTS (
                        SELECT FROM pg_roles WHERE rolname = 'kisanvaani_assistant'
                        AND (rolsuper OR rolbypassrls OR rolcanlogin OR rolcreaterole OR rolcreatedb OR rolinherit)
                    ) THEN RAISE EXCEPTION 'Unsafe assistant database role';
                    END IF;
                    IF EXISTS (
                        SELECT FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                        WHERE n.nspname = 'public' AND c.relrowsecurity
                        AND pg_has_role('kisanvaani_assistant', c.relowner, 'MEMBER')
                    ) THEN RAISE EXCEPTION 'Assistant database role can assume a private table owner';
                    END IF;
                END
                $setup$;
                GRANT USAGE ON SCHEMA public TO kisanvaani_assistant;
            """)
            tables = ", ".join(f"public.{name}" for name in READABLE_TABLES)
            connection.exec_driver_sql(f"GRANT SELECT ON {tables} TO kisanvaani_assistant")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
