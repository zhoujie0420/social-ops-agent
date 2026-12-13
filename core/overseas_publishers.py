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
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

from core import assets, plugins, state_db

TIKTOK_INIT_URL = "https://open.tiktokapis.com/v2/post/publish/inbox/video/init/"
IG_GRAPH_BASE = "https://graph.facebook.com/v21.0"
YT_UPLOAD_INIT_URL = "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status"
ALLOWED_VIDEO_EXTS = {".mp4", ".mov", ".webm"}
MAX_YT_UPLOAD_BYTES = 256 * 1024 * 1024  # 256 MB safety cap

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


def _resolve_runtime_video(video_path: str, *, runtime_dir: Path | None = None) -> Path:
    raw = (video_path or "").strip()
    if not raw:
        raise ValueError("video_path is empty")
    if raw.startswith("/media/"):
        raw = raw[len("/media/"):]
    raw = raw.lstrip("/")
    rt_root = (runtime_dir or state_db.RUNTIME_DIR).resolve()
    target = (rt_root / raw).resolve()
    if not target.is_relative_to(rt_root):
        raise ValueError("video_path must stay inside the active workspace runtime directory")
    if target.suffix.lower() not in ALLOWED_VIDEO_EXTS:
        raise ValueError(f"Unsupported video extension '{target.suffix}'; allowed: {', '.join(sorted(ALLOWED_VIDEO_EXTS))}")
    if not target.is_file():
        raise ValueError(f"Local video file not found: {raw}")
    size = target.stat().st_size
    if size <= 0:
        raise ValueError("Local video file is empty")
    if size > MAX_YT_UPLOAD_BYTES:
        raise ValueError(f"Local video exceeds {MAX_YT_UPLOAD_BYTES // (1024 * 1024)} MB upload cap")
    return target


def _http_request(
    method: str,
    url: str,
    *,
    headers: dict[str, str],
    data: bytes | None = None,
    timeout: int = 30,
    opener: Callable[[urllib.request.Request, int], tuple[int, dict[str, str], bytes]] | None = None,
) -> tuple[int, dict[str, str], dict[str, Any]]:
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    if opener is not None:
        status, resp_headers, raw = opener(req, timeout)
    else:
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                status = resp.status
                resp_headers = dict(resp.headers.items())
                raw = resp.read()
        except urllib.error.HTTPError as exc:
            raw = exc.read() if exc.fp else b""
            resp_headers = dict(exc.headers.items()) if exc.headers else {}
            status = exc.code
            try:
                err_body = json.loads(raw.decode("utf-8", errors="replace")) if raw else {}
            except Exception:
                err_body = {"raw": raw.decode("utf-8", errors="replace")[:400]}
            return status, resp_headers, err_body
    try:
        body = json.loads(raw.decode("utf-8", errors="replace")) if raw else {}
    except Exception:
        body = {"raw": raw.decode("utf-8", errors="replace")[:400]}
    return status, resp_headers, body


def _http_json(
    method: str,
    url: str,
    *,
    headers: dict[str, str],
    payload: dict[str, Any] | None = None,
    opener: Callable[[urllib.request.Request, int], tuple[int, dict[str, str], bytes]] | None = None,
) -> tuple[int, dict[str, str], dict[str, Any]]:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    return _http_request(method, url, headers=headers, data=data, timeout=30, opener=opener)


