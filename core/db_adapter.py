#!/usr/bin/env python3
"""Pluggable storage backend adapter for SQLite (default) and optional PostgreSQL.

Zero-config SQLite remains the default when `SOA_DATABASE_URL` is unset.
When `SOA_DATABASE_URL=postgresql://...` (or `postgres://...`) is configured
and either `psycopg` (v3) or `psycopg2` is installed, state_db transparently
uses PostgreSQL with per-workspace schema isolation (`soa_<workspace_slug>`).
"""

from __future__ import annotations

import os
import re
import sqlite3
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlsplit, urlunsplit

SERIAL_TABLES = {
    "content_items",
    "account_snapshots",
    "notification_logs",
    "approval_records",
    "audit_logs",
}

_SAFE_SCHEMA_RE = re.compile(r"[^a-z0-9_]")
_INSERT_INTO_RE = re.compile(r"^\s*INSERT\s+INTO\s+([a-zA-Z_][a-zA-Z0-9_]*)\b", re.IGNORECASE)
_INSERT_OR_IGNORE_RE = re.compile(r"^\s*INSERT\s+OR\s+IGNORE\s+INTO\b", re.IGNORECASE)
_SCALAR_MAX_RE = re.compile(r"\bMAX\s*\(\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*,\s*([^,\)]+)\)", re.IGNORECASE)


def get_database_url() -> str:
    return (os.environ.get("SOA_DATABASE_URL") or "").strip()


def is_postgres_url(url: str | None) -> bool:
    u = (url or "").strip().lower()
    return u.startswith("postgresql://") or u.startswith("postgres://")


def mask_database_url(url: str) -> str:
    raw = (url or "").strip()
    if not raw:
        return ""
    try:
        parts = urlsplit(raw)
        if parts.password:
            host_port = parts.hostname or ""
            if parts.port:
                host_port = f"{host_port}:{parts.port}"
            user = parts.username or ""
            netloc = f"{user}:***@{host_port}" if user else host_port
            return urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment))
        return raw
    except Exception:
        return "***"


def _detect_pg_driver() -> tuple[str | None, Any]:
    for mod_name in ("psycopg", "psycopg2"):
        try:
            mod = __import__(mod_name)
            return mod_name, mod
        except ImportError:
            continue
    return None, None


def get_backend_info(database_url: str | None = None) -> dict[str, Any]:
    url = database_url if database_url is not None else get_database_url()
    if is_postgres_url(url):
        driver_name, _ = _detect_pg_driver()
        return {
            "backend": "postgresql",
            "database_url_masked": mask_database_url(url),
            "driver": driver_name or "missing (install psycopg or psycopg2-binary)",
            "driver_available": driver_name is not None,
        }
    return {
        "backend": "sqlite",
        "database_url_masked": "",
        "driver": "sqlite3 (stdlib)",
        "driver_available": True,
    }


def workspace_schema_name(slug: str | None) -> str:
    clean = _SAFE_SCHEMA_RE.sub("_", (slug or "default").strip().lower()).strip("_") or "default"
    return f"soa_{clean[:48]}"


def _replace_qmark_placeholders(sql: str) -> str:
    """Convert SQLite `?` bind placeholders to `%s` while ignoring `?` inside string literals."""
    out: list[str] = []
    in_single = False
    i = 0
    n = len(sql)
    while i < n:
        ch = sql[i]
        if ch == "'":
            out.append(ch)
            if in_single and i + 1 < n and sql[i + 1] == "'":
                out.append("'")
                i += 2
                continue
            in_single = not in_single
        elif ch == "?" and not in_single:
            out.append("%s")
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def translate_sqlite_to_postgres(sql: str) -> tuple[str, bool]:
    """Translate a SQLite statement to PostgreSQL dialect.

    Returns `(translated_sql, expects_returning_id)`.
    """
    s = (sql or "").strip()
    if not s:
        return "", False

    # DDL: INTEGER PRIMARY KEY AUTOINCREMENT -> SERIAL PRIMARY KEY
    s = re.sub(r"\bINTEGER\s+PRIMARY\s+KEY\s+AUTOINCREMENT\b", "SERIAL PRIMARY KEY", s, flags=re.IGNORECASE)

    # Scalar 2-arg MAX(col, ?) -> GREATEST(col, ?)
    s = _SCALAR_MAX_RE.sub(r"GREATEST(\1, \2)", s)

    # INSERT OR IGNORE INTO ... -> INSERT INTO ... ON CONFLICT DO NOTHING
    if _INSERT_OR_IGNORE_RE.match(s):
        s = _INSERT_OR_IGNORE_RE.sub("INSERT INTO", s, count=1)
        if "ON CONFLICT" not in s.upper():
            s = s.rstrip(";") + " ON CONFLICT DO NOTHING"

    s = _replace_qmark_placeholders(s)

    expects_returning_id = False
    m_ins = _INSERT_INTO_RE.match(s)
    if m_ins:
        table = m_ins.group(1).lower()
        upper = s.upper()
        if table in SERIAL_TABLES and "RETURNING" not in upper and "ON CONFLICT DO NOTHING" not in upper:
            s = s.rstrip(";") + " RETURNING id"
            expects_returning_id = True

    return s, expects_returning_id


