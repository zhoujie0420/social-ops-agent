#!/usr/bin/env python3
"""Overseas platform plugin catalog & per-workspace activation (stdlib only)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from core import state_db

OVERSEAS_PLUGINS: list[dict[str, Any]] = [
    {
        "id": "tiktok",
        "name": "TikTok Short Video",
        "region": "Global / US / SEA",
        "format": "9:16 Vertical Video (1080×1920, 15–60s)",
        "official_api": "TikTok Content Posting API (Direct Post / Inbox Draft)",
        "reuses_engine": "Remotion 9:16 Video Engine + Edge-TTS",
        "compliance": {
            "max_caption_chars": 2200,
            "recommended_hashtags": "3–5 niche tags",
            "disclosure_required": True,
            "banned_patterns": ["guaranteed viral", "link in bio spam", "unverified medical claims"],
        },
        "creator_url": "https://www.tiktok.com/tiktokstudio/upload",
    },
    {
        "id": "instagram",
        "name": "Instagram Reels & Carousel",
        "region": "Global / NA / EU",
        "format": "4:5 Carousel (1080×1350) & 9:16 Reels (1080×1920)",
        "official_api": "Instagram Graph API (Business / Creator Container Publish)",
        "reuses_engine": "Headless Chrome Carousel Renderer + Remotion 9:16",
        "compliance": {
            "max_caption_chars": 2200,
            "recommended_hashtags": "3–8 relevant tags",
            "disclosure_required": False,
            "banned_patterns": ["follow for follow", "engagement pod", "watermarked TikTok logo"],
        },
        "creator_url": "https://business.facebook.com/latest/composer",
    },
    {
        "id": "youtube_shorts",
        "name": "YouTube Shorts",
        "region": "Global",
        "format": "9:16 Vertical Video (1080×1920, ≤60s)",
        "official_api": "YouTube Data API v3 (`videos.insert` + OAuth 2.0)",
        "reuses_engine": "Remotion 9:16 Video Engine + Edge-TTS",
        "compliance": {
            "max_caption_chars": 100,
            "recommended_hashtags": "#Shorts + 2 topic tags",
            "disclosure_required": True,
            "banned_patterns": ["clickbait misleading title", "reused unedited compilation"],
        },
        "creator_url": "https://studio.youtube.com/",
    },
]

PLUGIN_IDS = {p["id"] for p in OVERSEAS_PLUGINS}


def _plugins_path(runtime_dir: Path | None = None) -> Path:
    base = runtime_dir.resolve() if runtime_dir is not None else state_db.RUNTIME_DIR.resolve()
    return base / "plugins.json"


def _load_enabled_ids(runtime_dir: Path | None = None) -> list[str]:
    p = _plugins_path(runtime_dir)
    if not p.exists():
        return []
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
        ids = raw.get("enabled") if isinstance(raw, dict) else []
        return [str(x) for x in ids if str(x) in PLUGIN_IDS]
    except Exception:
        return []


def list_plugins(runtime_dir: Path | None = None) -> dict[str, Any]:
    enabled_set = set(_load_enabled_ids(runtime_dir))
    plugins = [{**p, "enabled": p["id"] in enabled_set} for p in OVERSEAS_PLUGINS]
    return {"enabled": sorted(enabled_set), "plugins": plugins}


def toggle_plugin(plugin_id: str, enabled: bool, runtime_dir: Path | None = None) -> dict[str, Any]:
    clean = (plugin_id or "").strip().lower()
    if clean not in PLUGIN_IDS:
        raise ValueError(f"Unknown plugin: {plugin_id}")
    cur = set(_load_enabled_ids(runtime_dir))
    if enabled:
        cur.add(clean)
    else:
        cur.discard(clean)
    p = _plugins_path(runtime_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"enabled": sorted(cur)}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return list_plugins(runtime_dir)
