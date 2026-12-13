#!/usr/bin/env python3
"""Offline SQLite state & format-attribution store for social-ops-agent."""

from __future__ import annotations

import csv
import io
import json
import re
import sqlite3
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from core import db_adapter

REPO_ROOT = Path(__file__).resolve().parent.parent
RUNTIME_DIR = REPO_ROOT / "runtime"
DEFAULT_DB_PATH = RUNTIME_DIR / "state.db"


def get_db_path(db_path: Path | None = None) -> Path:
    """Resolve the SQLite DB path, respecting explicit overrides and request-scoped workspace context."""
    if db_path is not None:
        return Path(db_path)
    try:
        from core import workspaces  # noqa: WPS433

        req_slug = workspaces.get_request_workspace_slug()
        if req_slug:
            ws_rt, _ = workspaces.get_workspace_paths(req_slug)
            return ws_rt / "state.db"
    except Exception:
        pass
    return DEFAULT_DB_PATH


def _connect(db_path: Path | None = None, *, database_url: str | None = None) -> Any:
    path = get_db_path(db_path)
    # When an explicit local db_path is supplied without an explicit database_url, keep local SQLite isolation
    eff_url = database_url if database_url is not None else ("" if db_path is not None else db_adapter.get_database_url())
    ws_slug = "default"
    try:
        from core import workspaces  # noqa: WPS433

        ws_slug = workspaces.get_current_workspace_slug()
    except Exception:
        pass
    conn = db_adapter.connect(path, workspace_slug=ws_slug, database_url=eff_url)
    _init_schema(conn)
    return conn


