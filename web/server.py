#!/usr/bin/env python3
"""Stdlib ThreadingHTTPServer providing the local Web Operations Workbench & REST API."""

from __future__ import annotations

import json
import mimetypes
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
import uuid
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core import guardrails, notifier, renderer, router, state_db  # noqa: E402

RUNTIME_ROOT = (REPO_ROOT / "runtime").resolve()
STATIC_ROOT = (Path(__file__).resolve().parent / "static").resolve()
ALLOWED_MEDIA_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".mp4", ".mp3", ".wav"}
ALLOWED_PLATFORMS = ("x", "xiaohongshu", "douyin")
JOBS: dict[str, dict[str, Any]] = {}


def _mask_secret(value: str) -> str:
    clean = (value or "").strip()
    if not clean:
        return ""
    tail = clean[-4:] if len(clean) >= 4 else clean
    return f"••••{tail}"


def _split_multi(raw: str) -> list[str]:
    return [item.strip() for item in (raw or "").split(";") if item.strip()]


def _safe_json_load(path: Path) -> Any:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _get_overview_payload() -> dict[str, Any]:
    if not state_db.DEFAULT_DB_PATH.exists():
        state_db.ingest_all()

    attr = state_db.get_attribution()
    conn = sqlite3.connect(str(state_db.DEFAULT_DB_PATH))
    conn.row_factory = sqlite3.Row
    try:
        total_items = conn.execute("SELECT COUNT(*) AS c FROM content_items").fetchone()["c"]
        snap_rows = conn.execute(
            """
            SELECT a.*
            FROM account_snapshots a
            INNER JOIN (
                SELECT platform, MAX(id) AS max_id
                FROM account_snapshots
                GROUP BY platform
            ) latest ON a.id = latest.max_id
            """
        ).fetchall()
        snapshots = {r["platform"]: dict(r) for r in snap_rows}
        top_items = [
            dict(r)
            for r in conn.execute(
                """
                SELECT platform, external_id, title, format_id, status, published_at, views, likes, comments, saves, shares
                FROM content_items
                ORDER BY views DESC, id DESC
                LIMIT 15
                """
            ).fetchall()
        ]
    finally:
        conn.close()

    demo_mode = total_items == 0
    if demo_mode:
        snapshots = {
            "x": {"platform": "x", "followers": 420, "following": 38, "health_status": "Read-Only Demo", "captured_at": "demo"},
            "xiaohongshu": {"platform": "xiaohongshu", "followers": 1280, "impressions_7d": 18400, "views_7d": 3420, "health_status": "demo"},
            "douyin": {"platform": "douyin", "followers": 2150, "health_status": "demo"},
        }
        attr = {
            "formats": [
                {"platform": "xiaohongshu", "format_id": "life_comic", "item_count": 5, "avg_views": 240.0, "max_views": 410, "avg_likes": 8.0, "avg_comments": 2.0, "avg_saves": 4.0},
                {"platform": "douyin", "format_id": "v3_short_video", "item_count": 4, "avg_views": 1850.0, "max_views": 3900, "avg_likes": 45.0, "avg_comments": 9.0, "avg_saves": 38.0},
                {"platform": "x", "format_id": "main_post", "item_count": 6, "avg_views": 120.0, "max_views": 260, "avg_likes": 3.0, "avg_comments": 1.0, "avg_saves": 2.0},
            ],
            "active_cooldowns": {"xiaohongshu": {"last_2_formats": ["community_chat", "honest_review"], "light_infographic_blocked": False, "ba_pattern_used_last_7d": False}},
        }

    xhs_latest_raw = _safe_json_load(RUNTIME_ROOT / "xiaohongshu" / "analytics_history.json")
    xhs_latest = xhs_latest_raw[-1] if isinstance(xhs_latest_raw, list) and xhs_latest_raw else {}

    policies = {}
    for plat in ALLOWED_PLATFORMS:
        try:
            policies[plat] = guardrails.load_policy(plat)
        except Exception:
            policies[plat] = {}

    doctor_status = {
        "state_db": state_db.DEFAULT_DB_PATH.exists(),
        "douyin_venv": (RUNTIME_ROOT / "douyin" / ".venv" / "bin" / "python").exists(),
        "remotion": (REPO_ROOT / "platforms" / "douyin" / "video-engine" / "node_modules" / ".bin" / "remotion").exists(),
        "ffprobe": shutil.which("ffprobe") is not None,
        "skill_md": (REPO_ROOT / "skills" / "social-ops" / "SKILL.md").exists(),
        "policies": all(bool(policies.get(p)) for p in ALLOWED_PLATFORMS),
    }

    return {
        "demo_mode": demo_mode,
        "total_items": total_items,
        "snapshots": snapshots,
        "xhs_latest": {
            "impressions_7d": xhs_latest.get("impressions_7d", 0),
            "views_7d": xhs_latest.get("views_7d", 0),
            "cover_ctr_7d": xhs_latest.get("cover_ctr_7d", "-"),
            "likes_and_saves": xhs_latest.get("likes_and_saves", 0),
        },
        "attribution": attr,
        "top_items": top_items,
        "policies": {p: {"write_mode": policies[p].get("write_mode", "")} for p in ALLOWED_PLATFORMS},
        "doctor": doctor_status,
    }


