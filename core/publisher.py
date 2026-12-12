#!/usr/bin/env python3
"""Unified server publishing pipeline & adapters (stdlib only).

Supports three server-safe publishing paths:
1. `x_api_v2`: Official X API v2 (`POST /2/tweets` + chunked media upload) with OAuth 1.0a HMAC-SHA1.
2. `browser_handoff`: Stages rendered PNG/MP4 + manifest for human-in-the-loop publishing via `/browser/` (noVNC).
3. `edge_worker`: Pull-queue mode for a home-broadband / AdsPower local Edge Worker polling over HTTPS.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import mimetypes
import os
import secrets
import shutil
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

from core import guardrails, notifier, state_db, workspaces

VALID_PLATFORMS = ("x", "xiaohongshu", "douyin")
VALID_MODES = ("x_api_v2", "browser_handoff", "edge_worker")
CREATOR_URLS = {
    "x": "https://x.com/compose/post",
    "xiaohongshu": "https://creator.xiaohongshu.com/publish/publish",
    "douyin": "https://creator.douyin.com/creator-micro/content/upload",
}
X_TWEETS_URL = "https://api.x.com/2/tweets"
X_MEDIA_UPLOAD_URL = "https://upload.twitter.com/1.1/media/upload.json"
HANDOFF_CONTAINER_ROOT = "/home/seluser/handoff"


def _mask_secret(val: str) -> str:
    s = (val or "").strip()
    if not s:
        return ""
    if len(s) <= 8:
        return "*" * len(s)
    return f"{s[:4]}...{s[-4:]}"


def _strip_yaml_scalar(raw: str) -> str:
    val = raw.split("#", 1)[0].strip()
    if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
        return val[1:-1]
    return val


def _yaml_quote(value: str) -> str:
    return (value or "").replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ").strip()


def _parse_publishing_yaml(path: Path) -> dict[str, Any]:
    cfg: dict[str, Any] = {
        "x_api": {
            "api_key": "",
            "api_secret": "",
            "access_token": "",
            "access_token_secret": "",
        }
    }
    if not path.exists():
        return cfg

    in_pub = False
    in_x_api = False
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        line = raw_line.strip()
        if indent == 0:
            in_pub = line.startswith("publishing:")
            in_x_api = False
            continue
        if not in_pub:
            continue
        if indent == 2:
            in_x_api = line.startswith("x_api:")
            continue
        if in_x_api and indent >= 4 and ":" in line:
            k, v = line.split(":", 1)
            key = k.strip()
            if key in cfg["x_api"]:
                cfg["x_api"][key] = _strip_yaml_scalar(v)
    return cfg


def load_publishing_config() -> dict[str, Any]:
    """Load publishing credentials with environment variable precedence."""
    cfg = _parse_publishing_yaml(notifier.LOCAL_CONFIG_PATH)
    x_cfg = cfg["x_api"]
    env_map = {
        "api_key": "SOA_X_API_KEY",
        "api_secret": "SOA_X_API_SECRET",
        "access_token": "SOA_X_ACCESS_TOKEN",
        "access_token_secret": "SOA_X_ACCESS_TOKEN_SECRET",
    }
    for field, env_name in env_map.items():
        if os.environ.get(env_name):
            x_cfg[field] = os.environ[env_name].strip()
    return cfg


def save_publishing_config(
    *,
    api_key: str | None = None,
    api_secret: str | None = None,
    access_token: str | None = None,
    access_token_secret: str | None = None,
    clear_x_api: bool = False,
) -> dict[str, Any]:
    """Persist X API v2 credentials into active workspace accounts.local.yaml."""
    path = notifier.LOCAL_CONFIG_PATH
    cur = _parse_publishing_yaml(path)
    x_cfg = cur["x_api"]

    if clear_x_api:
        for k in list(x_cfg.keys()):
            x_cfg[k] = ""
    else:
        updates = {
            "api_key": api_key,
            "api_secret": api_secret,
            "access_token": access_token,
            "access_token_secret": access_token_secret,
        }
        for k, v in updates.items():
            if v is not None and v.strip():
                x_cfg[k] = v.strip()

    block = [
        "publishing:",
        "  x_api:",
        f'    api_key: "{_yaml_quote(x_cfg["api_key"])}"',
        f'    api_secret: "{_yaml_quote(x_cfg["api_secret"])}"',
        f'    access_token: "{_yaml_quote(x_cfg["access_token"])}"',
        f'    access_token_secret: "{_yaml_quote(x_cfg["access_token_secret"])}"',
    ]

    existing_lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    kept: list[str] = []
    skipping = False
    for line in existing_lines:
        if line and not line[0].isspace():
            if line.startswith("publishing:"):
                skipping = True
                continue
            skipping = False
        if not skipping:
            kept.append(line)

    while kept and not kept[-1].strip():
        kept.pop()
    if kept:
        kept.append("")
    kept.extend(block)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(kept) + "\n", encoding="utf-8")
    return get_publisher_status()


def get_publisher_status(db_path: Path | None = None) -> dict[str, Any]:
    """Return masked publishing channel readiness & recent publish jobs."""
    cfg = load_publishing_config()
    x_cfg = cfg["x_api"]
    x_ready = all(bool(x_cfg.get(k)) for k in ("api_key", "api_secret", "access_token", "access_token_secret"))
    edge_token_set = bool((os.environ.get("SOA_EDGE_WORKER_TOKEN") or "").strip())
    jobs = state_db.list_publish_jobs(limit=30, db_path=db_path)
    counts = {
        "queued": sum(1 for j in jobs if j.get("status") == "queued"),
        "awaiting_confirm": sum(1 for j in jobs if j.get("status") == "awaiting_confirm"),
        "published": sum(1 for j in jobs if j.get("status") == "published"),
        "failed": sum(1 for j in jobs if j.get("status") == "failed"),
    }
    return {
        "x_api_v2": {
            "configured": x_ready,
            "api_key_masked": _mask_secret(x_cfg.get("api_key", "")),
            "access_token_masked": _mask_secret(x_cfg.get("access_token", "")),
            "source": "env" if any(os.environ.get(k) for k in ("SOA_X_API_KEY", "SOA_X_ACCESS_TOKEN")) else "accounts.local.yaml",
        },
        "browser_handoff": {
            "ready": True,
            "container_mount_root": HANDOFF_CONTAINER_ROOT,
        },
        "edge_worker": {
            "ready": True,
            "token_required": edge_token_set,
        },
        "counts": counts,
        "jobs": jobs,
    }


def verify_edge_token(auth_header: str | None) -> bool:
    """Validate optional Bearer token for Edge Worker endpoints."""
    expected = (os.environ.get("SOA_EDGE_WORKER_TOKEN") or "").strip()
    if not expected:
        return True
    raw = (auth_header or "").strip()
    if raw.lower().startswith("bearer "):
        raw = raw[7:].strip()
    return bool(raw) and hmac.compare_digest(raw, expected)


def _percent_encode(val: str) -> str:
    return urllib.parse.quote(str(val), safe="~-._")


def build_oauth1_header(
    *,
    method: str,
    url: str,
    consumer_key: str,
    consumer_secret: str,
    token: str,
    token_secret: str,
    extra_params: dict[str, str] | None = None,
    nonce: str | None = None,
    timestamp: str | None = None,
) -> str:
    """Build an RFC 5849 OAuth 1.0a HMAC-SHA1 Authorization header (stdlib only)."""
    oauth_params: dict[str, str] = {
        "oauth_consumer_key": consumer_key,
        "oauth_nonce": nonce or secrets.token_hex(16),
        "oauth_signature_method": "HMAC-SHA1",
        "oauth_timestamp": timestamp or str(int(time.time())),
        "oauth_token": token,
        "oauth_version": "1.0",
    }
    parsed = urllib.parse.urlsplit(url)
    base_url = f"{parsed.scheme.lower()}://{parsed.netloc.lower()}{parsed.path}"

    all_params: list[tuple[str, str]] = []
    for k, v in urllib.parse.parse_qsl(parsed.query, keep_blank_values=True):
        all_params.append((_percent_encode(k), _percent_encode(v)))
    for k, v in (extra_params or {}).items():
        all_params.append((_percent_encode(k), _percent_encode(v)))
    for k, v in oauth_params.items():
        all_params.append((_percent_encode(k), _percent_encode(v)))
    all_params.sort()

    param_str = "&".join(f"{k}={v}" for k, v in all_params)
    base_str = "&".join([method.upper(), _percent_encode(base_url), _percent_encode(param_str)])
    signing_key = f"{_percent_encode(consumer_secret)}&{_percent_encode(token_secret)}"
    digest = hmac.new(signing_key.encode("utf-8"), base_str.encode("utf-8"), hashlib.sha1).digest()
    oauth_params["oauth_signature"] = base64.b64encode(digest).decode("ascii")

    header_parts = [f'{_percent_encode(k)}="{_percent_encode(v)}"' for k, v in sorted(oauth_params.items())]
    return "OAuth " + ", ".join(header_parts)


def _x_upload_image(media_path: Path, x_cfg: dict[str, str]) -> str:
    """Upload a single image to X v1.1 media/upload endpoint (base64 media_data)."""
    raw_bytes = media_path.read_bytes()
    b64_data = base64.b64encode(raw_bytes).decode("ascii")
    form_params = {"media_data": b64_data}
    auth_header = build_oauth1_header(
        method="POST",
        url=X_MEDIA_UPLOAD_URL,
        consumer_key=x_cfg["api_key"],
        consumer_secret=x_cfg["api_secret"],
        token=x_cfg["access_token"],
        token_secret=x_cfg["access_token_secret"],
        extra_params=form_params,
    )
    body = urllib.parse.urlencode(form_params).encode("utf-8")
    req = urllib.request.Request(
        X_MEDIA_UPLOAD_URL,
        data=body,
        method="POST",
        headers={
            "Authorization": auth_header,
            "Content-Type": "application/x-www-form-urlencoded",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    media_id = str(res.get("media_id_string") or res.get("media_id") or "").strip()
    if not media_id:
        raise RuntimeError(f"X media upload did not return media_id: {res}")
    return media_id


def _x_post_tweet(text: str, media_ids: list[str], x_cfg: dict[str, str]) -> dict[str, Any]:
    payload: dict[str, Any] = {"text": text}
    if media_ids:
        payload["media"] = {"media_ids": media_ids}
    auth_header = build_oauth1_header(
        method="POST",
        url=X_TWEETS_URL,
        consumer_key=x_cfg["api_key"],
        consumer_secret=x_cfg["api_secret"],
        token=x_cfg["access_token"],
        token_secret=x_cfg["access_token_secret"],
    )
    req = urllib.request.Request(
        X_TWEETS_URL,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": auth_header,
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _resolve_runtime_media(rel_path: str) -> Path | None:
    rt = state_db.RUNTIME_DIR.resolve()
    cand = (rt / rel_path).resolve()
    try:
        cand.relative_to(rt)
    except ValueError:
        return None
    return cand if cand.exists() and cand.is_file() else None


def _collect_studio_snapshot(platform: str, episode_id: str | None = None) -> tuple[str, dict[str, Any], list[str]]:
    rt = state_db.RUNTIME_DIR.resolve()
    if platform == "x":
        draft_path = rt / "x" / "current_draft.json"
        if not draft_path.exists():
            raise ValueError("当前工作区暂无 X 草稿，请先在 X 工坊保存草稿")
        draft = json.loads(draft_path.read_text(encoding="utf-8"))
        text = str(draft.get("main_post") or "").strip()
        if not text:
            raise ValueError("X 主贴正文为空，无法加入发布队列")
        title = str(draft.get("card_headline") or text[:60]).strip()
        media = ["x/card.png"] if (rt / "x" / "card.png").exists() else []
        payload = {
            "platform": "x",
            "title": title,
            "body": text,
            "card_style": draft.get("card_style") or "terminal_dark",
            "format_id": draft.get("card_style") or "terminal_dark",
        }
        return title, payload, media

    if platform == "xiaohongshu":
        draft_path = rt / "xiaohongshu" / "current_draft.json"
        if not draft_path.exists():
            raise ValueError("当前工作区暂无小红书草稿，请先在小红书工坊保存草稿")
        draft = json.loads(draft_path.read_text(encoding="utf-8"))
        title = str(draft.get("title") or "").strip()
        body = str(draft.get("body") or "").strip()
        if not title or not body:
            raise ValueError("小红书标题或正文为空，无法加入发布队列")
        xhs_dir = rt / "xiaohongshu"
        media = [f"xiaohongshu/{p.name}" for p in sorted(xhs_dir.glob("card_*.png"))]
        payload = {
            "platform": "xiaohongshu",
            "title": title,
            "body": body,
            "hashtags": draft.get("hashtags") or [],
            "format_id": draft.get("format_id") or "life_comic",
        }
        return title, payload, media

    if platform == "douyin":
        ep_id = str(episode_id or "").strip()
        drafts_root = rt / "douyin" / "drafts"
        if not ep_id and drafts_root.exists():
            eps = sorted([p.name for p in drafts_root.iterdir() if p.is_dir() and (p / "script.json").exists()])
            ep_id = eps[-1] if eps else ""
        if not ep_id:
            raise ValueError("当前工作区暂无抖音期次脚本，请先选择或新建一期")
        ep_dir = (drafts_root / ep_id).resolve()
        try:
            ep_dir.relative_to(drafts_root.resolve())
        except ValueError:
            raise ValueError("非法的抖音期次 ID")
        script_path = ep_dir / "script.json"
        if not script_path.exists():
            raise ValueError(f"未找到抖音期次 {ep_id} 的 script.json")
        script = json.loads(script_path.read_text(encoding="utf-8"))
        title = str(script.get("title") or ep_id).strip()
        beats = script.get("beats") or []
        narration = "\n".join(str(b.get("narration") or b.get("subtitle") or "") for b in beats if isinstance(b, dict)).strip()
        media: list[str] = []
        for fname in ("video.mp4", "cover.png"):
            if (ep_dir / fname).exists():
                media.append(f"douyin/drafts/{ep_id}/{fname}")
        payload = {
            "platform": "douyin",
            "episode_id": ep_id,
            "title": title,
            "body": narration,
            "format_id": script.get("theme") or "dark",
        }
        return title, payload, media

    raise ValueError(f"不支持的平台: {platform}")


def _stage_handoff_bundle(job: dict[str, Any]) -> tuple[str, list[str]]:
    """Copy job media & write handoff_manifest.json into runtime/browser_handoff/<ws>/<job_id>/."""
    rt = state_db.RUNTIME_DIR.resolve()
    ws_slug = str(workspaces.list_workspaces().get("active") or "default")
    rel_dir = f"browser_handoff/{ws_slug}/{job['id']}"
    dest_dir = (rt / rel_dir).resolve()
    dest_dir.mkdir(parents=True, exist_ok=True)

    staged_files: list[str] = []
    for rel_media in job.get("media_paths") or []:
        src = _resolve_runtime_media(rel_media)
        if src:
            dst = dest_dir / src.name
            shutil.copy2(src, dst)
            staged_files.append(src.name)

    container_prefix = (
        f"{HANDOFF_CONTAINER_ROOT}/{rel_dir}"
        if ws_slug == "default"
        else f"{HANDOFF_CONTAINER_ROOT}/workspaces/{ws_slug}/{rel_dir}"
    )
    manifest = {
        "job_id": job["id"],
        "workspace": ws_slug,
        "platform": job["platform"],
        "mode": job["mode"],
        "creator_url": CREATOR_URLS.get(job["platform"], ""),
        "title": job.get("title", ""),
        "payload": job.get("payload", {}),
        "files": staged_files,
        "container_dir": container_prefix,
        "container_files": [f"{container_prefix}/{f}" for f in staged_files],
        "staged_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    (dest_dir / "handoff_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return container_prefix, staged_files


def enqueue_from_studio(
    *,
    platform: str,
    mode: str | None = None,
    episode_id: str | None = None,
    scheduled_for: str | None = None,
    execute_now: bool = False,
    dry_run: bool = False,
    db_path: Path | None = None,
) -> dict[str, Any]:
    plat = (platform or "").strip().lower()
    if plat not in VALID_PLATFORMS:
        raise ValueError(f"Unsupported platform: {platform}")
    chosen_mode = (mode or ("x_api_v2" if plat == "x" else "browser_handoff")).strip().lower()
    if chosen_mode not in VALID_MODES:
        raise ValueError(f"Unsupported publish mode: {chosen_mode}")
    if chosen_mode == "x_api_v2" and plat != "x":
        raise ValueError("x_api_v2 mode is only valid for platform 'x'")

    title, payload, media_paths = _collect_studio_snapshot(plat, episode_id=episode_id)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    job_id = f"pub_{plat}_{ts}_{secrets.token_hex(3)}"
    job = state_db.create_publish_job(
        job_id=job_id,
        platform=plat,
        mode=chosen_mode,
        title=title,
        payload=payload,
        media_paths=media_paths,
        scheduled_for=scheduled_for,
        db_path=db_path,
    )
    if execute_now:
        return execute_job(job_id, dry_run=dry_run, db_path=db_path)
    return {"ok": True, "job": job, "dry_run": dry_run}


def _check_job_compliance(job: dict[str, Any], db_path: Path | None = None) -> dict[str, Any]:
    payload = job.get("payload") or {}
    return guardrails.check_content(
        platform=job["platform"],
        title=str(payload.get("title") or ""),
        body=str(payload.get("body") or ""),
        format_id=str(payload.get("format_id") or "") or None,
        db_path=db_path,
    )


def execute_job(job_id: str, *, dry_run: bool = False, db_path: Path | None = None) -> dict[str, Any]:
    job = state_db.get_publish_job(job_id, db_path=db_path)
    if not job:
        raise KeyError(f"Publish job not found: {job_id}")
    if job["status"] == "published":
        return {"ok": True, "job": job, "already_published": True}

    comp = _check_job_compliance(job, db_path=db_path)
    if not comp.get("passed"):
        err_msg = "合规拦截：" + "；".join(comp.get("errors") or ["未知违规"])
        if not dry_run:
            job = state_db.update_publish_job(
                job_id, status="failed", error_message=err_msg, increment_attempt=True, db_path=db_path
            ) or job
        return {"ok": False, "error": err_msg, "compliance": comp, "job": job, "dry_run": dry_run}

    mode = job["mode"]
    payload = job.get("payload") or {}

    if mode == "x_api_v2":
        cfg = load_publishing_config()["x_api"]
        configured = all(bool(cfg.get(k)) for k in ("api_key", "api_secret", "access_token", "access_token_secret"))
        resolved_media = [p for rel in (job.get("media_paths") or []) if (p := _resolve_runtime_media(rel))]
        if dry_run:
            return {
                "ok": True,
                "dry_run": True,
                "configured": configured,
                "compliance": comp,
                "preview": {
                    "endpoint": X_TWEETS_URL,
                    "text": payload.get("body", ""),
                    "media_files": [p.name for p in resolved_media],
                },
                "job": job,
            }
        if not configured:
            err = "未配置 X API v2 密钥（请在「配置与风控」中填写 API Key / Secret / Access Token）"
            job = state_db.update_publish_job(
                job_id, status="failed", error_message=err, increment_attempt=True, db_path=db_path
            ) or job
            return {"ok": False, "error": err, "job": job}

        try:
            state_db.update_publish_job(job_id, status="preparing", increment_attempt=True, db_path=db_path)
            media_ids = [_x_upload_image(mp, cfg) for mp in resolved_media[:4]]
            resp = _x_post_tweet(str(payload.get("body") or ""), media_ids, cfg)
            tweet_id = str((resp.get("data") or {}).get("id") or "").strip()
            tweet_url = f"https://x.com/i/web/status/{tweet_id}" if tweet_id else ""
            now_iso = datetime.now().astimezone().isoformat(timespec="seconds")
            job = state_db.update_publish_job(
                job_id,
                status="published",
                external_id=tweet_id,
                external_url=tweet_url,
                error_message="",
                published_at=now_iso,
                db_path=db_path,
            ) or job
            state_db.mark_published(
                platform="x",
                external_id=tweet_id or job_id,
                title=job.get("title") or str(payload.get("body") or "")[:80],
                format_id=str(payload.get("format_id") or "terminal_dark"),
                status="published",
                db_path=db_path,
            )
            return {"ok": True, "job": job, "external_id": tweet_id, "external_url": tweet_url}
        except (urllib.error.HTTPError, urllib.error.URLError, OSError, RuntimeError, ValueError) as exc:
            detail = str(exc)
            if isinstance(exc, urllib.error.HTTPError):
                try:
                    detail = f"HTTP {exc.code}: {exc.read().decode('utf-8', errors='replace')[:300]}"
                except Exception:
                    detail = f"HTTP {exc.code}"
            job = state_db.update_publish_job(
                job_id, status="failed", error_message=detail, db_path=db_path
            ) or job
            return {"ok": False, "error": detail, "job": job}

    if mode == "browser_handoff":
        if dry_run:
            return {
                "ok": True,
                "dry_run": True,
                "compliance": comp,
                "creator_url": CREATOR_URLS.get(job["platform"], ""),
                "job": job,
            }
        container_dir, staged_files = _stage_handoff_bundle(job)
        job = state_db.update_publish_job(
            job_id,
            status="awaiting_confirm",
            handoff_dir=container_dir,
            error_message="",
            increment_attempt=True,
            db_path=db_path,
        ) or job
        return {
            "ok": True,
            "job": job,
            "handoff_dir": container_dir,
            "staged_files": staged_files,
            "creator_url": CREATOR_URLS.get(job["platform"], ""),
        }

    if mode == "edge_worker":
        if dry_run:
            return {"ok": True, "dry_run": True, "compliance": comp, "job": job}
        container_dir, staged_files = _stage_handoff_bundle(job)
        job = state_db.update_publish_job(
            job_id,
            status="queued",
            handoff_dir=container_dir,
            error_message="",
            db_path=db_path,
        ) or job
        return {"ok": True, "job": job, "staged_files": staged_files}

    raise ValueError(f"Unknown publish mode: {mode}")


def confirm_job_published(
    job_id: str,
    *,
    external_url: str = "",
    external_id: str = "",
    db_path: Path | None = None,
) -> dict[str, Any]:
    job = state_db.get_publish_job(job_id, db_path=db_path)
    if not job:
        raise KeyError(f"Publish job not found: {job_id}")
    now_iso = datetime.now().astimezone().isoformat(timespec="seconds")
    payload = job.get("payload") or {}
    ext_id = (external_id or "").strip() or job.get("external_id") or job_id
    ext_url = (external_url or "").strip() or job.get("external_url") or ""
    updated = state_db.update_publish_job(
        job_id,
        status="published",
        external_id=ext_id,
        external_url=ext_url,
        error_message="",
        published_at=now_iso,
        db_path=db_path,
    ) or job
    state_db.mark_published(
        platform=job["platform"],
        external_id=ext_id,
        title=job.get("title") or job_id,
        format_id=str(payload.get("format_id") or "default"),
        status="published",
        db_path=db_path,
    )
    return {"ok": True, "job": updated}


def cancel_job(job_id: str, db_path: Path | None = None) -> dict[str, Any]:
    job = state_db.get_publish_job(job_id, db_path=db_path)
    if not job:
        raise KeyError(f"Publish job not found: {job_id}")
    if job["status"] == "published":
        raise ValueError("已发布的任务不可取消")
    updated = state_db.update_publish_job(job_id, status="cancelled", db_path=db_path) or job
    return {"ok": True, "job": updated}


def resolve_job_artifact(job_id: str, filename: str, db_path: Path | None = None) -> tuple[Path, str] | None:
    """Safely resolve a staged artifact file for an Edge Worker or browser download."""
    clean_name = Path(filename).name
    if not clean_name or clean_name != filename or clean_name in (".", ".."):
        return None
    job = state_db.get_publish_job(job_id, db_path=db_path)
    if not job:
        return None
    rt = state_db.RUNTIME_DIR.resolve()
    ws_slug = str(workspaces.list_workspaces().get("active") or "default")
    staged_dir = (rt / "browser_handoff" / ws_slug / job_id).resolve()
    cand = (staged_dir / clean_name).resolve()
    try:
        cand.relative_to(staged_dir)
    except ValueError:
        return None
    if not cand.exists() or not cand.is_file():
        return None
    ctype = mimetypes.guess_type(cand.name)[0] or "application/octet-stream"
    return cand, ctype
