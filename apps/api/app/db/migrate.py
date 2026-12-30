"""Tiny migration runner: applies db/migrations/*.sql in order, once each.

Run:  python -m app.db.migrate
It records applied files in the schema_migrations table, so it is safe to re-run.
"""
from pathlib import Path

import psycopg
from psycopg.rows import tuple_row

from app.core.config import get_settings

MIGRATIONS = Path(__file__).parent / "migrations"

# Any fixed number works; it just has to be the same for every process. While one
# process holds this lock, another one starting at the same moment waits for it.
SETUP_LOCK = 4721


def apply_pending(conn: psycopg.Connection) -> list[str]:
    """Apply new migration files inside the caller's transaction."""
    conn.execute("SELECT pg_advisory_xact_lock(%s)", (SETUP_LOCK,))
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations (name text PRIMARY KEY, applied_at timestamptz DEFAULT now())"
    )
    done = {r[0] for r in conn.cursor(row_factory=tuple_row).execute("SELECT name FROM schema_migrations")}
    applied_now: list[str] = []
    for f in sorted(MIGRATIONS.glob("*.sql")):
        if f.name in done:
            continue
        conn.execute(f.read_text(encoding="utf-8"))
        conn.execute("INSERT INTO schema_migrations (name) VALUES (%s)", (f.name,))
        applied_now.append(f.name)
    return applied_now


def migrate(database_url: str | None = None) -> list[str]:
    with psycopg.connect(database_url or get_settings().database_url, autocommit=False) as conn:
        applied_now = apply_pending(conn)
        conn.commit()
    return applied_now


if __name__ == "__main__":
    try:
        names = migrate()
    except psycopg.OperationalError as e:
        raise SystemExit(
            f"Could not connect to the database at DATABASE_URL.\n{e}\n"
            "If you use Docker: open Docker Desktop, wait for 'Engine running', then: docker compose up -d --wait db"
        )
    print("applied:", names or "nothing new")
