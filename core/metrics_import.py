#!/usr/bin/env python3
"""Multi-platform CSV analytics backfill importer for X, Xiaohongshu, and Douyin (stdlib only)."""

from __future__ import annotations

import csv
import hashlib
import io
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from core import state_db

VALID_PLATFORMS = ("x", "xiaohongshu", "douyin")

# Header aliases mapped to canonical fields
FIELD_ALIASES: dict[str, tuple[str, ...]] = {
    "external_id": (
        "external_id", "post id", "tweet id", "id", "note_id", "video_id",
        "笔记id", "作品id", "视频id", "内容id",
    ),
    "title": (
        "title", "post text", "tweet text", "text", "content", "note_title",
        "笔记标题", "作品标题", "视频标题", "标题", "内容标题",
    ),
    "published_at": (
        "published_at", "date", "time", "created_at", "publish_time",
        "发布时间", "发布日期", "日期", "时间",
    ),
    "format_id": ("format_id", "format", "版式", "模板", "策略"),
    "views": (
        "views", "impressions", "plays", "play_count", "read_count",
        "浏览", "浏览量", "阅读", "阅读量", "观看", "观看量", "曝光", "曝光量", "播放", "播放量",
    ),
    "likes": ("likes", "like_count", "点赞", "点赞数", "赞"),
    "comments": ("comments", "replies", "reply_count", "comment_count", "评论", "评论数"),
    "saves": ("saves", "bookmarks", "bookmark_count", "collect_count", "收藏", "收藏数"),
    "shares": ("shares", "reposts", "retweets", "share_count", "分享", "分享数", "转发", "转发数"),
}


def parse_metric_number(raw: Any) -> int:
    """Parse formatted counts like '1,234', '1.5万', '3.2k', or '-' into int."""
    s = str(raw or "").strip().lower().replace(",", "").replace(" ", "")
    if not s or s in ("-", "--", "n/a", "null", "none"):
        return 0
    mult = 1.0
    if s.endswith("万") or s.endswith("w"):
        mult = 10_000.0
        s = s[:-1]
    elif s.endswith("k"):
        mult = 1_000.0
        s = s[:-1]
    elif s.endswith("m"):
        mult = 1_000_000.0
        s = s[:-1]
    m = re.search(r"-?\d+(?:\.\d+)?", s)
    if not m:
        return 0
    try:
        return max(0, int(round(float(m.group(0)) * mult)))
    except ValueError:
        return 0


def _detect_platform(headers: list[str], requested: str | None = None) -> str:
    req = (requested or "").strip().lower()
    if req in VALID_PLATFORMS:
        return req
    joined = " ".join(h.strip().lower() for h in headers)
    if any(k in joined for k in ("impressions", "tweet id", "post id", "bookmarks", "reposts", "retweets")):
        return "x"
    if any(k in joined for k in ("笔记", "note_id", "小红书", "收藏")) and "播放" not in joined:
        return "xiaohongshu"
    if any(k in joined for k in ("播放", "作品", "抖音", "video_id")):
        return "douyin"
    return "xiaohongshu"


def _map_columns(headers: list[str]) -> dict[str, str]:
    col_map: dict[str, str] = {}
    norm_headers = [(h, h.strip().lower()) for h in headers if h and h.strip()]
    for canonical, aliases in FIELD_ALIASES.items():
        for orig, low in norm_headers:
            if low in aliases:
                col_map[canonical] = orig
                break
        if canonical not in col_map:
            for orig, low in norm_headers:
                if any(a in low for a in aliases if len(a) >= 2):
                    col_map[canonical] = orig
                    break
    return col_map


