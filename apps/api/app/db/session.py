"""Database access with plain SQL via psycopg 3.

We deliberately use raw SQL instead of an ORM so every query is visible and
easy to learn from. `dict_row` makes each row come back as a Python dict.
"""
import os
from contextlib import contextmanager
from typing import Iterator

from pgvector.psycopg import register_vector
from psycopg import Connection
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app.core.config import get_settings

_pool: ConnectionPool | None = None


def _configure(conn: Connection) -> None:
    register_vector(conn)


def get_pool() -> ConnectionPool:
    global _pool
    if _pool is None:
        _pool = ConnectionPool(
            get_settings().database_url,
            min_size=1,
            # Serverless hosts start many small instances; keep each one's share of
            # the free database's connection limit small.
            max_size=10 if not os.environ.get("VERCEL") else 3,
            kwargs={"row_factory": dict_row, "connect_timeout": 10},
            timeout=15,  # fail with an error instead of hanging when the database is unreachable
            configure=_configure,
            open=True,
        )
    return _pool


@contextmanager
def tx() -> Iterator[Connection]:
    """One transaction: commits if the block succeeds, rolls back on any error."""
    with get_pool().connection() as conn:
        with conn.transaction():
            yield conn


def close_pool() -> None:
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None