def _parse_x_draft_fallback(x_dir: Path, drafts_md: str) -> dict[str, Any]:
    main_post = ""
    m_main = re.search(r"##\s*1\.[^\n]*\n[\s\S]*?```text\n([\s\S]*?)\n```", drafts_md)
    if m_main:
        main_post = m_main.group(1).strip()
    else:
        m_any = re.search(r"```text\n([\s\S]*?)\n```", drafts_md)
        if m_any:
            main_post = m_any.group(1).strip()

    replies = []
    for m_rep in re.finditer(r"###\s*Target[^\n]*`([^`]+)`[\s\S]*?Tweet URL\*\*:\s*(\S+)[\s\S]*?```text\n([\s\S]*?)\n```", drafts_md):
        replies.append({"handle": m_rep.group(1), "url": m_rep.group(2), "note": "", "reply": m_rep.group(3).strip()})

    return {
        "main_post": main_post,
        "cn_note": "从 daily_drafts.md 自动载入，可直接编辑并重新渲染卡片",
        "card_headline": "Macro Tape & Liquidity",
        "eyebrow": "",
        "badge": "Desk Tape · Live",
        "desk_note": "Balance sheets beat narrative every cycle.",
        "card_metrics": [
            {"label": "US 10Y YIELD", "tag": "Rates", "value": "5.0%+", "sub": "Pre-FOMC pressure"},
            {"label": "BTC FLUSH", "tag": "Deleverage", "value": "$5.0B+", "sub": "Spot vs perp reset"},
            {"label": "AI RUN-RATE", "tag": "Capex", "value": "~$50B", "sub": "GPU debt watch"},
            {"label": "23/5 BOOKS", "tag": "Liquidity", "value": "9 PM ET", "sub": "Thin overnight depth"},
        ],
        "reply_targets": replies,
        "status": "draft",
    }


