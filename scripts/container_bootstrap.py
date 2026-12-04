"""Initialize the dataset or serve the API with isolated database credentials."""

import json
import os
import subprocess
import sys
import time

import httpx
import psycopg
from psycopg import sql
from sqlalchemy import URL

from backend.auth.tokens import signing_key

RUNTIME_ROLE = "kisanvaani_runtime"


def log(event, **fields):
    print(json.dumps(dict(event=event, **fields)), flush=True)


def password(name):
    value = os.environ.get(name, "")
    if len(value) < 16 or value.startswith("replace_"):
        raise ValueError(f"{name} requires a unique password of at least 16 characters")
    return value


def database_url(user, secret):
    return URL.create("postgresql+psycopg", username=user, password=secret,
                      host=os.getenv("POSTGRES_HOST", "postgres"),
                      database=os.getenv("POSTGRES_DB", "kisanvaani"))


def wait_qdrant(base):
    for _ in range(60):
        try:
            if httpx.get(base.rstrip("/") + "/readyz", timeout=2).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(2)
    raise RuntimeError("Qdrant did not become ready")


def run_step(module, env):
    log("initialize_step", module=module)
    # A failed driver traceback can contain SQL and inputs. Keep diagnostics scoped to the step.
    result = subprocess.run([sys.executable, "-m", module], env=env, stderr=subprocess.DEVNULL)
    if result.returncode != 0:
        raise RuntimeError(f"{module} failed (exit {result.returncode})")


def init():
    owner = password("POSTGRES_PASSWORD")
    runtime = password("APP_DB_PASSWORD")
    if owner == runtime:
        raise ValueError("Database owner and runtime require different passwords")
    url = database_url(os.getenv("POSTGRES_USER", "kisanvaani_owner"), owner)
    env = dict(os.environ, DATABASE_URL=url.render_as_string(hide_password=False))
    if os.getenv("ASSISTANT_RAG_ENABLED", "1") != "0":
        wait_qdrant(os.environ["QDRANT_URL"])
    with psycopg.connect(url.set(drivername="postgresql").render_as_string(hide_password=False),
                         autocommit=True, connect_timeout=5) as connection:
        connection.execute("SELECT pg_advisory_lock(517083475)")
        for module in ("initialize_db", "ingest_csv", "initialize_assistant", "initialize_handoff", "initialize_images"):
            run_step(f"scripts.{module}", env)
        role = connection.execute("""
            SELECT rolsuper OR rolbypassrls OR rolcreatedb OR rolcreaterole OR rolreplication OR rolinherit
            FROM pg_roles WHERE rolname = %s
        """, (RUNTIME_ROLE,)).fetchone()
        if role and role[0]:
            raise RuntimeError("Existing runtime role has excessive privileges")
        if not role:
            connection.execute(sql.SQL("CREATE ROLE {} LOGIN NOINHERIT").format(sql.Identifier(RUNTIME_ROLE)))
        connection.execute(sql.SQL("ALTER ROLE {} LOGIN PASSWORD {}").format(
            sql.Identifier(RUNTIME_ROLE), sql.Literal(runtime)))
        connection.execute(sql.SQL("GRANT kisanvaani_assistant TO {}").format(sql.Identifier(RUNTIME_ROLE)))
        if os.getenv("ASSISTANT_RAG_ENABLED", "1") != "0":
            run_step("scripts.ingest_documents", env)
    log("initialization_complete")


def serve():
    signing_key()
    secret = password("APP_DB_PASSWORD")
    os.environ["ASSISTANT_DATABASE_URL"] = database_url(RUNTIME_ROLE, secret).render_as_string(hide_password=False)
    log("starting_api")
    os.execv(sys.executable, [sys.executable, "-m", "uvicorn", "backend.gateway.main:app",
                             "--host", "0.0.0.0", "--port", "8000", "--no-access-log"])


def main():
    action = sys.argv[1] if len(sys.argv) == 2 else ""
    try:
        if action == "init":
            init()
        elif action == "serve":
            serve()
        else:
            raise ValueError("Choose init or serve")
    except (KeyError, ValueError, RuntimeError) as exc:
        log("startup_failed", stage=action, reason=str(exc))
        return 1
    except Exception as exc:
        log("startup_failed", stage=action, reason=type(exc).__name__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