def dispatch_overseas_publish(
    *,
    platform: str,
    title: str = "",
    caption: str = "",
    media_url: str = "",
    video_path: str = "",
    media_type: str = "VIDEO",
    privacy: str = "private",
    dry_run: bool = False,
    ig_poll_attempts: int = 10,
    ig_poll_interval: float = 3.0,
    sleep_fn: Callable[[float], None] = time.sleep,
    runtime_dir: Path | None = None,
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
        status, _, resp = _http_json(
            "POST",
            TIKTOK_INIT_URL,
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"},
            payload=req_body,
            opener=opener,
        )
        pub_id = str((resp.get("data") or {}).get("publish_id") or "")
        if status >= 400 or not pub_id:
            return {"ok": False, "platform": plat, "status_code": status, "error": f"TikTok API error ({status}): {resp}", "response": resp}
        return {"ok": True, "platform": plat, "external_id": pub_id, "response": resp}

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
                "preview": {
                    "create_endpoint": create_url,
                    "poll_container_status": is_video,
                    "publish_endpoint": publish_url,
                    "payload": create_payload,
                },
            }
        if not token or not ig_uid:
            return {"ok": False, "platform": plat, "error": "Missing SOA_IG_ACCESS_TOKEN or SOA_IG_USER_ID"}
        if not clean_media_url:
            return {"ok": False, "platform": plat, "error": "Instagram Graph API requires a public https:// media_url"}
        live_create = {**create_payload, "access_token": token}
        c_status, _, c_resp = _http_json(
            "POST",
            f"{IG_GRAPH_BASE}/{ig_uid}/media",
            headers={"Content-Type": "application/json"},
            payload=live_create,
            opener=opener,
        )
        creation_id = str(c_resp.get("id") or "")
        if c_status >= 400 or not creation_id:
            return {"ok": False, "platform": plat, "status_code": c_status, "error": f"Instagram container creation failed: {c_resp}"}

        container_status = "FINISHED"
        if is_video and ig_poll_attempts > 0:
            container_status = "IN_PROGRESS"
            qs = urllib.parse.urlencode({"fields": "status_code", "access_token": token})
            status_url = f"{IG_GRAPH_BASE}/{creation_id}?{qs}"
            for attempt in range(max(1, int(ig_poll_attempts))):
                st_code_http, _, st_resp = _http_json(
                    "GET",
                    status_url,
                    headers={"Accept": "application/json"},
                    payload=None,
                    opener=opener,
                )
                container_status = str(st_resp.get("status_code") or "").upper() or ("FINISHED" if st_code_http == 200 else "ERROR")
                if container_status == "FINISHED":
                    break
                if container_status in ("ERROR", "EXPIRED"):
                    return {
                        "ok": False,
                        "platform": plat,
                        "creation_id": creation_id,
                        "container_status": container_status,
                        "error": f"Instagram video container failed with status={container_status}: {st_resp}",
                    }
                if attempt + 1 < int(ig_poll_attempts) and ig_poll_interval > 0:
                    sleep_fn(ig_poll_interval)
            if container_status != "FINISHED":
                return {
                    "ok": False,
                    "platform": plat,
                    "creation_id": creation_id,
                    "container_status": container_status,
                    "error": f"Instagram video container not ready after polling (status={container_status})",
                }

        p_status, _, p_resp = _http_json(
            "POST",
            f"{IG_GRAPH_BASE}/{ig_uid}/media_publish",
            headers={"Content-Type": "application/json"},
            payload={"creation_id": creation_id, "access_token": token},
            opener=opener,
        )
        media_id = str(p_resp.get("id") or "")
        if p_status >= 400 or not media_id:
            return {
                "ok": False,
                "platform": plat,
                "status_code": p_status,
                "creation_id": creation_id,
                "error": f"Instagram media_publish failed: {p_resp}",
                "response": p_resp,
            }
        return {
            "ok": True,
            "platform": plat,
            "external_id": media_id,
            "creation_id": creation_id,
            "container_status": container_status,
            "response": p_resp,
        }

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
        resolved_video: Path | None = None
        if (video_path or "").strip():
            resolved_video = _resolve_runtime_video(video_path, runtime_dir=runtime_dir)
        if dry_run:
            preview: dict[str, Any] = {"endpoint": YT_UPLOAD_INIT_URL, "metadata": meta}
            if resolved_video is not None:
                preview["video_file"] = resolved_video.name
                preview["video_bytes"] = resolved_video.stat().st_size
                preview["will_upload_binary"] = True
            return {
                "ok": True,
                "dry_run": True,
                "platform": plat,
                "configured": bool(token),
                "compliance": comp,
                "preview": preview,
            }
        if not token:
            return {"ok": False, "platform": plat, "error": "Missing SOA_YT_ACCESS_TOKEN"}

        init_headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Type": "video/mp4",
        }
        video_bytes: bytes | None = None
        if resolved_video is not None:
            video_bytes = resolved_video.read_bytes()
            init_headers["X-Upload-Content-Length"] = str(len(video_bytes))

        status, hdrs, resp = _http_json(
            "POST",
            YT_UPLOAD_INIT_URL,
            headers=init_headers,
            payload=meta,
            opener=opener,
        )
        upload_url = hdrs.get("Location") or hdrs.get("location") or ""
        if status not in (200, 201) or not upload_url:
            return {
                "ok": False,
                "platform": plat,
                "status_code": status,
                "error": f"YouTube resumable upload init failed ({status}): {resp}",
                "response": resp,
            }

        if video_bytes is not None:
            up_status, _, up_resp = _http_request(
                "PUT",
                upload_url,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "video/mp4",
                    "Content-Length": str(len(video_bytes)),
                },
                data=video_bytes,
                timeout=300,
                opener=opener,
            )
            video_id = str(up_resp.get("id") or "")
            if up_status not in (200, 201) or not video_id:
                return {
                    "ok": False,
                    "platform": plat,
                    "status_code": up_status,
                    "upload_session_url": upload_url,
                    "error": f"YouTube video binary upload failed ({up_status}): {up_resp}",
                    "response": up_resp,
                }
            return {
                "ok": True,
                "platform": plat,
                "external_id": video_id,
                "uploaded_bytes": len(video_bytes),
                "upload_session_url": upload_url,
                "response": up_resp,
            }

        return {
            "ok": True,
            "platform": plat,
            "upload_session_url": upload_url,
            "response": resp,
        }

    raise ValueError(f"Unsupported overseas platform: {plat}")


_DOUYIN_LOCAL_TAGS_RE = re.compile(r"#(?:抖音前沿科技首发计划|AI新星计划|抖音小助手|热门|上热门)\s*", re.IGNORECASE)
_HASHTAG_RE = re.compile(r"#[^\s#]+")