def _get_drafts_payload() -> dict[str, Any]:
    # 1. X
    x_dir = RUNTIME_ROOT / "x"
    x_drafts_path = x_dir / "daily_drafts.md"
    x_card_path = x_dir / "x_card.png"
    x_drafts_md = x_drafts_path.read_text(encoding="utf-8") if x_drafts_path.exists() else ""
    x_draft = _safe_json_load(x_dir / "current_draft.json")
    if not isinstance(x_draft, dict):
        x_draft = _parse_x_draft_fallback(x_dir, x_drafts_md)

    # 2. Xiaohongshu
    xhs_dir = RUNTIME_ROOT / "xiaohongshu"
    xhs_cards = sorted(p.name for p in xhs_dir.glob("card_*.png")) if xhs_dir.exists() else []
    xhs_hist = _safe_json_load(xhs_dir / "analytics_history.json")
    xhs_latest = xhs_hist[-1] if isinstance(xhs_hist, list) and xhs_hist else {}
    attr = state_db.get_attribution("xiaohongshu")
    xhs_draft = _safe_json_load(xhs_dir / "current_draft.json")
    if not isinstance(xhs_draft, dict):
        pub_today = xhs_latest.get("published_today") if isinstance(xhs_latest.get("published_today"), dict) else {}
        xhs_draft = {
            "format_id": str(pub_today.get("format_id") or "life_comic"),
            "title": str(pub_today.get("title") or "如果ai能帮我推掉不想去的局"),
            "body": str(pub_today.get("comment_spark") or "下班后不想应付无效社交，让AI帮我想了个高情商又体面的理由，说实话一开始我也没抱希望，结果对方居然秒懂还夸我贴心。"),
            "hashtags": pub_today.get("hashtags") or ["#AI夜校", "#普通人用AI", "#生活碎片"],
            "slides": [
                str(pub_today.get("title") or "普通人的真实AI日常切片"),
                str(pub_today.get("comment_spark") or "分享一件今天用AI省心的生活小事"),
            ],
            "status": str(pub_today.get("status") or "draft"),
        }

    # 3. Douyin
    dy_drafts_root = RUNTIME_ROOT / "douyin" / "drafts"
    episodes: list[dict[str, Any]] = []
    if dy_drafts_root.exists():
        ep_dirs = sorted([p for p in dy_drafts_root.iterdir() if p.is_dir()], key=lambda p: p.name, reverse=True)
        for ep_dir in ep_dirs:
            if not (ep_dir / "episode.json").is_file():
                continue
            ep_json = _safe_json_load(ep_dir / "episode.json") or {}
            manifest = _safe_json_load(ep_dir / "manifest.json") or {}
            receipt = _safe_json_load(ep_dir / "publish_receipt.json")
            frames_dir = ep_dir / "frames"
            cover_url = None
            preview_url = None
            for cand in ("cover_vibemotion.png", "cover_cinematic.png", "cover.png"):
                if (frames_dir / cand).exists():
                    cover_url = f"/media/douyin/drafts/{ep_dir.name}/frames/{cand}"
                    break
            for cand in ("preview_vibemotion.png", "preview_cinematic.png", "beat_01.png"):
                if (frames_dir / cand).exists():
                    preview_url = f"/media/douyin/drafts/{ep_dir.name}/frames/{cand}"
                    break
            mp4s = sorted(ep_dir.glob("*_final.mp4"))
            video_url = f"/media/douyin/drafts/{ep_dir.name}/{mp4s[0].name}" if mp4s else None
            episodes.append(
                {
                    "id": ep_dir.name,
                    "title": (ep_json.get("publish") or {}).get("title") or ep_dir.name,
                    "voice": ep_json.get("voice") or manifest.get("voice") or "zh-CN-XiaoxiaoNeural",
                    "cover": ep_json.get("cover") or {},
                    "publish": ep_json.get("publish") or {},
                    "beats": ep_json.get("beats") or [],
                    "cover_url": cover_url,
                    "preview_url": preview_url,
                    "video_url": video_url,
                    "receipt": receipt,
                }
            )

    return {
        "x": {
            "draft": x_draft,
            "drafts_md": x_drafts_md,
            "card_url": "/media/x/x_card.png" if x_card_path.exists() else None,
            "updated_at": x_drafts_path.stat().st_mtime if x_drafts_path.exists() else None,
        },
        "xiaohongshu": {
            "draft": xhs_draft,
            "card_urls": [f"/media/xiaohongshu/{name}" for name in xhs_cards],
            "published_today": xhs_latest.get("published_today"),
            "notes": (xhs_latest.get("notes") or [])[:10],
            "cooldowns": attr.get("active_cooldowns", {}).get("xiaohongshu", {}),
        },
        "douyin": {
            "episodes": episodes,
        },
    }