class _DictCursorWrapper:
    """Normalizes DB-API 2.0 PostgreSQL cursors to sqlite3.Row-like dict access and `lastrowid`."""

    def __init__(self, raw_cursor: Any, *, expects_returning_id: bool = False) -> None:
        self._cur = raw_cursor
        self.lastrowid: int | None = getattr(raw_cursor, "lastrowid", None)
        self.rowcount: int = getattr(raw_cursor, "rowcount", -1)
        if expects_returning_id:
            row = self._cur.fetchone()
            if row is not None:
                if isinstance(row, dict):
                    self.lastrowid = int(row.get("id") or 0)
                else:
                    self.lastrowid = int(row[0])

    def _to_dict(self, row: Any) -> dict[str, Any] | None:
        if row is None:
            return None
        if isinstance(row, dict):
            return row
        desc = getattr(self._cur, "description", None) or []
        cols = [d[0] for d in desc]
        return dict(zip(cols, row))

    def fetchone(self) -> dict[str, Any] | None:
        return self._to_dict(self._cur.fetchone())

    def fetchall(self) -> list[dict[str, Any]]:
        return [d for r in self._cur.fetchall() if (d := self._to_dict(r)) is not None]


class PostgresConnectionAdapter:
    """Thin sqlite3.Connection-compatible wrapper around a PostgreSQL DB-API 2.0 connection."""

    backend = "postgresql"

    def __init__(self, raw_conn: Any, *, schema: str = "soa_default") -> None:
        self._conn = raw_conn
        self.schema = schema

    def _ensure_schema_path(self) -> None:
        cur = self._conn.cursor()
        try:
            cur.execute(f'CREATE SCHEMA IF NOT EXISTS "{self.schema}"')
            cur.execute(f'SET search_path TO "{self.schema}", public')
        finally:
            cur.close()

    def execute(self, sql: str, params: tuple[Any, ...] | list[Any] = ()) -> _DictCursorWrapper:
        pg_sql, expects_id = translate_sqlite_to_postgres(sql)
        cur = self._conn.cursor()
        if params:
            cur.execute(pg_sql, tuple(params))
        else:
            cur.execute(pg_sql)
        return _DictCursorWrapper(cur, expects_returning_id=expects_id)

    def executescript(self, script: str) -> None:
        for stmt in script.split(";"):
            clean = stmt.strip()
            if not clean:
                continue
            pg_sql, _ = translate_sqlite_to_postgres(clean)
            if not pg_sql:
                continue
            cur = self._conn.cursor()
            try:
                cur.execute(pg_sql)
            finally:
                cur.close()

    def commit(self) -> None:
        self._conn.commit()

    def rollback(self) -> None:
        self._conn.rollback()

    def close(self) -> None:
        self._conn.close()


def connect(
    db_path: Path,
    *,
    workspace_slug: str | None = None,
    database_url: str | None = None,
    pg_connector: Callable[[str], Any] | None = None,
) -> Any:
    """Open either a PostgreSQL adapter connection (when configured) or default stdlib SQLite."""
    url = database_url if database_url is not None else get_database_url()
    if is_postgres_url(url):
        if pg_connector is not None:
            raw_conn = pg_connector(url)
        else:
            driver_name, driver_mod = _detect_pg_driver()
            if driver_mod is None:
                raise RuntimeError(
                    "SOA_DATABASE_URL is set to PostgreSQL, but neither 'psycopg' nor 'psycopg2' is installed. "
                    "Install with `pip install psycopg[binary]` or unset SOA_DATABASE_URL to use built-in SQLite."
                )
            raw_conn = driver_mod.connect(url)
        adapter = PostgresConnectionAdapter(raw_conn, schema=workspace_schema_name(workspace_slug))
        adapter._ensure_schema_path()
        return adapter

    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn
