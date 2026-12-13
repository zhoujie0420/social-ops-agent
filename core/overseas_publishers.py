#!/usr/bin/env python3
"""Official OAuth 2.0 publishing adapters for overseas DTC platforms (stdlib only).

Supports:
- `tiktok`: TikTok Content Posting API v2 (Inbox Draft / PULL_FROM_URL)
- `instagram`: Instagram Graph API (2-step Container Create -> Media Publish)
- `youtube_shorts`: YouTube Data API v3 (Resumable Video Upload with #Shorts)
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

from core import plugins

TIKTOK_INIT_URL = "https://open.tiktokapis.com/v2/post/publish/inbox/video/init/"
IG_GRAPH_BASE = "https://graph.facebook.com/v21.0"
YT_UPLOAD_INIT_URL = "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status"

PLUGIN_BY_ID = {p["id"]: p for p in plugins.OVERSEAS_PLUGINS}


def _mask(val: str) -> str:
    s = (val or "").strip()
    if not s:
        return ""
    if len(s) <= 8:
        return "*" * len(s)
    return f"{s[:4]}...{s[-4:]}"


def get_overseas_publisher_status() -> dict[str, Any]:
    tt_tok = (os.environ.get("SOA_TIKTOK_ACCESS_TOKEN") or "").strip()
    ig_tok = (os.environ.get("SOA_IG_ACCESS_TOKEN") or "").strip()
    ig_uid = (os.environ.get("SOA_IG_USER_ID") or "").strip()
    yt_tok = (os.environ.get("SOA_YT_ACCESS_TOKEN") or "").strip()
    return {
        "tiktok": {
            "configured": bool(tt_tok),
            "token_masked": _mask(tt_tok),
            "env_vars": ["SOA_TIKTOK_ACCESS_TOKEN"],
        },
        "instagram": {
            "configured": bool(ig_tok and ig_uid),
            "token_masked": _mask(ig_tok),
            "user_id_set": bool(ig_uid),
            "env_vars": ["SOA_IG_ACCESS_TOKEN", "SOA_IG_USER_ID"],
        },
        "youtube_shorts": {
            "configured": bool(yt_tok),
            "token_masked": _mask(yt_tok),
            "env_vars": ["SOA_YT_ACCESS_TOKEN"],
        },
    }


def validate_overseas_payload(platform: str, *, title: str = "", caption: str = "") -> dict[str, Any]:
    spec = PLUGIN_BY_ID.get(platform)
    if not spec:
        raise ValueError(f"Unsupported overseas platform: {platform}")
    comp = spec.get("compliance") or {}
    max_chars = int(comp.get("max_caption_chars") or 2200)
    banned = [str(b).lower() for b in (comp.get("banned_patterns") or [])]

    combined = f"{title}\n{caption}".strip()
    errors: list[str] = []
    if not combined:
        errors.append("Title or caption cannot be empty")
    check_text = title if platform == "youtube_shorts" else (caption or title)
    if len(check_text) > max_chars:
        errors.append(f"Text exceeds {platform} limit ({len(check_text)} > {max_chars} chars)")
    low = combined.lower()
    for pat in banned:
        if pat in low:
            errors.append(f"Contains banned pattern for {platform}: '{pat}'")

    return {"passed": len(errors) == 0, "errors": errors, "platform": platform}


def _http_json(
    method: str,
    url: str,
    *,
    headers: dict[str, str],
    payload: dict[str, Any] | None = None,
    opener: Callable[[urllib.request.Request, int], tuple[int, dict[str, str], bytes]] | None = None,
) -> tuple[int, dict[str, str], dict[str, Any]]:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    if opener is not None:
        status, resp_headers, raw = opener(req, 30)
    else:
        with urllib.request.urlopen(req, timeout=30) as resp:
            status = resp.status
            resp_headers = dict(resp.headers.items())
            raw = resp.read()
    body = json.loads(raw.decode("utf-8")) if raw else {}
    return status, resp_headers, body


def dispatch_overseas_publish(
    *,
    platform: str,
    title: str = "",
    caption: str = "",
    media_url: str = "",
    media_type: str = "VIDEO",
    privacy: str = "private",
    dry_run: bool = False,
    opener: Callable[[urllib.request.Request, int], tuple[int, dict[str, str], bytes]] | None = None,
) -> dict[str, Any]:
    plat = (platform or "").strip().lower()
    if plat not in PLUGIN_BY_ID:
        raise ValueError(f"Unsupported overseas platform: {platform}")

    comp = validate_overseas_payload(plat, title=title, caption=caption)
    if not comp["passed"]:
        return {"ok": False, "platform": plat, "dry_run": dry_run, "compliance": comp, "error": "; ".join(comp["errors"])}

    clean_media_url = (media_url or "").strip()
    if clean_media_url and not (clean_media_url.startswith("https://") or clean_media_url.startswith("http://")):
        raise ValueError("media_url must be an https:// or http:// URL")

    if plat == "tiktok":
        token = (os.environ.get("SOA_TIKTOK_ACCESS_TOKEN") or "").strip()
        req_body = {
            "source_info": {
                "source": "PULL_FROM_URL",
                "video_url": clean_media_url,
            }
        }
        if dry_run:
            return {
                "ok": True,
                "dry_run": True,
                "platform": plat,
                "configured": bool(token),
                "compliance": comp,
                "preview": {"endpoint": TIKTOK_INIT_URL, "payload": req_body},
            }
        if not token:
            return {"ok": False, "platform": plat, "error": "Missing SOA_TIKTOK_ACCESS_TOKEN"}
        if not clean_media_url:
            return {"ok": False, "platform": plat, "error": "TikTok PULL_FROM_URL requires media_url"}
        _, _, resp = _http_json(
            "POST",
            TIKTOK_INIT_URL,
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"},
            payload=req_body,
            opener=opener,
        )
        pub_id = str((resp.get("data") or {}).get("publish_id") or "")
        return {"ok": bool(pub_id), "platform": plat, "external_id": pub_id, "response": resp}

    if plat == "instagram":
        token = (os.environ.get("SOA_IG_ACCESS_TOKEN") or "").strip()
        ig_uid = (os.environ.get("SOA_IG_USER_ID") or "").strip()
        is_video = (media_type or "VIDEO").upper() in ("VIDEO", "REELS")
        create_payload: dict[str, Any] = {"caption": (caption or title).strip(), "access_token": "***"}
        if is_video:
            create_payload["media_type"] = "REELS"
            create_payload["video_url"] = clean_media_url
        else:
            create_payload["image_url"] = clean_media_url
        create_url = f"{IG_GRAPH_BASE}/{ig_uid or '{ig_user_id}'}/media"
        publish_url = f"{IG_GRAPH_BASE}/{ig_uid or '{ig_user_id}'}/media_publish"
        if dry_run:
            return {
                "ok": True,
                "dry_run": True,
                "platform": plat,
                "configured": bool(token and ig_uid),
                "compliance": comp,
                "preview": {"create_endpoint": create_url, "publish_endpoint": publish_url, "payload": create_payload},
            }
        if not token or not ig_uid:
            return {"ok": False, "platform": plat, "error": "Missing SOA_IG_ACCESS_TOKEN or SOA_IG_USER_ID"}
        if not clean_media_url:
            return {"ok": False, "platform": plat, "error": "Instagram Graph API requires a public https:// media_url"}
        live_create = {**create_payload, "access_token": token}
        _, _, c_resp = _http_json(
            "POST",
            f"{IG_GRAPH_BASE}/{ig_uid}/media",
            headers={"Content-Type": "application/json"},
            payload=live_create,
            opener=opener,
        )
        creation_id = str(c_resp.get("id") or "")
        if not creation_id:
            return {"ok": False, "platform": plat, "error": f"Instagram container creation failed: {c_resp}"}
        _, _, p_resp = _http_json(
            "POST",
            f"{IG_GRAPH_BASE}/{ig_uid}/media_publish",
            headers={"Content-Type": "application/json"},
            payload={"creation_id": creation_id, "access_token": token},
            opener=opener,
        )
        media_id = str(p_resp.get("id") or "")
        return {"ok": bool(media_id), "platform": plat, "external_id": media_id, "creation_id": creation_id, "response": p_resp}

    if plat == "youtube_shorts":
        token = (os.environ.get("SOA_YT_ACCESS_TOKEN") or "").strip()
        yt_title = (title or caption).strip()
        if "#shorts" not in yt_title.lower() and len(yt_title) + 8 <= 100:
            yt_title = f"{yt_title} #Shorts"
        safe_privacy = privacy if privacy in ("private", "unlisted", "public") else "private"
        meta = {
            "snippet": {
                "title": yt_title[:100],
                "description": (caption or title).strip(),
                "categoryId": "22",
            },
            "status": {"privacyStatus": safe_privacy, "selfDeclaredMadeForKids": False},
        }
        if dry_run:
            return {
                "ok": True,
                "dry_run": True,
                "platform": plat,
                "configured": bool(token),
                "compliance": comp,
                "preview": {"endpoint": YT_UPLOAD_INIT_URL, "metadata": meta},
            }
        if not token:
            return {"ok": False, "platform": plat, "error": "Missing SOA_YT_ACCESS_TOKEN"}
        status, hdrs, resp = _http_json(
            "POST",
            YT_UPLOAD_INIT_URL,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json; charset=UTF-8",
                "X-Upload-Content-Type": "video/mp4",
            },
            payload=meta,
            opener=opener,
        )
        upload_url = hdrs.get("Location") or hdrs.get("location") or ""
        return {
            "ok": status in (200, 201) and bool(upload_url),
            "platform": plat,
            "upload_session_url": upload_url,
            "response": resp,
        }

    raise ValueError(f"Unsupported overseas platform: {plat}")