def _run_douyin_render_job(job_id: str, ep_id: str, voice: str) -> None:
    ep_dir = (RUNTIME_ROOT / "douyin" / "drafts" / ep_id).resolve()
    venv_py = RUNTIME_ROOT / "douyin" / ".venv" / "bin" / "python"
    py_audio = str(venv_py if venv_py.exists() else sys.executable)
    gen_script = str(REPO_ROOT / "platforms" / "douyin" / "scripts" / "generate_audio.py")
    ren_script = str(REPO_ROOT / "platforms" / "douyin" / "scripts" / "render_vibemotion.py")
    logs: list[str] = []

    try:
        JOBS[job_id]["step"] = "1/2 正在合成 Edge-TTS 配音..."
        r1 = subprocess.run(
            [py_audio, gen_script, "--episode-dir", str(ep_dir), "--voice", voice, "--rate", "+28%"],
            capture_output=True,
            text=True,
            timeout=120,
        )
        logs.append((r1.stdout or "") + (r1.stderr or ""))
        if r1.returncode != 0:
            raise RuntimeError(f"generate_audio failed: {logs[-1][-400:]}")

        JOBS[job_id]["step"] = "2/2 正在运行 Remotion 渲染 1080×1920 MP4..."
        r2 = subprocess.run(
            [sys.executable, ren_script, "--episode-dir", str(ep_dir)],
            capture_output=True,
            text=True,
            timeout=300,
        )
        logs.append((r2.stdout or "") + (r2.stderr or ""))
        if r2.returncode != 0:
            raise RuntimeError(f"render_vibemotion failed: {logs[-1][-400:]}")

        JOBS[job_id]["status"] = "done"
        JOBS[job_id]["step"] = "渲染完成"
        JOBS[job_id]["log_tail"] = "\n".join(logs)[-800:]
    except Exception as exc:
        JOBS[job_id]["status"] = "error"
        JOBS[job_id]["step"] = str(exc)[:240]
        JOBS[job_id]["log_tail"] = "\n".join(logs)[-800:]


def _get_notify_status_payload() -> dict[str, Any]:
    cfg = notifier.load_notification_config()
    ch = cfg["channels"]

    feishu_urls = _split_multi(ch["feishu"].get("webhook_url", ""))
    wework_urls = _split_multi(ch["wework"].get("webhook_url", ""))
    tg_tokens = _split_multi(ch["telegram"].get("bot_token", ""))
    tg_chats = _split_multi(ch["telegram"].get("chat_id", ""))
    ding_urls = _split_multi(ch["dingtalk"].get("webhook_url", ""))

    return {
        "enabled": bool(cfg["enabled"]),
        "channels": {
            "feishu": {
                "configured": len(feishu_urls) > 0,
                "count": len(feishu_urls),
                "masked": [_mask_secret(u) for u in feishu_urls],
            },
            "wework": {
                "configured": len(wework_urls) > 0,
                "count": len(wework_urls),
                "msg_type": ch["wework"].get("msg_type", "markdown"),
                "masked": [_mask_secret(u) for u in wework_urls],
            },
            "telegram": {
                "configured": len(tg_tokens) > 0 and len(tg_tokens) == len(tg_chats),
                "count": min(len(tg_tokens), len(tg_chats)),
                "masked": [_mask_secret(c) for c in tg_chats],
            },
            "dingtalk": {
                "configured": len(ding_urls) > 0,
                "count": len(ding_urls),
                "masked": [_mask_secret(u) for u in ding_urls],
            },
        },
    }