def _init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS content_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            platform TEXT NOT NULL,
            external_id TEXT NOT NULL,
            title TEXT,
            format_id TEXT,
            status TEXT,
            published_at TEXT,
            views INTEGER DEFAULT 0,
            likes INTEGER DEFAULT 0,
            comments INTEGER DEFAULT 0,
            saves INTEGER DEFAULT 0,
            shares INTEGER DEFAULT 0,
            extra_json TEXT,
            updated_at TEXT,
            UNIQUE(platform, external_id)
        );

        CREATE TABLE IF NOT EXISTS account_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            platform TEXT NOT NULL,
            captured_at TEXT NOT NULL,
            followers INTEGER,
            following INTEGER,
            impressions_7d INTEGER,
            views_7d INTEGER,
            health_status TEXT,
            note TEXT,
            UNIQUE(platform, captured_at)
        );

        CREATE TABLE IF NOT EXISTS reply_dedupe (
            platform TEXT NOT NULL,
            target_url TEXT NOT NULL,
            added_at TEXT,
            PRIMARY KEY(platform, target_url)
        );

        CREATE TABLE IF NOT EXISTS notification_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sent_at TEXT NOT NULL,
            channel TEXT NOT NULL,
            title TEXT NOT NULL,
            status TEXT NOT NULL,
            http_status INTEGER,
            dry_run INTEGER DEFAULT 0,
            detail TEXT
        );

        CREATE TABLE IF NOT EXISTS publish_jobs (
            id TEXT PRIMARY KEY,
            platform TEXT NOT NULL,
            mode TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'queued',
            title TEXT,
            payload_json TEXT NOT NULL,
            media_paths_json TEXT NOT NULL DEFAULT '[]',
            handoff_dir TEXT,
            worker_id TEXT,
            scheduled_for TEXT,
            external_id TEXT,
            external_url TEXT,
            error_message TEXT,
            attempt_count INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            published_at TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_publish_jobs_status ON publish_jobs(status, platform);

        CREATE TABLE IF NOT EXISTS approval_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            platform TEXT NOT NULL,
            target_key TEXT NOT NULL DEFAULT 'current',
            title TEXT,
            status TEXT NOT NULL DEFAULT 'draft',
            submitted_by TEXT,
            reviewed_by TEXT,
            comment TEXT,
            updated_at TEXT NOT NULL,
            UNIQUE(platform, target_key)
        );

        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            actor TEXT NOT NULL,
            role TEXT NOT NULL,
            action TEXT NOT NULL,
            target TEXT,
            detail TEXT
        );

        CREATE TABLE IF NOT EXISTS render_jobs (
            id TEXT PRIMARY KEY,
            platform TEXT NOT NULL,
            kind TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'queued',
            step TEXT,
            payload_json TEXT NOT NULL DEFAULT '{}',
            result_json TEXT NOT NULL DEFAULT '{}',
            error_message TEXT,
            created_at TEXT NOT NULL,
            started_at TEXT,
            finished_at TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_render_jobs_status ON render_jobs(status, created_at);
        """
    )
    conn.commit()


def _as_int(val: Any, default: int = 0) -> int:
    if val is None or val == "":
        return default
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return default


def _upsert_content_item(
    conn: sqlite3.Connection,
    *,
    platform: str,
    external_id: str,
    title: str | None = None,
    format_id: str | None = None,
    status: str | None = None,
    published_at: str | None = None,
    views: int = 0,
    likes: int = 0,
    comments: int = 0,
    saves: int = 0,
    shares: int = 0,
    extra: dict[str, Any] | None = None,
) -> None:
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    existing = conn.execute(
        "SELECT * FROM content_items WHERE platform = ? AND external_id = ?",
        (platform, external_id),
    ).fetchone()
    extra_str = json.dumps(extra or {}, ensure_ascii=False)
    if existing:
        conn.execute(
            """
            UPDATE content_items
            SET title = COALESCE(NULLIF(?, ''), title),
                format_id = COALESCE(NULLIF(?, ''), format_id),
                status = COALESCE(NULLIF(?, ''), status),
                published_at = COALESCE(NULLIF(?, ''), published_at),
                views = MAX(views, ?),
                likes = MAX(likes, ?),
                comments = MAX(comments, ?),
                saves = MAX(saves, ?),
                shares = MAX(shares, ?),
                extra_json = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (
                title or "",
                format_id or "",
                status or "",
                published_at or "",
                views,
                likes,
                comments,
                saves,
                shares,
                extra_str,
                now,
                existing["id"],
            ),
        )
    else:
        conn.execute(
            """
            INSERT INTO content_items (
                platform, external_id, title, format_id, status, published_at,
                views, likes, comments, saves, shares, extra_json, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                platform,
                external_id,
                title or "",
                format_id or "",
                status or "",
                published_at or "",
                views,
                likes,
                comments,
                saves,
                shares,
                extra_str,
                now,
            ),
        )


def _upsert_snapshot(
    conn: sqlite3.Connection,
    *,
    platform: str,
    captured_at: str,
    followers: int | None = None,
    following: int | None = None,
    impressions_7d: int | None = None,
    views_7d: int | None = None,
    health_status: str | None = None,
    note: str | None = None,
) -> None:
    conn.execute(
        """
        INSERT INTO account_snapshots (
            platform, captured_at, followers, following,
            impressions_7d, views_7d, health_status, note
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(platform, captured_at) DO UPDATE SET
            followers = COALESCE(excluded.followers, account_snapshots.followers),
            following = COALESCE(excluded.following, account_snapshots.following),
            impressions_7d = COALESCE(excluded.impressions_7d, account_snapshots.impressions_7d),
            views_7d = COALESCE(excluded.views_7d, account_snapshots.views_7d),
            health_status = COALESCE(excluded.health_status, account_snapshots.health_status),
            note = COALESCE(excluded.note, account_snapshots.note)
        """,
        (
            platform,
            captured_at,
            followers,
            following,
            impressions_7d,
            views_7d,
            health_status or "",
            note or "",
        ),
    )


def _ingest_x(conn: sqlite3.Connection, counts: dict[str, int]) -> None:
    hist_path = RUNTIME_DIR / "x" / "x_analytics_history.json"
    seen_posts: set[str] = set()
    if hist_path.exists():
        data = json.loads(hist_path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            for entry in data:
                if not isinstance(entry, dict):
                    continue
                dt = str(entry.get("date") or "")
                if dt:
                    _upsert_snapshot(
                        conn,
                        platform="x",
                        captured_at=dt,
                        followers=_as_int(entry.get("followers")) if entry.get("followers") is not None else None,
                        following=_as_int(entry.get("following")) if entry.get("following") is not None else None,
                        health_status=str(entry.get("verified_status") or ""),
                        note=str(entry.get("note") or ""),
                    )
                    counts["snapshots"] += 1

                for post in entry.get("recent_posts") or []:
                    if not isinstance(post, dict) or not post.get("url"):
                        continue
                    url = str(post["url"])
                    seen_posts.add(url)
                    _upsert_content_item(
                        conn,
                        platform="x",
                        external_id=url,
                        title=str(post.get("text") or post.get("title") or ("pinned_post" if post.get("pinned") else "main_post")),
                        format_id="pinned" if post.get("pinned") else "main_post",
                        status="published",
                        published_at=str(post.get("time") or dt),
                        views=_as_int(post.get("views")),
                        likes=_as_int(post.get("likes")),
                        comments=_as_int(post.get("replies") or post.get("comments")),
                    )

                reply_views = entry.get("recent_reply_views") or {}
                if isinstance(reply_views, dict):
                    for rkey, rviews in reply_views.items():
                        ext_id = f"reply:{rkey}"
                        seen_posts.add(ext_id)
                        _upsert_content_item(
                            conn,
                            platform="x",
                            external_id=ext_id,
                            title=str(rkey),
                            format_id="reply",
                            status="published",
                            published_at=dt,
                            views=_as_int(rviews),
                        )
    counts["x_posts"] = len(seen_posts)

    replied_path = RUNTIME_DIR / "x" / "replied_log.json"
    if replied_path.exists():
        urls = json.loads(replied_path.read_text(encoding="utf-8"))
        if isinstance(urls, list):
            now = datetime.now().astimezone().isoformat(timespec="seconds")
            for u in urls:
                if not isinstance(u, str) or not u.strip():
                    continue
                conn.execute(
                    "INSERT OR IGNORE INTO reply_dedupe (platform, target_url, added_at) VALUES (?, ?, ?)",
                    ("x", u.strip(), now),
                )
            counts["x_replies_dedupe"] = len(urls)


def _ingest_xiaohongshu(conn: sqlite3.Connection, counts: dict[str, int]) -> None:
    hist_path = RUNTIME_DIR / "xiaohongshu" / "analytics_history.json"
    if not hist_path.exists():
        return
    data = json.loads(hist_path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        return

    seen_notes: set[str] = set()
    for entry in data:
        if not isinstance(entry, dict):
            continue
        dt = str(entry.get("date") or "")
        if dt:
            _upsert_snapshot(
                conn,
                platform="xiaohongshu",
                captured_at=dt,
                followers=_as_int(entry.get("followers")) if entry.get("followers") is not None else None,
                following=_as_int(entry.get("following")) if entry.get("following") is not None else None,
                impressions_7d=_as_int(entry.get("impressions_7d")) if entry.get("impressions_7d") is not None else None,
                views_7d=_as_int(entry.get("views_7d")) if entry.get("views_7d") is not None else None,
                health_status="active",
                note=str(entry.get("note") or ""),
            )
            counts["snapshots"] += 1

        for note in entry.get("notes") or []:
            if not isinstance(note, dict) or not note.get("title"):
                continue
            title = str(note["title"]).strip()
            pub_at = str(note.get("published_at") or "")
            ext_id = f"{pub_at}|{title}" if pub_at else title
            seen_notes.add(ext_id)
            _upsert_content_item(
                conn,
                platform="xiaohongshu",
                external_id=ext_id,
                title=title,
                format_id=str(note.get("format_id") or "legacy_unknown"),
                status=str(note.get("status") or ""),
                published_at=pub_at,
                views=_as_int(note.get("views")),
                likes=_as_int(note.get("likes")),
                comments=_as_int(note.get("comments")),
                saves=_as_int(note.get("saves")),
                shares=_as_int(note.get("shares")),
                extra={"format_name": note.get("format_name", "")},
            )
    counts["xhs_notes"] = len(seen_notes)


def _ingest_douyin(conn: sqlite3.Connection, counts: dict[str, int]) -> None:
    log_path = RUNTIME_DIR / "douyin" / "ops_state" / "analytics_log.jsonl"
    if not log_path.exists():
        return

    seen_eps: set[str] = set()
    for raw_line in log_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(row, dict):
            continue

        ep = str(row.get("episode") or "").strip()
        ts = str(row.get("checked_at") or row.get("timestamp") or row.get("date") or "").strip()
        if ts:
            snap_key = f"{ts}#{ep}" if ep else ts
            _upsert_snapshot(
                conn,
                platform="douyin",
                captured_at=snap_key,
                followers=_as_int(row.get("followers")) if row.get("followers") is not None else None,
                health_status=str(row.get("status") or "logged"),
                note=str(row.get("note") or ""),
            )
            counts["snapshots"] += 1

        if ep:
            seen_eps.add(ep)
            views = _as_int(row.get("plays") if row.get("plays") is not None else row.get("views"))
            likes = _as_int(row.get("digg") if row.get("digg") is not None else row.get("likes"))
            comments = _as_int(row.get("comment") if row.get("comment") is not None else row.get("comments"))
            saves = _as_int(row.get("collect") if row.get("collect") is not None else row.get("collects"))
            shares = _as_int(row.get("share") if row.get("share") is not None else row.get("shares"))
            fmt = str(row.get("strategy_version") or "v3_short_video")
            _upsert_content_item(
                conn,
                platform="douyin",
                external_id=ep,
                title=str(row.get("title") or ep),
                format_id=fmt,
                status=str(row.get("status") or "published"),
                published_at=ts,
                views=views,
                likes=likes,
                comments=comments,
                saves=saves,
                shares=shares,
                extra={
                    "completion_rate": row.get("completion_rate"),
                    "bounce_2s": row.get("bounce_2s"),
                    "video_id": row.get("video_id"),
                },
            )
    counts["douyin_episodes"] = len(seen_eps)


def ingest_all(db_path: Path | None = None) -> dict[str, int]:
    """Ingest X, Xiaohongshu, and Douyin runtime logs into SQLite."""
    counts = {
        "x_posts": 0,
        "x_replies_dedupe": 0,
        "xhs_notes": 0,
        "douyin_episodes": 0,
        "snapshots": 0,
    }
    conn = _connect(db_path)
    try:
        _ingest_x(conn, counts)
        _ingest_xiaohongshu(conn, counts)
        _ingest_douyin(conn, counts)
        conn.commit()
    finally:
        conn.close()
    return counts


def _parse_dt_loose(text: str) -> datetime | None:
    if not text:
        return None
    clean = text.strip().replace("Z", "+00:00")
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(clean, fmt)
        except ValueError:
            pass
    try:
        return datetime.fromisoformat(clean)
    except ValueError:
        return None


def get_attribution(platform: str | None = None, db_path: Path | None = None) -> dict[str, Any]:
    """Return per-(platform, format_id) performance aggregates and XHS cooldown state."""
    path = Path(db_path) if db_path else DEFAULT_DB_PATH
    if not path.exists():
        ingest_all(path)

    conn = _connect(path)
    try:
        where = "WHERE platform = ? AND COALESCE(status, '') NOT IN ('scheduled', 'draft')" if platform else "WHERE COALESCE(status, '') NOT IN ('scheduled', 'draft')"
        params = (platform,) if platform else ()
        rows = conn.execute(
            f"""
            SELECT
                platform,
                COALESCE(NULLIF(format_id, ''), 'unknown') AS format_id,
                COUNT(*) AS item_count,
                ROUND(AVG(views), 1) AS avg_views,
                MAX(views) AS max_views,
                ROUND(AVG(likes), 1) AS avg_likes,
                ROUND(AVG(comments), 1) AS avg_comments,
                ROUND(AVG(saves), 1) AS avg_saves
            FROM content_items
            {where}
            GROUP BY platform, COALESCE(NULLIF(format_id, ''), 'unknown')
            ORDER BY platform ASC, avg_views DESC, max_views DESC
            """,
            params,
        ).fetchall()

        formats = [dict(r) for r in rows]

        active_cooldowns: dict[str, Any] = {}
        if platform in (None, "xiaohongshu"):
            xhs_rows = conn.execute(
                """
                SELECT title, format_id, published_at
                FROM content_items
                WHERE platform = 'xiaohongshu'
                  AND COALESCE(status, '') NOT IN ('scheduled', 'draft')
                ORDER BY published_at DESC, id DESC
                """
            ).fetchall()
            last_2 = [r["format_id"] for r in xhs_rows[:2] if r["format_id"]]
            last_4 = [r["format_id"] for r in xhs_rows[:4] if r["format_id"]]
            infographic_blocked = any(fid in ("infographic", "light_infographic") for fid in last_4)

            ba_used_7d = False
            ref_dt = _parse_dt_loose(xhs_rows[0]["published_at"]) if xhs_rows else None
            if ref_dt is None:
                ref_dt = datetime.now()
            ref_naive = ref_dt.replace(tzinfo=None)
            for r in xhs_rows:
                title = r["title"] or ""
                if re.search(r"把.+?(发给|丢给)ai", title, re.IGNORECASE):
                    dt = _parse_dt_loose(r["published_at"] or "")
                    if dt is not None and (ref_naive - dt.replace(tzinfo=None)) <= timedelta(days=7):
                        ba_used_7d = True
                        break

            active_cooldowns["xiaohongshu"] = {
                "last_2_formats": last_2,
                "light_infographic_blocked": infographic_blocked,
                "ba_pattern_used_last_7d": ba_used_7d,
            }

        return {
            "db_path": str(path),
            "formats": formats,
            "active_cooldowns": active_cooldowns,
        }
    finally:
        conn.close()


def is_reply_duplicate(platform: str, target_url: str, db_path: Path | None = None) -> bool:
    """Check if a target post URL has already been replied to."""
    if not target_url:
        return False
    path = Path(db_path) if db_path else DEFAULT_DB_PATH
    if not path.exists():
        return False
    conn = _connect(path)
    try:
        row = conn.execute(
            "SELECT 1 FROM reply_dedupe WHERE platform = ? AND target_url = ?",
            (platform, target_url.strip()),
        ).fetchone()
        return row is not None
    finally:
        conn.close()


def mark_published(
    *,
    platform: str,
    external_id: str,
    title: str,
    format_id: str = "",
    status: str = "published",
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Record a manually or semi-automatically published item directly into SQLite."""
    now = datetime.now().astimezone()
    pub_str = now.strftime("%Y-%m-%d %H:%M") if platform == "xiaohongshu" else now.isoformat(timespec="seconds")
    final_id = external_id or f"{platform}_{now.strftime('%Y%m%d_%H%M%S')}"
    conn = _connect(db_path)
    try:
        _upsert_content_item(
            conn,
            platform=platform,
            external_id=final_id,
            title=title,
            format_id=format_id or "manual",
            status=status,
            published_at=pub_str,
        )
        conn.commit()
    finally:
        conn.close()
    return {
        "ok": True,
        "platform": platform,
        "external_id": final_id,
        "title": title,
        "format_id": format_id,
        "published_at": pub_str,
    }


def _extract_date_key(published_at: str | None, updated_at: str | None) -> str:
    for candidate in (published_at or "", updated_at or ""):
        dt = _parse_dt_loose(candidate)
        if dt is not None:
            return dt.strftime("%Y-%m-%d")
        m = re.match(r"^(\d{4}-\d{2}-\d{2})", candidate.strip())
        if m:
            return m.group(1)
    return ""


def list_calendar_items(
    month: str | None = None,
    platform: str | None = None,
    db_path: Path | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
) -> list[dict[str, Any]]:
    """List scheduled, draft, and published content items ordered by date_key DESC."""
    conn = _connect(db_path)
    try:
        if platform and platform in ("x", "xiaohongshu", "douyin"):
            rows = conn.execute(
                """
                SELECT id, platform, external_id, title, format_id, status, published_at,
                       views, likes, comments, saves, shares, extra_json, updated_at
                FROM content_items
                WHERE platform = ?
                ORDER BY id DESC
                """,
                (platform,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, platform, external_id, title, format_id, status, published_at,
                       views, likes, comments, saves, shares, extra_json, updated_at
                FROM content_items
                ORDER BY id DESC
                """
            ).fetchall()
    finally:
        conn.close()

    items: list[dict[str, Any]] = []
    for r in rows:
        item = dict(r)
        dk = _extract_date_key(item.get("published_at"), item.get("updated_at"))
        if month and not dk.startswith(month):
            continue
        if start_date and (not dk or dk < start_date):
            continue
        if end_date and (not dk or dk > end_date):
            continue
        item["date_key"] = dk
        items.append(item)

    items.sort(key=lambda x: (x.get("date_key") or "", int(x.get("id") or 0)), reverse=True)
    return items


def get_trend_series(days: int = 14, db_path: Path | None = None) -> dict[str, Any]:
    """Aggregate daily views, likes, and published item counts over the last N days."""
    clean_days = max(2, min(int(days or 14), 60))
    today = datetime.now().astimezone().date()
    day_keys = [(today - timedelta(days=offset)).strftime("%Y-%m-%d") for offset in range(clean_days - 1, -1, -1)]
    buckets: dict[str, dict[str, Any]] = {
        dk: {"date": dk, "items": 0, "views": 0, "likes": 0} for dk in day_keys
    }

    for it in list_calendar_items(db_path=db_path, start_date=day_keys[0], end_date=day_keys[-1]):
        if str(it.get("status") or "").lower() in ("scheduled", "draft"):
            continue
        dk = it.get("date_key") or ""
        if dk in buckets:
            buckets[dk]["items"] += 1
            buckets[dk]["views"] += int(it.get("views") or 0)
            buckets[dk]["likes"] += int(it.get("likes") or 0)

    series = [buckets[dk] for dk in day_keys]
    recent_7 = sum(p["views"] for p in series[-7:])
    prev_7 = sum(p["views"] for p in series[-14:-7]) if len(series) >= 14 else 0
    delta_pct = round(((recent_7 - prev_7) / prev_7) * 100.0, 1) if prev_7 > 0 else None
    return {
        "days": clean_days,
        "series": series,
        "recent_7d_views": recent_7,
        "prev_7d_views": prev_7,
        "delta_pct": delta_pct,
    }


def schedule_content_item(
    platform: str,
    title: str,
    scheduled_date: str,
    format_id: str = "",
    notes: str = "",
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Insert a new planned/scheduled item into content_items."""
    plat = (platform or "").strip().lower()
    if plat not in ("x", "xiaohongshu", "douyin"):
        raise ValueError(f"Invalid platform: {platform}")
    clean_title = (title or "").strip()
    clean_date = (scheduled_date or "").strip()
    if not clean_title:
        raise ValueError("title is required")
    if not re.match(r"^\d{4}-\d{2}-\d{2}", clean_date):
        raise ValueError("scheduled_date must start with YYYY-MM-DD")

    uid = uuid.uuid4().hex[:8]
    external_id = f"plan_{uid}"
    now_iso = datetime.now().astimezone().isoformat(timespec="seconds")
    extra = json.dumps({"notes": (notes or "").strip()}, ensure_ascii=False)
    conn = _connect(db_path)
    try:
        cur = conn.execute(
            """
            INSERT INTO content_items (
                platform, external_id, title, format_id, status, published_at,
                views, likes, comments, saves, shares, extra_json, updated_at
            ) VALUES (?, ?, ?, ?, 'scheduled', ?, 0, 0, 0, 0, 0, ?, ?)
            """,
            (plat, external_id, clean_title, (format_id or "planned").strip(), clean_date, extra, now_iso),
        )
        item_id = cur.lastrowid
        conn.commit()
    finally:
        conn.close()

    return {
        "id": item_id,
        "platform": plat,
        "external_id": external_id,
        "title": clean_title,
        "format_id": (format_id or "planned").strip(),
        "status": "scheduled",
        "published_at": clean_date,
        "date_key": _extract_date_key(clean_date, now_iso),
        "views": 0,
        "likes": 0,
        "comments": 0,
        "saves": 0,
        "shares": 0,
        "extra_json": extra,
        "updated_at": now_iso,
    }


def update_content_status(item_id: int, status: str, db_path: Path | None = None) -> bool:
    """Update status ('scheduled' | 'draft' | 'published') for a content item."""
    if status not in ("scheduled", "draft", "published"):
        raise ValueError(f"Invalid status: {status}")
    now_iso = datetime.now().astimezone().isoformat(timespec="seconds")
    conn = _connect(db_path)
    try:
        cur = conn.execute(
            "UPDATE content_items SET status = ?, updated_at = ? WHERE id = ?",
            (status, now_iso, int(item_id)),
        )
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def update_content_item(
    item_id: int,
    *,
    title: str | None = None,
    scheduled_date: str | None = None,
    format_id: str | None = None,
    status: str | None = None,
    notes: str | None = None,
    views: int | None = None,
    likes: int | None = None,
    comments: int | None = None,
    saves: int | None = None,
    db_path: Path | None = None,
) -> dict[str, Any] | None:
    """Edit / reschedule an existing content calendar item and optionally update metrics."""
    conn = _connect(db_path)
    try:
        row = conn.execute("SELECT * FROM content_items WHERE id = ?", (int(item_id),)).fetchone()
        if not row:
            return None
        cur_item = dict(row)

        new_title = cur_item["title"] if title is None else title.strip()
        if not new_title:
            raise ValueError("title cannot be empty")

        new_date = cur_item["published_at"]
        if scheduled_date is not None:
            clean_date = scheduled_date.strip()
            if not re.match(r"^\d{4}-\d{2}-\d{2}", clean_date):
                raise ValueError("scheduled_date must start with YYYY-MM-DD")
            new_date = clean_date

        new_format = cur_item["format_id"] if format_id is None else format_id.strip()
        new_status = cur_item["status"]
        if status is not None and status.strip():
            clean_status = status.strip().lower()
            if clean_status not in ("scheduled", "draft", "published"):
                raise ValueError(f"Invalid status: {status}")
            new_status = clean_status

        try:
            extra_obj = json.loads(cur_item.get("extra_json") or "{}")
            if not isinstance(extra_obj, dict):
                extra_obj = {}
        except Exception:
            extra_obj = {}
        if notes is not None:
            extra_obj["notes"] = notes.strip()

        new_views = cur_item["views"] if views is None else max(0, _as_int(views))
        new_likes = cur_item["likes"] if likes is None else max(0, _as_int(likes))
        new_comments = cur_item["comments"] if comments is None else max(0, _as_int(comments))
        new_saves = cur_item["saves"] if saves is None else max(0, _as_int(saves))
        now_iso = datetime.now().astimezone().isoformat(timespec="seconds")

        conn.execute(
            """
            UPDATE content_items
            SET title = ?, format_id = ?, status = ?, published_at = ?,
                views = ?, likes = ?, comments = ?, saves = ?,
                extra_json = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                new_title,
                new_format,
                new_status,
                new_date,
                new_views,
                new_likes,
                new_comments,
                new_saves,
                json.dumps(extra_obj, ensure_ascii=False),
                now_iso,
                int(item_id),
            ),
        )
        conn.commit()
        updated = dict(conn.execute("SELECT * FROM content_items WHERE id = ?", (int(item_id),)).fetchone())
        updated["date_key"] = _extract_date_key(updated.get("published_at"), updated.get("updated_at"))
        return updated
    finally:
        conn.close()


def delete_content_item(item_id: int, db_path: Path | None = None) -> bool:
    """Delete a content item from SQLite by primary key ID."""
    conn = _connect(db_path)
    try:
        cur = conn.execute("DELETE FROM content_items WHERE id = ?", (int(item_id),))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


def batch_shift_calendar_dates(
    item_ids: list[int],
    delta_days: int,
    *,
    dry_run: bool = False,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Preview or apply a batch date shift to scheduled/draft calendar items.

    Published items are never shifted and are reported in `skipped`.
    """
    delta = int(delta_days)
    if delta == 0 or delta < -60 or delta > 60:
        raise ValueError("delta_days must be a non-zero integer between -60 and 60")
    clean_ids = sorted({int(x) for x in (item_ids or []) if str(x).isdigit()})
    if not clean_ids:
        raise ValueError("No valid item_ids selected")

    now = datetime.now().astimezone().isoformat(timespec="seconds")
    changes: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []

    conn = _connect(db_path)
    try:
        placeholders = ",".join("?" for _ in clean_ids)
        rows = conn.execute(
            f"SELECT id, platform, title, status, published_at, updated_at FROM content_items WHERE id IN ({placeholders}) ORDER BY published_at ASC, id ASC",
            clean_ids,
        ).fetchall()
        for r in rows:
            st = str(r["status"] or "").lower()
            if st == "published":
                skipped.append({"id": r["id"], "title": r["title"], "reason": "already_published"})
                continue
            dk = _extract_date_key(r["published_at"], r["updated_at"])
            if not dk:
                skipped.append({"id": r["id"], "title": r["title"], "reason": "missing_date"})
                continue
            try:
                base_dt = datetime.strptime(dk, "%Y-%m-%d")
            except ValueError:
                skipped.append({"id": r["id"], "title": r["title"], "reason": "invalid_date"})
                continue
            new_dk = (base_dt + timedelta(days=delta)).strftime("%Y-%m-%d")
            old_pub = str(r["published_at"] or "")
            new_pub = f"{new_dk}{old_pub[10:]}" if len(old_pub) > 10 and old_pub[:10] == dk else new_dk
            changes.append(
                {
                    "id": r["id"],
                    "platform": r["platform"],
                    "title": r["title"] or "",
                    "status": st,
                    "before_date": dk,
                    "after_date": new_dk,
                }
            )
            if not dry_run:
                conn.execute(
                    "UPDATE content_items SET published_at = ?, updated_at = ? WHERE id = ?",
                    (new_pub, now, r["id"]),
                )
        if not dry_run:
            conn.commit()
    finally:
        conn.close()

    return {
        "ok": True,
        "dry_run": dry_run,
        "delta_days": delta,
        "shifted_count": len(changes),
        "changes": changes,
        "skipped": skipped,
    }


def log_notification_delivery(
    channel: str,
    title: str,
    status: str,
    http_status: int | None = None,
    dry_run: bool = False,
    detail: str = "",
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Persist a sanitized notification delivery audit row without storing raw secrets/URLs."""
    sent_at = datetime.now().astimezone().isoformat(timespec="seconds")
    clean_channel = str(channel or "unknown").strip()[:40]
    clean_title = str(title or "").strip()[:120]
    clean_status = str(status or "unknown").strip()[:24]
    clean_detail = re.sub(r"https?://\S+", "[redacted-url]", str(detail or "").strip())[:200]
    dry_flag = 1 if dry_run else 0

    conn = _connect(db_path)
    try:
        cur = conn.execute(
            """
            INSERT INTO notification_logs (sent_at, channel, title, status, http_status, dry_run, detail)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (sent_at, clean_channel, clean_title, clean_status, http_status, dry_flag, clean_detail),
        )
        row_id = cur.lastrowid
        conn.commit()
    finally:
        conn.close()

    return {
        "id": row_id,
        "sent_at": sent_at,
        "channel": clean_channel,
        "title": clean_title,
        "status": clean_status,
        "http_status": http_status,
        "dry_run": bool(dry_flag),
        "detail": clean_detail,
    }


def list_notification_logs(limit: int = 20, db_path: Path | None = None) -> list[dict[str, Any]]:
    """Return recent masked notification delivery audit records (newest first)."""
    clean_limit = max(1, min(int(limit or 20), 100))
    conn = _connect(db_path)
    try:
        rows = conn.execute(
            """
            SELECT id, sent_at, channel, title, status, http_status, dry_run, detail
            FROM notification_logs
            ORDER BY id DESC
            LIMIT ?
            """,
            (clean_limit,),
        ).fetchall()
    finally:
        conn.close()

    out = []
    for r in rows:
        item = dict(r)
        item["dry_run"] = bool(item.get("dry_run"))
        out.append(item)
    return out


def export_report(
    fmt: str = "md",
    platform: str | None = None,
    db_path: Path | None = None,
    override_items: list[dict[str, Any]] | None = None,
    override_attr: dict[str, Any] | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
) -> tuple[str, str, str]:
    """Generate a downloadable Markdown or CSV analytics & content calendar report."""
    clean_fmt = (fmt or "md").strip().lower()
    if override_items is not None:
        items = []
        for it in override_items:
            dk = it.get("date_key") or _extract_date_key(it.get("published_at"), it.get("updated_at"))
            if start_date and (not dk or dk < start_date):
                continue
            if end_date and (not dk or dk > end_date):
                continue
            items.append(it)
    else:
        items = list_calendar_items(platform=platform, db_path=db_path, start_date=start_date, end_date=end_date)
    attr = override_attr if override_attr is not None else get_attribution(platform=platform, db_path=db_path)

    if clean_fmt == "csv":
        buf = io.StringIO()
        buf.write("\ufeff")
        writer = csv.writer(buf)
        writer.writerow(["Date", "Platform", "Status", "Format", "Title", "Views", "Likes", "Comments", "Saves", "Shares"])
        for it in items:
            writer.writerow(
                [
                    it.get("date_key") or _extract_date_key(it.get("published_at"), it.get("updated_at")),
                    it.get("platform") or "",
                    it.get("status") or "",
                    it.get("format_id") or "",
                    it.get("title") or "",
                    int(it.get("views") or 0),
                    int(it.get("likes") or 0),
                    int(it.get("comments") or 0),
                    int(it.get("saves") or 0),
                    int(it.get("shares") or 0),
                ]
            )
        return "social-ops-report.csv", "text/csv; charset=utf-8", buf.getvalue()

    # Default: Markdown executive report
    generated_at = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z")
    by_plat: dict[str, dict[str, int]] = {}
    for it in items:
        p = str(it.get("platform") or "other")
        st = by_plat.setdefault(p, {"count": 0, "published": 0, "scheduled": 0, "views": 0, "likes": 0, "saves": 0})
        st["count"] += 1
        if it.get("status") == "published":
            st["published"] += 1
        elif it.get("status") == "scheduled":
            st["scheduled"] += 1
        st["views"] += int(it.get("views") or 0)
        st["likes"] += int(it.get("likes") or 0)
        st["saves"] += int(it.get("saves") or 0)

    from core import branding as _branding

    brand_cfg = _branding.load_branding()
    brand_title = brand_cfg.get("brand_name") or "Social Ops Agent"
    brand_footer = brand_cfg.get("report_footer") or ""
    range_label = f"{start_date or '...'} to {end_date or '...'}" if (start_date or end_date) else "all dates"
    lines = [
        f"# {brand_title} · Multi-Platform Content & Attribution Report",
        "",
        f"- Generated: `{generated_at}`",
        f"- Scope: `{platform or 'all platforms'}` · Range: `{range_label}`",
        f"- Total Tracked Items: `{len(items)}`",
        "",
        "## 1. Platform Totals",
        "",
        "| Platform | Items | Published | Scheduled | Total Views | Total Likes | Total Saves |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    if by_plat:
        for plat, st in sorted(by_plat.items()):
            lines.append(
                f"| {plat} | {st['count']} | {st['published']} | {st['scheduled']} | {st['views']} | {st['likes']} | {st['saves']} |"
            )
    else:
        lines.append("| (none) | 0 | 0 | 0 | 0 | 0 | 0 |")

    lines.extend(
        [
            "",
            "## 2. Format Win-Rate Attribution",
            "",
            "| Platform | Format | Count | Avg Views | Max Views | Avg Likes | Avg Saves |",
            "|---|---|---:|---:|---:|---:|---:|",
        ]
    )
    formats = attr.get("formats") or []
    if formats:
        for fm in formats:
            lines.append(
                f"| {fm.get('platform', '')} | `{fm.get('format_id', '')}` | {fm.get('item_count', 0)} | "
                f"{fm.get('avg_views', 0)} | {fm.get('max_views', 0)} | {fm.get('avg_likes', 0)} | {fm.get('avg_saves', 0)} |"
            )
    else:
        lines.append("| (none) | - | 0 | 0 | 0 | 0 | 0 |")

    lines.extend(
        [
            "",
            "## 3. Content & Calendar Ledger",
            "",
            "| Date | Platform | Status | Format | Title | Views | Likes | Saves |",
            "|---|---|---|---|---|---:|---:|---:|",
        ]
    )
    for it in items:
        dk = it.get("date_key") or _extract_date_key(it.get("published_at"), it.get("updated_at"))
        safe_title = str(it.get("title") or "").replace("|", "\\|").replace("\n", " ")[:90]
        lines.append(
            f"| {dk} | {it.get('platform', '')} | {it.get('status', '')} | `{it.get('format_id', '')}` | "
            f"{safe_title} | {int(it.get('views') or 0)} | {int(it.get('likes') or 0)} | {int(it.get('saves') or 0)} |"
        )

    if brand_footer:
        lines.extend(["", "---", f"*{brand_footer}*"])

    return "social-ops-report.md", "text/markdown; charset=utf-8", "\n".join(lines) + "\n"


def _row_to_publish_job(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    try:
        d["payload"] = json.loads(d.pop("payload_json", "{}") or "{}")
    except json.JSONDecodeError:
        d["payload"] = {}
    try:
        d["media_paths"] = json.loads(d.pop("media_paths_json", "[]") or "[]")
    except json.JSONDecodeError:
        d["media_paths"] = []
    return d


def create_publish_job(
    *,
    job_id: str,
    platform: str,
    mode: str,
    title: str,
    payload: dict[str, Any],
    media_paths: list[str] | None = None,
    scheduled_for: str | None = None,
    status: str = "queued",
    db_path: Path | None = None,
) -> dict[str, Any]:
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    conn = _connect(db_path)
    try:
        conn.execute(
            """
            INSERT INTO publish_jobs (
                id, platform, mode, status, title, payload_json, media_paths_json,
                scheduled_for, attempt_count, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
            """,
            (
                job_id,
                platform,
                mode,
                status,
                title[:240],
                json.dumps(payload or {}, ensure_ascii=False),
                json.dumps(media_paths or [], ensure_ascii=False),
                scheduled_for or "",
                now,
                now,
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM publish_jobs WHERE id = ?", (job_id,)).fetchone()
        return _row_to_publish_job(row)
    finally:
        conn.close()


def get_publish_job(job_id: str, db_path: Path | None = None) -> dict[str, Any] | None:
    conn = _connect(db_path)
    try:
        row = conn.execute("SELECT * FROM publish_jobs WHERE id = ?", (job_id,)).fetchone()
        return _row_to_publish_job(row) if row else None
    finally:
        conn.close()


def list_publish_jobs(
    *,
    platform: str | None = None,
    status: str | None = None,
    limit: int = 40,
    db_path: Path | None = None,
) -> list[dict[str, Any]]:
    conn = _connect(db_path)
    try:
        clauses: list[str] = []
        params: list[Any] = []
        if platform and platform in ("x", "xiaohongshu", "douyin"):
            clauses.append("platform = ?")
            params.append(platform)
        if status:
            clauses.append("status = ?")
            params.append(status)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(max(1, min(int(limit), 200)))
        rows = conn.execute(
            f"SELECT * FROM publish_jobs {where} ORDER BY created_at DESC, rowid DESC LIMIT ?",
            params,
        ).fetchall()
        return [_row_to_publish_job(r) for r in rows]
    finally:
        conn.close()


def update_publish_job(
    job_id: str,
    *,
    status: str | None = None,
    handoff_dir: str | None = None,
    worker_id: str | None = None,
    external_id: str | None = None,
    external_url: str | None = None,
    error_message: str | None = None,
    increment_attempt: bool = False,
    published_at: str | None = None,
    db_path: Path | None = None,
) -> dict[str, Any] | None:
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    conn = _connect(db_path)
    try:
        existing = conn.execute("SELECT * FROM publish_jobs WHERE id = ?", (job_id,)).fetchone()
        if not existing:
            return None
        sets = ["updated_at = ?"]
        params: list[Any] = [now]
        if status is not None:
            sets.append("status = ?")
            params.append(status)
        if handoff_dir is not None:
            sets.append("handoff_dir = ?")
            params.append(handoff_dir)
        if worker_id is not None:
            sets.append("worker_id = ?")
            params.append(worker_id)
        if external_id is not None:
            sets.append("external_id = ?")
            params.append(external_id)
        if external_url is not None:
            sets.append("external_url = ?")
            params.append(external_url)
        if error_message is not None:
            sets.append("error_message = ?")
            params.append(error_message[:600])
        if increment_attempt:
            sets.append("attempt_count = attempt_count + 1")
        if published_at is not None:
            sets.append("published_at = ?")
            params.append(published_at)
        params.append(job_id)
        conn.execute(f"UPDATE publish_jobs SET {', '.join(sets)} WHERE id = ?", params)
        conn.commit()
        row = conn.execute("SELECT * FROM publish_jobs WHERE id = ?", (job_id,)).fetchone()
        return _row_to_publish_job(row) if row else None
    finally:
        conn.close()


def claim_next_edge_job(
    worker_id: str,
    platforms: list[str] | None = None,
    db_path: Path | None = None,
) -> dict[str, Any] | None:
    """Atomically claim the oldest queued edge_worker publish job."""
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    conn = _connect(db_path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        valid_plats = [p for p in (platforms or []) if p in ("x", "xiaohongshu", "douyin")]
        if valid_plats:
            placeholders = ",".join("?" for _ in valid_plats)
            row = conn.execute(
                f"""
                SELECT id FROM publish_jobs
                WHERE mode = 'edge_worker' AND status = 'queued' AND platform IN ({placeholders})
                ORDER BY created_at ASC, rowid ASC
                LIMIT 1
                """,
                valid_plats,
            ).fetchone()
        else:
            row = conn.execute(
                """
                SELECT id FROM publish_jobs
                WHERE mode = 'edge_worker' AND status = 'queued'
                ORDER BY created_at ASC, rowid ASC
                LIMIT 1
                """
            ).fetchone()
        if not row:
            conn.commit()
            return None
        job_id = row["id"]
        conn.execute(
            """
            UPDATE publish_jobs
            SET status = 'preparing', worker_id = ?, attempt_count = attempt_count + 1, updated_at = ?
            WHERE id = ? AND status = 'queued'
            """,
            (worker_id[:80], now, job_id),
        )
        conn.commit()
        claimed = conn.execute("SELECT * FROM publish_jobs WHERE id = ?", (job_id,)).fetchone()
        return _row_to_publish_job(claimed) if claimed else None
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def set_approval_status(
    *,
    platform: str,
    target_key: str = "current",
    status: str,
    title: str = "",
    submitted_by: str | None = None,
    reviewed_by: str | None = None,
    comment: str = "",
    db_path: Path | None = None,
) -> dict[str, Any]:
    if platform not in ("x", "xiaohongshu", "douyin"):
        raise ValueError(f"Unsupported platform: {platform}")
    if status not in ("draft", "in_review", "approved", "rejected"):
        raise ValueError(f"Unsupported approval status: {status}")
    clean_key = (target_key or "current").strip() or "current"
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    conn = _connect(db_path)
    try:
        existing = conn.execute(
            "SELECT * FROM approval_records WHERE platform = ? AND target_key = ?",
            (platform, clean_key),
        ).fetchone()
        if existing:
            conn.execute(
                """
                UPDATE approval_records
                SET title = COALESCE(NULLIF(?, ''), title),
                    status = ?,
                    submitted_by = COALESCE(?, submitted_by),
                    reviewed_by = COALESCE(?, reviewed_by),
                    comment = ?,
                    updated_at = ?
                WHERE platform = ? AND target_key = ?
                """,
                (title[:200], status, submitted_by, reviewed_by, comment[:400], now, platform, clean_key),
            )
        else:
            conn.execute(
                """
                INSERT INTO approval_records (platform, target_key, title, status, submitted_by, reviewed_by, comment, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (platform, clean_key, title[:200], status, submitted_by or "", reviewed_by or "", comment[:400], now),
            )
        conn.commit()
        row = conn.execute(
            "SELECT * FROM approval_records WHERE platform = ? AND target_key = ?",
            (platform, clean_key),
        ).fetchone()
        return dict(row)
    finally:
        conn.close()


def list_approvals(platform: str | None = None, db_path: Path | None = None) -> list[dict[str, Any]]:
    conn = _connect(db_path)
    try:
        if platform and platform in ("x", "xiaohongshu", "douyin"):
            rows = conn.execute(
                "SELECT * FROM approval_records WHERE platform = ? ORDER BY updated_at DESC",
                (platform,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM approval_records ORDER BY updated_at DESC").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def log_audit_event(
    *,
    actor: str,
    role: str,
    action: str,
    target: str = "",
    detail: str = "",
    db_path: Path | None = None,
) -> dict[str, Any]:
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    conn = _connect(db_path)
    try:
        cur = conn.execute(
            """
            INSERT INTO audit_logs (created_at, actor, role, action, target, detail)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (now, (actor or "local")[:80], (role or "admin")[:32], action[:80], (target or "")[:160], (detail or "")[:400]),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM audit_logs WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)
    finally:
        conn.close()


def list_audit_logs(limit: int = 50, db_path: Path | None = None) -> list[dict[str, Any]]:
    conn = _connect(db_path)
    try:
        rows = conn.execute(
            "SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?",
            (max(1, min(int(limit), 500)),),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def export_audit_logs_csv(limit: int = 500, db_path: Path | None = None) -> tuple[str, str, str]:
    rows = list_audit_logs(limit=limit, db_path=db_path)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "created_at", "actor", "role", "action", "target", "detail"])
    for r in rows:
        writer.writerow([r["id"], r["created_at"], r["actor"], r["role"], r["action"], r["target"], r["detail"]])
    return "social-ops-audit.csv", "text/csv; charset=utf-8", buf.getvalue()


def _row_to_render_job(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    try:
        d["payload"] = json.loads(d.pop("payload_json", "{}") or "{}")
    except json.JSONDecodeError:
        d["payload"] = {}
    try:
        d["result"] = json.loads(d.pop("result_json", "{}") or "{}")
    except json.JSONDecodeError:
        d["result"] = {}
    return d


def create_render_job(
    *,
    job_id: str,
    platform: str,
    kind: str,
    payload: dict[str, Any] | None = None,
    step: str = "排队等待渲染...",
    db_path: Path | None = None,
) -> dict[str, Any]:
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    conn = _connect(db_path)
    try:
        conn.execute(
            """
            INSERT INTO render_jobs (id, platform, kind, status, step, payload_json, created_at)
            VALUES (?, ?, ?, 'queued', ?, ?, ?)
            """,
            (job_id, platform, kind, step[:200], json.dumps(payload or {}, ensure_ascii=False), now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM render_jobs WHERE id = ?", (job_id,)).fetchone()
        return _row_to_render_job(row)
    finally:
        conn.close()


def update_render_job(
    job_id: str,
    *,
    status: str | None = None,
    step: str | None = None,
    result: dict[str, Any] | None = None,
    error_message: str | None = None,
    started_at: str | None = None,
    finished_at: str | None = None,
    db_path: Path | None = None,
) -> dict[str, Any] | None:
    conn = _connect(db_path)
    try:
        existing = conn.execute("SELECT id FROM render_jobs WHERE id = ?", (job_id,)).fetchone()
        if not existing:
            return None
        sets: list[str] = []
        params: list[Any] = []
        if status is not None:
            sets.append("status = ?")
            params.append(status)
        if step is not None:
            sets.append("step = ?")
            params.append(step[:240])
        if result is not None:
            sets.append("result_json = ?")
            params.append(json.dumps(result, ensure_ascii=False))
        if error_message is not None:
            sets.append("error_message = ?")
            params.append(error_message[:600])
        if started_at is not None:
            sets.append("started_at = ?")
            params.append(started_at)
        if finished_at is not None:
            sets.append("finished_at = ?")
            params.append(finished_at)
        if not sets:
            row = conn.execute("SELECT * FROM render_jobs WHERE id = ?", (job_id,)).fetchone()
            return _row_to_render_job(row) if row else None
        params.append(job_id)
        conn.execute(f"UPDATE render_jobs SET {', '.join(sets)} WHERE id = ?", params)
        conn.commit()
        row = conn.execute("SELECT * FROM render_jobs WHERE id = ?", (job_id,)).fetchone()
        return _row_to_render_job(row) if row else None
    finally:
        conn.close()


def get_render_job(job_id: str, db_path: Path | None = None) -> dict[str, Any] | None:
    conn = _connect(db_path)
    try:
        row = conn.execute("SELECT * FROM render_jobs WHERE id = ?", (job_id,)).fetchone()
        return _row_to_render_job(row) if row else None
    finally:
        conn.close()


def list_render_jobs(limit: int = 30, db_path: Path | None = None) -> list[dict[str, Any]]:
    conn = _connect(db_path)
    try:
        rows = conn.execute(
            "SELECT * FROM render_jobs ORDER BY created_at DESC, rowid DESC LIMIT ?",
            (max(1, min(int(limit), 200)),),
        ).fetchall()
        return [_row_to_render_job(r) for r in rows]
    finally:
        conn.close()