def list_overseas_media_candidates(runtime_dir: Path | None = None) -> list[dict[str, Any]]:
    """List workspace rendered Douyin MP4s and Media Asset Library files for 1-click overseas selection."""
    rt = (runtime_dir or state_db.RUNTIME_DIR).resolve()
    items: list[dict[str, Any]] = []

    dy_root = rt / "douyin" / "drafts"
    if dy_root.is_dir():
        for ep_dir in sorted(dy_root.iterdir(), reverse=True):
            if not ep_dir.is_dir():
                continue
            out_dir = ep_dir / "output"
            if not out_dir.is_dir():
                continue
            mp4s = sorted(out_dir.glob("*.mp4"))
            if not mp4s:
                continue
            ep_title = ep_dir.name
            ep_json_path = ep_dir / "episode.json"
            if ep_json_path.is_file():
                try:
                    ep_obj = json.loads(ep_json_path.read_text(encoding="utf-8"))
                    ep_title = str((ep_obj.get("publish") or {}).get("title") or ep_dir.name)
                except Exception:
                    pass
            mp4 = mp4s[0]
            try:
                sz = mp4.stat().st_size
            except OSError:
                sz = 0
            items.append(
                {
                    "id": f"dy_{ep_dir.name}",
                    "source": "douyin_render",
                    "episode_id": ep_dir.name,
                    "label": f"[抖音成片 · {ep_dir.name}] {ep_title[:42]}",
                    "media_type": "VIDEO",
                    "path": f"/media/douyin/drafts/{ep_dir.name}/output/{mp4.name}",
                    "size_bytes": sz,
                }
            )

    orig_rt = state_db.RUNTIME_DIR
    try:
        if runtime_dir is not None:
            state_db.RUNTIME_DIR = rt
        for asset in assets.list_assets():
            mtype = "VIDEO" if asset.get("kind") == "video" else "IMAGE"
            url = str(asset.get("url") or "")
            if not url:
                continue
            items.append(
                {
                    "id": str(asset.get("id") or url),
                    "source": "media_library",
                    "label": f"[素材库 · {mtype}] {asset.get('original_name') or asset.get('filename')}",
                    "media_type": mtype,
                    "path": url,
                    "size_bytes": int(asset.get("size_bytes") or 0),
                    "tags": list(asset.get("tags") or []),
                }
            )
    finally:
        if runtime_dir is not None:
            state_db.RUNTIME_DIR = orig_rt

    return items


def adapt_douyin_episode_for_overseas(episode: dict[str, Any], platform: str) -> dict[str, Any]:
    """Adapt a Douyin 9:16 episode dict into a compliant TikTok / Instagram Reels / YouTube Shorts draft."""
    plat = (platform or "tiktok").strip().lower()
    if plat not in PLUGIN_BY_ID:
        raise ValueError(f"Unsupported overseas platform: {platform}")

    spec = PLUGIN_BY_ID[plat]
    max_chars = int((spec.get("compliance") or {}).get("max_caption_chars") or 2200)

    raw_title = str((episode.get("publish") or {}).get("title") or episode.get("title") or episode.get("id") or "").strip()
    clean_title = _DOUYIN_LOCAL_TAGS_RE.sub("", raw_title)
    clean_title = _HASHTAG_RE.sub("", clean_title).strip()
    if not clean_title:
        cover = episode.get("cover") or {}
        clean_title = " ".join(x for x in (str(cover.get("line1") or "").strip(), str(cover.get("line2") or "").strip()) if x) or "AI Workflow Breakdown"

    if plat == "youtube_shorts":
        if "#shorts" not in clean_title.lower():
            base = clean_title[: max(1, 100 - 8)].rstrip()
            final_title = f"{base} #Shorts"
        else:
            final_title = clean_title[:100]
    else:
        final_title = clean_title[:100]

    beats = episode.get("beats") or []
    bullet_lines: list[str] = []
    for b in beats[:5]:
        if not isinstance(b, dict):
            continue
        hl = str(b.get("headline") or "").strip()
        nar = str(b.get("subtitle") or b.get("narration") or "").strip()
        line = f"• {hl}: {nar}" if (hl and nar and hl not in nar) else (f"• {nar or hl}" if (nar or hl) else "")
        if line:
            bullet_lines.append(line)

    tag_map = {
        "tiktok": "#AIWorkflow #TechTools #Productivity #BuildInPublic",
        "instagram": "#AIWorkflow #CreatorTools #TechTips #Productivity #Reels",
        "youtube_shorts": "#Shorts #AIWorkflow #TechTools",
    }
    footer_tags = tag_map.get(plat, "#AIWorkflow")
    body_parts = [clean_title]
    if bullet_lines:
        body_parts.append("\n".join(bullet_lines))
    body_parts.append(footer_tags)
    caption = "\n\n".join(p for p in body_parts if p).strip()
    if plat != "youtube_shorts" and len(caption) > max_chars:
        caption = caption[: max(1, max_chars - 1)].rstrip()

    comp = validate_overseas_payload(plat, title=final_title, caption=caption)
    return {
        "ok": True,
        "platform": plat,
        "title": final_title,
        "caption": caption,
        "media_type": "VIDEO",
        "privacy": "private",
        "video_path": str(episode.get("video_url") or ""),
        "compliance": comp,
    }