class WorkbenchHandler(BaseHTTPRequestHandler):
    server_version = "SocialOpsWorkbench/1.0"

    def log_message(self, format: str, *args: Any) -> None:
        # Suppress noisy access logs during interactive use; errors go to stderr.
        return

    def _send_json(self, status: int, data: Any) -> None:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _read_json_body(self) -> dict[str, Any] | None:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return None
        if length <= 0 or length > 2_000_000:
            return {}
        raw = self.rfile.read(length)
        try:
            obj = json.loads(raw.decode("utf-8"))
            return obj if isinstance(obj, dict) else None
        except Exception:
            return None

    def _serve_file_with_range(self, file_path: Path, ctype: str) -> None:
        size = file_path.stat().st_size
        range_hdr = self.headers.get("Range")
        if range_hdr and range_hdr.startswith("bytes="):
            m = re.match(r"bytes=(\d*)-(\d*)", range_hdr.strip())
            if m:
                start = int(m.group(1)) if m.group(1) else 0
                end = int(m.group(2)) if m.group(2) else size - 1
                end = min(end, size - 1)
                if start <= end < size:
                    length = end - start + 1
                    self.send_response(HTTPStatus.PARTIAL_CONTENT)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Accept-Ranges", "bytes")
                    self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                    self.send_header("Content-Length", str(length))
                    self.end_headers()
                    with file_path.open("rb") as fh:
                        fh.seek(start)
                        remaining = length
                        while remaining > 0:
                            chunk = fh.read(min(65536, remaining))
                            if not chunk:
                                break
                            self.wfile.write(chunk)
                            remaining -= len(chunk)
                    return

        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(size))
        self.end_headers()
        with file_path.open("rb") as fh:
            while True:
                chunk = fh.read(65536)
                if not chunk:
                    break
                self.wfile.write(chunk)

    def _handle_static(self, rel_path: str) -> None:
        clean_rel = unquote(rel_path).lstrip("/")
        if not clean_rel:
            clean_rel = "index.html"
        target = (STATIC_ROOT / clean_rel).resolve()
        if not target.is_relative_to(STATIC_ROOT) or not target.is_file():
            self._send_json(404, {"error": "Static asset not found"})
            return
        ctype, _ = mimetypes.guess_type(str(target))
        if target.suffix == ".js":
            ctype = "application/javascript; charset=utf-8"
        elif target.suffix == ".css":
            ctype = "text/css; charset=utf-8"
        elif target.suffix == ".html":
            ctype = "text/html; charset=utf-8"
        self._serve_file_with_range(target, ctype or "application/octet-stream")

    def _handle_media(self, rel_path: str) -> None:
        clean_rel = unquote(rel_path).lstrip("/")
        target = (RUNTIME_ROOT / clean_rel).resolve()
        if not target.is_relative_to(RUNTIME_ROOT):
            self._send_json(403, {"error": "Access denied outside runtime directory"})
            return
        if target.suffix.lower() not in ALLOWED_MEDIA_EXTS:
            self._send_json(403, {"error": "Unsupported media type on /media/"})
            return
        if not target.is_file():
            self._send_json(404, {"error": "Media file not found"})
            return
        ctype, _ = mimetypes.guess_type(str(target))
        self._serve_file_with_range(target, ctype or "application/octet-stream")

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            self._handle_static("index.html")
        elif path.startswith("/static/"):
            self._handle_static(path[len("/static/"):])
        elif path.startswith("/media/"):
            self._handle_media(path[len("/media/"):])
        elif path == "/api/overview":
            self._send_json(200, _get_overview_payload())
        elif path == "/api/hot-topics":
            hot = _safe_json_load(RUNTIME_ROOT / "douyin" / "ops_state" / "today_hot_topics.json")
            self._send_json(200, hot or {"fetched_at": None, "total_fetched": 0, "ai_tech_hot_topics": [], "mass_general_top_hot": []})
        elif path == "/api/drafts":
            self._send_json(200, _get_drafts_payload())
        elif path == "/api/policies":
            self._send_json(200, {p: guardrails.load_policy(p) for p in ALLOWED_PLATFORMS})
        elif path == "/api/notify/status":
            self._send_json(200, _get_notify_status_payload())
        elif path == "/api/llm/status":
            self._send_json(200, router.get_llm_status())
        elif path == "/api/tasks":
            self._send_json(200, {"tasks": router.list_tasks(limit=15)})
        elif path.startswith("/api/jobs/"):
            job_id = path[len("/api/jobs/"):].strip()
            job = JOBS.get(job_id)
            if not job:
                self._send_json(404, {"error": f"Job not found: {job_id}"})
            else:
                self._send_json(200, job)
        else:
            self._send_json(404, {"error": f"Unknown endpoint: {path}"})

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/sync":
            counts = state_db.ingest_all()
            self._send_json(200, {"ok": True, "ingested": counts})
        elif path == "/api/hot-topics/refresh":
            script = REPO_ROOT / "platforms" / "douyin" / "scripts" / "fetch_hot_topics.py"
            res = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, timeout=25)
            hot = _safe_json_load(RUNTIME_ROOT / "douyin" / "ops_state" / "today_hot_topics.json")
            self._send_json(200 if res.returncode == 0 else 500, {"ok": res.returncode == 0, "stdout": res.stdout[-600:], "stderr": res.stderr[-400:], "data": hot})
        elif path == "/api/compliance/check":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            platform = str(body.get("platform") or "").strip().lower()
            if platform not in ALLOWED_PLATFORMS:
                self._send_json(400, {"error": "Invalid platform"})
                return
            episode_data = None
            ep_ref = str(body.get("episode_path") or "").strip()
            if platform == "douyin" and ep_ref:
                drafts_root = (RUNTIME_ROOT / "douyin" / "drafts").resolve()
                ep_file = (drafts_root / ep_ref / "episode.json").resolve()
                if ep_file.is_relative_to(drafts_root) and ep_file.is_file():
                    episode_data = _safe_json_load(ep_file)
            res = guardrails.check_content(
                platform=platform,
                title=str(body.get("title") or ""),
                body=str(body.get("body") or ""),
                format_id=str(body.get("format_id") or ""),
                target_handle=str(body.get("target_handle") or ""),
                target_url=str(body.get("target_url") or ""),
                is_reply=bool(body.get("is_reply")),
                episode_data=episode_data,
            )
            self._send_json(200, res)
        elif path == "/api/notify/send":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            title = str(body.get("title") or "[social-ops-agent] Workbench Notice").strip()
            text = str(body.get("body") or "").strip()
            dry_run = bool(body.get("dry_run"))
            res = notifier.send_notification(title, text, dry_run=dry_run)
            safe_results = []
            for item in res.get("results", []):
                clean_item = {k: v for k, v in item.items() if k != "payload"}
                if "payload" in item:
                    clean_item["payload_preview"] = item["payload"]
                safe_results.append(clean_item)
            self._send_json(
                200,
                {
                    "dry_run": res["dry_run"],
                    "configured_channels": res["configured_channels"],
                    "results": safe_results,
                },
            )
        elif path == "/api/router/brief":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            try:
                task = router.build_multiplatform_brief(
                    topic=str(body.get("topic") or ""),
                    angle=str(body.get("angle") or ""),
                    platforms=body.get("platforms") or ["x", "xiaohongshu", "douyin"],
                )
                self._send_json(200, task)
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
        elif path == "/api/router/generate":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            try:
                task = router.generate_via_api(
                    topic=str(body.get("topic") or ""),
                    angle=str(body.get("angle") or ""),
                    platforms=body.get("platforms") or ["x", "xiaohongshu", "douyin"],
                    auto_repair=bool(body.get("auto_repair", True)),
                )
                self._send_json(200, task)
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            except RuntimeError as exc:
                self._send_json(502, {"error": str(exc)})
        elif path == "/api/router/import-result":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            task_id = str(body.get("task_id") or "").strip()
            raw_json = body.get("bundle") if body.get("bundle") is not None else str(body.get("raw_json") or "")
            if not task_id:
                self._send_json(400, {"error": "task_id is required"})
                return
            try:
                task = router.import_agent_result(task_id, raw_json)
                self._send_json(200, task)
            except FileNotFoundError as exc:
                self._send_json(404, {"error": str(exc)})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
        elif path == "/api/router/apply-x-draft":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            task_id = str(body.get("task_id") or "").strip()
            try:
                res = router.apply_x_draft(task_id)
                self._send_json(200, res)
            except FileNotFoundError as exc:
                self._send_json(404, {"error": str(exc)})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
        elif path == "/api/router/dispatch-all":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            task_id = str(body.get("task_id") or "").strip()
            try:
                res = router.dispatch_task_to_studios(task_id)
                self._send_json(200, res)
            except FileNotFoundError as exc:
                self._send_json(404, {"error": str(exc)})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
        elif path == "/api/studio/x/render":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            try:
                if body.get("main_post") is not None:
                    router.save_x_draft_files(body)
                res = renderer.render_x_card(body)
                self._send_json(200, res)
            except Exception as exc:
                self._send_json(500, {"error": str(exc)})
        elif path == "/api/studio/xiaohongshu/render":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            try:
                xhs_dir = RUNTIME_ROOT / "xiaohongshu"
                xhs_dir.mkdir(parents=True, exist_ok=True)
                if body.get("title") or body.get("body"):
                    (xhs_dir / "current_draft.json").write_text(
                        json.dumps(body, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
                    )
                res = renderer.render_xhs_cards(body)
                self._send_json(200, res)
            except Exception as exc:
                self._send_json(500, {"error": str(exc)})
        elif path == "/api/studio/douyin/new-episode":
            dy_root = RUNTIME_ROOT / "douyin" / "drafts"
            dy_root.mkdir(parents=True, exist_ok=True)
            nums = [int(m.group(1)) for p in dy_root.iterdir() if p.is_dir() and (m := re.fullmatch(r"ep(\d+)", p.name))]
            ep_id = f"ep{max(nums, default=0) + 1:02d}"
            ep_dir = dy_root / ep_id
            ep_dir.mkdir(parents=True, exist_ok=True)
            ep_obj = {
                "episode": ep_id,
                "account": "creator",
                "voice": "zh-CN-XiaoxiaoNeural",
                "cover": {
                    "tag": f"AI 热点实测 · {ep_id.upper()}",
                    "title_line1": "2026 AI 热点拆解",
                    "title_line2": "普通人真实避坑指南",
                    "stat": "30-45s 热点实测",
                    "sub": "两秒反常识开场 + 结尾立场站队",
                    "badge": "AI 辅助生成",
                },
                "publish": {
                    "title": "AI 热点怎么跟？普通人真实测试给你看 #AI #AIGC #AI新星计划 #抖音前沿科技首发计划",
                    "disclosure": "内容由 AI 辅助生成",
                },
                "beats": [
                    {"id": "01", "section": "幕 01", "accent": "cyan", "headline": "热搜引爆", "layout": "cards", "narration": "先用一句话抛出今天最有争议的 AI 热点。", "subtitle": "抛出今日核心 AI 热点"},
                    {"id": "02", "section": "幕 02", "accent": "amber", "headline": "站队提问", "layout": "hero_cta", "narration": "如果是你，你会选省事还是自己动手？", "subtitle": "你会怎么选？"},
                ],
            }
            (ep_dir / "episode.json").write_text(json.dumps(ep_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            self._send_json(200, {"ok": True, "episode_id": ep_id, "episode": ep_obj})
        elif path == "/api/studio/douyin/render":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            ep_id = str(body.get("episode_id") or "").strip()
            voice = str(body.get("voice") or "zh-CN-XiaoxiaoNeural").strip()
            drafts_root = (RUNTIME_ROOT / "douyin" / "drafts").resolve()
            ep_dir = (drafts_root / ep_id).resolve()
            if not ep_id or not ep_dir.is_relative_to(drafts_root) or not (ep_dir / "episode.json").is_file():
                self._send_json(404, {"error": f"Episode not found: {ep_id}"})
                return
            job_id = f"job_{uuid.uuid4().hex[:8]}"
            JOBS[job_id] = {"job_id": job_id, "episode_id": ep_id, "status": "running", "step": "准备任务中...", "log_tail": ""}
            t = threading.Thread(target=_run_douyin_render_job, args=(job_id, ep_id, voice), daemon=True)
            t.start()
            self._send_json(200, {"ok": True, "job_id": job_id, "episode_id": ep_id})
        elif path == "/api/studio/mark-published":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            plat = str(body.get("platform") or "").strip().lower()
            if plat not in ALLOWED_PLATFORMS:
                self._send_json(400, {"error": "Invalid platform"})
                return
            res = state_db.mark_published(
                platform=plat,
                external_id=str(body.get("external_id") or ""),
                title=str(body.get("title") or f"{plat} post"),
                format_id=str(body.get("format_id") or ""),
                status="published",
            )
            if plat in ("x", "xiaohongshu"):
                p_draft = RUNTIME_ROOT / plat / "current_draft.json"
                if p_draft.exists():
                    obj = _safe_json_load(p_draft)
                    if isinstance(obj, dict):
                        obj["status"] = "published"
                        p_draft.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            self._send_json(200, res)
        else:
            self._send_json(404, {"error": f"Unknown POST endpoint: {path}"})

    def do_PUT(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/studio/x/draft":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON payload"})
                return
            self._send_json(200, router.save_x_draft_files(body))
        elif path == "/api/studio/xiaohongshu/draft":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON payload"})
                return
            xhs_dir = RUNTIME_ROOT / "xiaohongshu"
            xhs_dir.mkdir(parents=True, exist_ok=True)
            (xhs_dir / "current_draft.json").write_text(json.dumps(body, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            self._send_json(200, {"ok": True, "draft": body})
        elif path.startswith("/api/studio/douyin/episode/"):
            ep_id = path[len("/api/studio/douyin/episode/"):].strip()
            drafts_root = (RUNTIME_ROOT / "douyin" / "drafts").resolve()
            ep_dir = (drafts_root / ep_id).resolve()
            ep_file = ep_dir / "episode.json"
            if not ep_id or not ep_dir.is_relative_to(drafts_root) or not ep_file.is_file():
                self._send_json(404, {"error": f"Episode not found: {ep_id}"})
                return
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON payload"})
                return
            ep_data = _safe_json_load(ep_file) or {}
            if "title" in body:
                ep_data.setdefault("publish", {})["title"] = str(body["title"])
            if "voice" in body:
                ep_data["voice"] = str(body["voice"])
            if isinstance(body.get("cover"), dict):
                ep_data.setdefault("cover", {}).update(body["cover"])
            if isinstance(body.get("beats"), list):
                ep_data["beats"] = body["beats"]
            ep_file.write_text(json.dumps(ep_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            self._send_json(200, {"ok": True, "episode": ep_data})
        elif path == "/api/llm/config":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON payload"})
                return
            status = router.save_llm_config(
                provider_preset=str(body.get("provider_preset") or "deepseek"),
                base_url=str(body.get("base_url") or ""),
                model=str(body.get("model") or ""),
                api_key=body.get("api_key"),
            )
            self._send_json(200, {"ok": True, "status": status})
        elif path.startswith("/api/policies/"):
            platform = path[len("/api/policies/"):].strip().lower()
            if platform not in ALLOWED_PLATFORMS:
                self._send_json(400, {"error": f"Invalid platform: {platform}"})
                return
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON payload"})
                return
            required = ("platform", "write_mode", "circuit_breaker_triggers", "banned_phrases")
            missing = [k for k in required if k not in body]
            if missing:
                self._send_json(400, {"error": f"Missing required keys: {', '.join(missing)}"})
                return
            if body.get("platform") != platform:
                self._send_json(400, {"error": "Policy platform field mismatch"})
                return
            pol_path = REPO_ROOT / "platforms" / platform / "policy.json"
            pol_path.write_text(json.dumps(body, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            self._send_json(200, {"ok": True, "policy": body})
        else:
            self._send_json(404, {"error": f"Unknown PUT endpoint: {path}"})


def run_server(host: str = "127.0.0.1", port: int = 8787) -> None:
    """Start the local Web Operations Workbench server."""
    if not state_db.DEFAULT_DB_PATH.exists():
        state_db.ingest_all()
    httpd = ThreadingHTTPServer((host, port), WorkbenchHandler)
    print(f"Social Ops Workbench running at http://{host}:{port}", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