def _normalize_date(raw: str) -> str:
    s = (raw or "").strip()
    if not s:
        return datetime.now().strftime("%Y-%m-%d")
    m = re.search(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", s)
    if m:
        return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    return s[:24]


def import_metrics_csv(
    csv_text: str,
    *,
    platform: str = "auto",
    dry_run: bool = False,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Parse X / Xiaohongshu / Douyin analytics CSV and backfill metrics into state_db."""
    cleaned = (csv_text or "").lstrip("\ufeff").strip()
    if not cleaned:
        raise ValueError("CSV 内容为空")

    reader = csv.DictReader(io.StringIO(cleaned))
    headers = list(reader.fieldnames or [])
    if not headers:
        raise ValueError("无法识别 CSV 表头，请确认文件为标准逗号分隔 CSV")

    detected_plat = _detect_platform(headers, requested=platform)
    col_map = _map_columns(headers)
    if "title" not in col_map and "external_id" not in col_map:
        raise ValueError("CSV 缺少可识别的标题或 ID 列（如 title / Post text / 笔记标题 / 作品标题）")

    parsed_rows: list[dict[str, Any]] = []
    for raw_row in reader:
        if not isinstance(raw_row, dict):
            continue
        title = str(raw_row.get(col_map.get("title", ""), "") or "").strip()
        ext_id = str(raw_row.get(col_map.get("external_id", ""), "") or "").strip()
        if not title and not ext_id:
            continue
        pub_at = _normalize_date(str(raw_row.get(col_map.get("published_at", ""), "") or ""))
        fmt = str(raw_row.get(col_map.get("format_id", ""), "") or "").strip() or "imported_csv"
        views = parse_metric_number(raw_row.get(col_map.get("views", ""), 0))
        likes = parse_metric_number(raw_row.get(col_map.get("likes", ""), 0))
        comments = parse_metric_number(raw_row.get(col_map.get("comments", ""), 0))
        saves = parse_metric_number(raw_row.get(col_map.get("saves", ""), 0))
        shares = parse_metric_number(raw_row.get(col_map.get("shares", ""), 0))
        if not ext_id:
            digest = hashlib.sha1(f"{detected_plat}:{title[:120]}".encode("utf-8")).hexdigest()[:12]
            ext_id = f"csv_{detected_plat}_{digest}"
        parsed_rows.append(
            {
                "platform": detected_plat,
                "external_id": ext_id[:120],
                "title": (title or ext_id)[:180],
                "format_id": fmt[:60],
                "published_at": pub_at,
                "views": views,
                "likes": likes,
                "comments": comments,
                "saves": saves,
                "shares": shares,
            }
        )

    if not parsed_rows:
        raise ValueError("CSV 中未解析到任何有效数据行")

    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "platform": detected_plat,
            "row_count": len(parsed_rows),
            "mapped_columns": col_map,
            "sample_rows": parsed_rows[:8],
        }

    updated_count = 0
    inserted_count = 0
    now_iso = datetime.now().astimezone().isoformat(timespec="seconds")
    conn = state_db._connect(db_path)
    try:
        for r in parsed_rows:
            hit = conn.execute(
                "SELECT id, external_id FROM content_items WHERE platform = ? AND (external_id = ? OR title = ?) ORDER BY id DESC LIMIT 1",
                (r["platform"], r["external_id"], r["title"]),
            ).fetchone()
            if hit:
                conn.execute(
                    """
                    UPDATE content_items
                    SET status = 'published',
                        views = MAX(views, ?),
                        likes = MAX(likes, ?),
                        comments = MAX(comments, ?),
                        saves = MAX(saves, ?),
                        shares = MAX(shares, ?),
                        published_at = COALESCE(NULLIF(published_at, ''), ?),
                        updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        r["views"],
                        r["likes"],
                        r["comments"],
                        r["saves"],
                        r["shares"],
                        r["published_at"],
                        now_iso,
                        hit["id"],
                    ),
                )
                updated_count += 1
            else:
                state_db._upsert_content_item(
                    conn,
                    platform=r["platform"],
                    external_id=r["external_id"],
                    title=r["title"],
                    format_id=r["format_id"],
                    status="published",
                    published_at=r["published_at"],
                    views=r["views"],
                    likes=r["likes"],
                    comments=r["comments"],
                    saves=r["saves"],
                    shares=r["shares"],
                    extra={"source": "csv_backfill"},
                )
                inserted_count += 1
        conn.commit()
    finally:
        conn.close()

    return {
        "ok": True,
        "dry_run": False,
        "platform": detected_plat,
        "row_count": len(parsed_rows),
        "updated_count": updated_count,
        "inserted_count": inserted_count,
        "mapped_columns": col_map,
    }
