#!/usr/bin/env python3
"""Stdlib ThreadingHTTPServer providing the local Web Operations Workbench & REST API."""

from __future__ import annotations

import base64
import io
import json
import mimetypes
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
import uuid
import zipfile
from datetime import datetime, timedelta
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core import __version__, assets, auth, branding, demo_profiles, guardrails, licensing, metrics_import, notifier, overseas_publishers, plugins, publisher, remote_browser, render_queue, renderer, router, scheduler, state_db, workspaces  # noqa: E402

RUNTIME_ROOT = (REPO_ROOT / "runtime").resolve()
STATIC_ROOT = (Path(__file__).resolve().parent / "static").resolve()
LOCAL_CONFIG_PATH = REPO_ROOT / "config" / "accounts.local.yaml"
EXAMPLE_CONFIG_PATH = REPO_ROOT / "config" / "accounts.example.yaml"
ALLOWED_MEDIA_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".mp4", ".webm", ".mp3", ".wav"}
ALLOWED_PLATFORMS = ("x", "xiaohongshu", "douyin")
ALLOWED_DOUYIN_RATES = ("+15%", "+22%", "+28%", "+35%")
JOBS: dict[str, dict[str, Any]] = {}
DEMO_PROFILE = demo_profiles.normalize_profile(os.environ.get("SOCIAL_OPS_DEMO_PROFILE", "default"))
FORCE_DEMO_MODE = os.environ.get("SOCIAL_OPS_DEMO", "").strip().lower() in ("1", "true", "yes") or DEMO_PROFILE != "default"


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


def _svg_data_uri(svg: str) -> str:
    b64 = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}"


def _parse_accounts_yaml(path: Path) -> dict[str, str]:
    acc = {
        "browser_profile": "Profile 2",
        "x_handle": "@your_handle",
        "xhs_name": "<your_xhs_name>",
        "douyin_name": "<your_douyin_name>",
    }
    if not path.exists():
        return acc
    section = ""
    plat = ""
    for raw in path.read_text(encoding="utf-8").splitlines():
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        if indent == 0:
            section = stripped.rstrip(":") if stripped.endswith(":") else ""
            plat = ""
            continue
        if section == "browser" and indent >= 2 and stripped.startswith("profile:") and ":" in stripped:
            acc["browser_profile"] = notifier._strip_yaml_scalar(stripped.split(":", 1)[1])
        elif section == "platforms":
            if indent == 2 and stripped.endswith(":"):
                plat = stripped[:-1].strip()
            elif indent >= 4 and ":" in stripped:
                k, v = stripped.split(":", 1)
                key = k.strip()
                val = notifier._strip_yaml_scalar(v)
                if plat == "x" and key == "handle":
                    acc["x_handle"] = val
                elif plat == "xiaohongshu" and key == "account_name":
                    acc["xhs_name"] = val
                elif plat == "douyin" and key == "account_name":
                    acc["douyin_name"] = val
    return acc


def save_accounts_config(
    *,
    browser_profile: str | None = None,
    x_handle: str | None = None,
    xhs_name: str | None = None,
    douyin_name: str | None = None,
) -> dict[str, str]:
    """Safely update non-secret account profile labels in gitignored accounts.local.yaml."""
    if not LOCAL_CONFIG_PATH.exists():
        LOCAL_CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        if EXAMPLE_CONFIG_PATH.exists():
            LOCAL_CONFIG_PATH.write_text(EXAMPLE_CONFIG_PATH.read_text(encoding="utf-8"), encoding="utf-8")
        else:
            LOCAL_CONFIG_PATH.write_text('browser:\n  profile: "Profile 2"\n', encoding="utf-8")

    lines = LOCAL_CONFIG_PATH.read_text(encoding="utf-8").splitlines(keepends=True)
    out: list[str] = []
    section = ""
    plat = ""
    updates_done = {"profile": False, "x": False, "xiaohongshu": False, "douyin": False}

    def _q(val: str) -> str:
        return val.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ").strip()

    for ln in lines:
        stripped = ln.strip()
        if not stripped or stripped.startswith("#"):
            out.append(ln)
            continue
        indent = len(ln) - len(ln.lstrip(" "))
        if indent == 0:
            section = stripped.rstrip(":") if stripped.endswith(":") else ""
            plat = ""
            out.append(ln)
            continue
        if section == "browser" and indent >= 2 and stripped.startswith("profile:") and browser_profile is not None:
            pad = " " * indent
            out.append(f'{pad}profile: "{_q(browser_profile)}"\n')
            updates_done["profile"] = True
            continue
        if section == "platforms":
            if indent == 2 and stripped.endswith(":"):
                plat = stripped[:-1].strip()
                out.append(ln)
                continue
            if indent >= 4 and ":" in stripped:
                key = stripped.split(":", 1)[0].strip()
                pad = " " * indent
                if plat == "x" and key == "handle" and x_handle is not None:
                    out.append(f'{pad}handle: "{_q(x_handle)}"\n')
                    updates_done["x"] = True
                    continue
                if plat == "xiaohongshu" and key == "account_name" and xhs_name is not None:
                    out.append(f'{pad}account_name: "{_q(xhs_name)}"\n')
                    updates_done["xiaohongshu"] = True
                    continue
                if plat == "douyin" and key == "account_name" and douyin_name is not None:
                    out.append(f'{pad}account_name: "{_q(douyin_name)}"\n')
                    updates_done["douyin"] = True
                    continue
        out.append(ln)

    LOCAL_CONFIG_PATH.write_text("".join(out), encoding="utf-8")
    return _parse_accounts_yaml(LOCAL_CONFIG_PATH)


def _demo_overview_payload() -> dict[str, Any]:
    policies = {}
    for plat in ALLOWED_PLATFORMS:
        try:
            policies[plat] = guardrails.load_policy(plat)
        except Exception:
            policies[plat] = {}
    return demo_profiles.get_demo_overview(DEMO_PROFILE, policies, FORCE_DEMO_MODE)


def _demo_drafts_payload() -> dict[str, Any]:
    data = demo_profiles.get_demo_drafts(DEMO_PROFILE)
    if isinstance(data.get("x"), dict):
        data["x"]["history"] = demo_profiles.get_demo_draft_history(DEMO_PROFILE, "x")
    if isinstance(data.get("xiaohongshu"), dict):
        data["xiaohongshu"]["history"] = demo_profiles.get_demo_draft_history(DEMO_PROFILE, "xiaohongshu")
    return data


def _demo_hot_topics_payload() -> dict[str, Any]:
    return demo_profiles.get_demo_hot_topics(DEMO_PROFILE)


def _demo_notify_status_payload() -> dict[str, Any]:
    return {
        "enabled": True,
        "channels": {
            "feishu": {"configured": True, "count": 1, "masked": ["••••demo"]},
            "wework": {"configured": False, "count": 0, "msg_type": "markdown", "masked": []},
            "telegram": {"configured": False, "count": 0, "masked": []},
            "dingtalk": {"configured": False, "count": 0, "masked": []},
        },
    }


def _demo_llm_status_payload() -> dict[str, Any]:
    return {
        "configured": True,
        "provider_preset": "deepseek",
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
        "masked_key": "••••demo",
        "env_override": False,
        "presets": router.PROVIDER_PRESETS,
    }


def _demo_workspaces_payload() -> dict[str, Any]:
    return demo_profiles.get_demo_workspaces(DEMO_PROFILE)


def _stop_browser_session_on_workspace_change() -> None:
    try:
        if remote_browser.status().get("active"):
            remote_browser.stop()
    except OSError:
        pass


def _demo_calendar_payload(month: str | None = None, platform: str | None = None) -> dict[str, Any]:
    return demo_profiles.get_demo_calendar(DEMO_PROFILE, month=month, platform=platform)


def _demo_tasks_payload() -> list[dict[str, Any]]:
    return demo_profiles.get_demo_tasks(DEMO_PROFILE)


def _is_chrome_ready() -> bool:
    try:
        return bool(renderer.find_chrome_binary())
    except Exception:
        return False


def _is_cli_ready(cmd: str) -> bool:
    return shutil.which(cmd) is not None or (Path.home() / ".local" / "bin" / cmd).is_file()


def _is_configured_identity(val: str) -> bool:
    clean = (val or "").strip()
    return bool(clean) and not clean.startswith("<") and clean != "@your_handle"


def _get_setup_status_payload() -> dict[str, Any]:
    if FORCE_DEMO_MODE:
        demo_handle = demo_profiles.get_demo_handle(DEMO_PROFILE)
        return {
            "demo_mode": True,
            "accounts_local_exists": True,
            "chrome_ready": True,
            "remotion_ready": True,
            "douyin_venv_ready": True,
            "ffprobe_ready": True,
            "ego_browser_ready": True,
            "douyin_cli_ready": True,
            "notify_configured": True,
            "llm_configured": True,
            "accounts": {
                "browser_profile": "Profile 2",
                "x_handle": demo_handle,
                "xhs_name": "AI日常观察室",
                "douyin_name": "AI实测实验室",
            },
            "readiness": [
                {"platform": "x", "label": "X (Twitter)", "account": demo_handle, "ready": True, "hint": "Read-Only + Chrome/ego-browser 就绪"},
                {"platform": "xiaohongshu", "label": "小红书", "account": "AI日常观察室", "ready": True, "hint": "真实浏览器 Profile 2 + 出图就绪"},
                {"platform": "douyin", "label": "抖音", "account": "AI实测实验室", "ready": True, "hint": "douyin-open-cli + Remotion 就绪"},
            ],
        }

    notify = _get_notify_status_payload()
    llm = router.get_llm_status()
    notify_ready = any(v.get("configured") for v in notify.get("channels", {}).values())
    accounts = _parse_accounts_yaml(LOCAL_CONFIG_PATH)
    ego_ok = _is_cli_ready("ego-browser")
    dy_cli_ok = _is_cli_ready("douyin-open-cli")
    chrome_ok = _is_chrome_ready()
    remotion_ok = (REPO_ROOT / "platforms" / "douyin" / "video-engine" / "node_modules" / ".bin" / "remotion").exists()
    x_ok = _is_configured_identity(accounts.get("x_handle", "")) and (ego_ok or chrome_ok)
    xhs_ok = _is_configured_identity(accounts.get("xhs_name", "")) and (ego_ok or chrome_ok)
    dy_ok = _is_configured_identity(accounts.get("douyin_name", "")) and (dy_cli_ok or remotion_ok)
    return {
        "demo_mode": False,
        "accounts_local_exists": LOCAL_CONFIG_PATH.exists(),
        "chrome_ready": chrome_ok,
        "remotion_ready": remotion_ok,
        "douyin_venv_ready": (RUNTIME_ROOT / "douyin" / ".venv" / "bin" / "python").exists(),
        "ffprobe_ready": shutil.which("ffprobe") is not None,
        "ego_browser_ready": ego_ok,
        "douyin_cli_ready": dy_cli_ok,
        "notify_configured": notify_ready,
        "llm_configured": bool(llm.get("configured")),
        "accounts": accounts,
        "readiness": [
            {
                "platform": "x",
                "label": "X (Twitter)",
                "account": accounts.get("x_handle", ""),
                "ready": x_ok,
                "hint": "账号与浏览器环境就绪" if x_ok else "请绑定 x_handle 并确认 ego-browser / Chrome 可用",
            },
            {
                "platform": "xiaohongshu",
                "label": "小红书",
                "account": accounts.get("xhs_name", ""),
                "ready": xhs_ok,
                "hint": "账号与出图环境就绪" if xhs_ok else "请绑定小红书昵称并确认浏览器 Profile",
            },
            {
                "platform": "douyin",
                "label": "抖音",
                "account": accounts.get("douyin_name", ""),
                "ready": dy_ok,
                "hint": "douyin-open-cli / Remotion 就绪" if dy_ok else "请绑定抖音昵称并检查 douyin-open-cli",
            },
        ],
    }


def _get_overview_payload() -> dict[str, Any]:
    if FORCE_DEMO_MODE:
        return _demo_overview_payload()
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
        "trend": state_db.get_trend_series(days=14),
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
    if FORCE_DEMO_MODE:
        return _demo_drafts_payload()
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
            ep_theme = ep_json.get("theme") or (ep_json.get("cover") or {}).get("theme") or "dark"
            episodes.append(
                {
                    "id": ep_dir.name,
                    "title": (ep_json.get("publish") or {}).get("title") or ep_dir.name,
                    "voice": ep_json.get("voice") or manifest.get("voice") or "zh-CN-XiaoxiaoNeural",
                    "rate": ep_json.get("rate") if ep_json.get("rate") in ALLOWED_DOUYIN_RATES else "+28%",
                    "theme": ep_theme,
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
            "history": router.list_draft_history("x"),
        },
        "xiaohongshu": {
            "draft": xhs_draft,
            "card_urls": [f"/media/xiaohongshu/{name}" for name in xhs_cards],
            "published_today": xhs_latest.get("published_today"),
            "notes": (xhs_latest.get("notes") or [])[:10],
            "cooldowns": attr.get("active_cooldowns", {}).get("xiaohongshu", {}),
            "history": router.list_draft_history("xiaohongshu"),
        },
        "douyin": {
            "episodes": episodes,
        },
    }


def _run_douyin_render_job(job_id: str, ep_id: str, voice: str, rate: str = "+28%") -> None:
    ep_dir = (RUNTIME_ROOT / "douyin" / "drafts" / ep_id).resolve()
    venv_py = RUNTIME_ROOT / "douyin" / ".venv" / "bin" / "python"
    base_venv_py = REPO_ROOT / "runtime" / "douyin" / ".venv" / "bin" / "python"
    py_audio = str(venv_py if venv_py.exists() else (base_venv_py if base_venv_py.exists() else sys.executable))
    gen_script = str(REPO_ROOT / "platforms" / "douyin" / "scripts" / "generate_audio.py")
    ren_script = str(REPO_ROOT / "platforms" / "douyin" / "scripts" / "render_vibemotion.py")
    safe_rate = rate if rate in ALLOWED_DOUYIN_RATES else "+28%"
    logs: list[str] = []

    try:
        JOBS[job_id]["step"] = f"1/2 正在合成 Edge-TTS 配音 ({safe_rate})..."
        r1 = subprocess.run(
            [py_audio, gen_script, "--episode-dir", str(ep_dir), "--voice", voice, "--rate", safe_rate],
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
    if FORCE_DEMO_MODE:
        demo_res = _demo_notify_status_payload()
        demo_res["history"] = demo_profiles.get_demo_notify_history(DEMO_PROFILE)
        return demo_res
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
        "history": state_db.list_notification_logs(limit=15),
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

    def _send_download(self, filename: str, content_type: str, text: str) -> None:
        self._send_bytes_download(filename, content_type, text.encode("utf-8"))

    def _send_bytes_download(self, filename: str, content_type: str, raw: bytes) -> None:
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _read_json_body(self, max_bytes: int = 2_000_000) -> dict[str, Any] | None:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return None
        if length <= 0:
            return {}
        if length > max_bytes:
            return None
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

    def _current_session(self) -> dict[str, Any] | None:
        cookies = auth.parse_cookie_header(self.headers.get("Cookie"))
        return auth.verify_session_token(cookies.get(auth.SESSION_COOKIE_NAME))

    def _require_auth(self, method: str, path: str) -> dict[str, Any] | None:
        if FORCE_DEMO_MODE or not auth.is_auth_enabled():
            return {"username": "local", "role": "admin", "auth_enabled": False}
        if path in auth.PUBLIC_PATHS or path.startswith("/api/publish/edge/") or (
            path.startswith("/api/publish/jobs/") and "/artifact/" in path
        ):
            return {"username": "public", "role": "viewer", "auth_enabled": True}
        sess = self._current_session()
        if not sess:
            self._send_json(401, {"error": "请先登录工作台", "auth_required": True})
            return None
        if not auth.check_permission(sess["role"], method, path):
            self._send_json(403, {"error": f"当前角色 ({sess['role']}) 无权执行此操作"})
            return None
        return {**sess, "auth_enabled": True}

    def _send_json_with_cookie(self, status: int, payload: dict[str, Any], cookie_val: str) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Set-Cookie", cookie_val)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)
        if path in ("/", "/index.html"):
            self._handle_static("index.html")
            return
        if path.startswith("/static/"):
            self._handle_static(path[len("/static/"):])
            return
        if path == "/health":
            self._send_json(
                200,
                {
                    "ok": True,
                    "version": __version__,
                    "demo_mode": FORCE_DEMO_MODE,
                    "demo_profile": DEMO_PROFILE if FORCE_DEMO_MODE else None,
                    "auth_enabled": (not FORCE_DEMO_MODE) and auth.is_auth_enabled(),
                },
            )
            return
        if path == "/api/auth/status":
            enabled = (not FORCE_DEMO_MODE) and auth.is_auth_enabled()
            sess = self._current_session() if enabled else None
            self._send_json(
                200,
                {
                    "enabled": enabled,
                    "authenticated": True if not enabled else bool(sess),
                    "user": sess if enabled else {"username": "local", "role": "admin"},
                },
            )
            return
        if path == "/api/publish/overseas/dispatch":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            try:
                dry = bool(body.get("dry_run"))
                res = overseas_publishers.dispatch_overseas_publish(
                    platform=str(body.get("platform") or ""),
                    title=str(body.get("title") or ""),
                    caption=str(body.get("caption") or ""),
                    media_url=str(body.get("media_url") or ""),
                    media_type=str(body.get("media_type") or "VIDEO"),
                    privacy=str(body.get("privacy") or "private"),
                    dry_run=dry,
                )
                if not dry and res.get("ok"):
                    state_db.log_audit_event(
                        actor=str(session_user.get("username") or "local"),
                        role=str(session_user.get("role") or "operator"),
                        action="overseas.publish",
                        target=str(res.get("platform") or ""),
                        detail=str(res.get("external_id") or res.get("upload_session_url") or "dispatched"),
                    )
                self._send_json(200 if res.get("ok") else 422, res)
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            return
        if path == "/api/render/enqueue":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            plat = str(body.get("platform") or "").strip().lower()
            kind = str(body.get("kind") or ("x_card" if plat == "x" else "xhs_cards")).strip().lower()
            payload = body.get("draft") if isinstance(body.get("draft"), dict) else body
            try:
                job = render_queue.DEFAULT_POOL.enqueue(platform=plat or "x", kind=kind, payload=payload)
                self._send_json(202, {"ok": True, "job": job})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            return
        if path == "/api/metrics/import":
            body = self._read_json_body(max_bytes=8_000_000)
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body or CSV too large"})
                return
            try:
                dry = bool(body.get("dry_run"))
                res = metrics_import.import_metrics_csv(
                    csv_text=str(body.get("csv_text") or ""),
                    platform=str(body.get("platform") or "auto"),
                    dry_run=dry,
                )
                if not dry:
                    state_db.log_audit_event(
                        actor=str(session_user.get("username") or "local"),
                        role=str(session_user.get("role") or "operator"),
                        action="metrics.import",
                        target=str(res.get("platform") or ""),
                        detail=f"rows={res.get('row_count', 0)} updated={res.get('updated_count', 0)} inserted={res.get('inserted_count', 0)}",
                    )
                self._send_json(200, res)
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            return
        if path == "/api/license/activate":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            try:
                res = licensing.save_license_key(str(body.get("license_key") or ""))
                state_db.log_audit_event(
                    actor=str(session_user.get("username") or "admin"),
                    role=str(session_user.get("role") or "admin"),
                    action="license.activate",
                    target=str(res.get("edition") or ""),
                    detail=f"licensee={res.get('licensee', '')}",
                )
                self._send_json(200, {"ok": True, **res})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            return
        if path == "/api/assets/upload":
            body = self._read_json_body(max_bytes=36_000_000)
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body or file exceeds upload size limit"})
                return
            try:
                rec = assets.save_asset_base64(
                    filename=str(body.get("filename") or ""),
                    data_base64=str(body.get("data_base64") or ""),
                    tags=body.get("tags"),
                    note=str(body.get("note") or ""),
                )
                self._send_json(200, {"ok": True, "asset": rec})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            return
        if path == "/api/assets/delete":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            ok = assets.delete_asset(str(body.get("id") or ""))
            self._send_json(200 if ok else 404, {"ok": ok})
            return
        if path == "/api/plugins/toggle":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            try:
                res = plugins.toggle_plugin(str(body.get("id") or ""), bool(body.get("enabled")))
                self._send_json(200, {"ok": True, **res})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            return
        if path == "/api/scheduler/tick":
            body = self._read_json_body() or {}
            res = scheduler.run_scheduler_tick(
                dry_run=bool(body.get("dry_run")),
                dispatch_x_api=bool(body.get("dispatch_x_api", True)),
                notify_overdue=bool(body.get("notify_overdue", True)),
            )
            self._send_json(200, res)
            return
        if path == "/api/brand-kit":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            saved = workspaces.save_brand_kit(body)
            self._send_json(200, {"ok": True, **saved})
            return
        if path == "/api/branding":
            self._send_json(200, branding.load_branding())
            return
        if self._require_auth("GET", path) is None:
            return
        if path.startswith("/media/"):
            self._handle_media(path[len("/media/"):])
        elif path == "/api/publish/overseas/status":
            if FORCE_DEMO_MODE:
                self._send_json(
                    200,
                    {
                        "demo_mode": True,
                        "tiktok": {"configured": True, "token_masked": "demo...tt01", "env_vars": ["SOA_TIKTOK_ACCESS_TOKEN"]},
                        "instagram": {"configured": True, "token_masked": "demo...ig02", "user_id_set": True, "env_vars": ["SOA_IG_ACCESS_TOKEN", "SOA_IG_USER_ID"]},
                        "youtube_shorts": {"configured": False, "token_masked": "", "env_vars": ["SOA_YT_ACCESS_TOKEN"]},
                    },
                )
            else:
                self._send_json(200, overseas_publishers.get_overseas_publisher_status())
        elif path == "/api/render/jobs":
            if FORCE_DEMO_MODE:
                self._send_json(
                    200,
                    {
                        "demo_mode": True,
                        "max_workers": 2,
                        "active_workers": 0,
                        "queued_in_memory": 0,
                        "storage": {"total_mb": 4.2, "db_bytes": 163840, "assets_bytes": 248120, "handoff_bytes": 0},
                        "jobs": [
                            {"id": "rnd_x_demo_001", "platform": "x", "kind": "x_card", "status": "done", "step": "渲染完成", "created_at": "2026-12-13T10:15:00+08:00"}
                        ],
                    },
                )
            else:
                self._send_json(200, render_queue.DEFAULT_POOL.status())
        elif path == "/api/license/status":
            if FORCE_DEMO_MODE:
                self._send_json(
                    200,
                    {
                        "edition": "agency",
                        "license_type": "Commercial (Demo)",
                        "valid": True,
                        "commercial": True,
                        "licensee": "Demo Agency Corp",
                        "expires_at": "2027-12-31",
                        "max_workspaces": 20,
                        "key_masked": "SOA1.demo...0001",
                        "demo_mode": True,
                    },
                )
            else:
                st = licensing.load_license_status()
                ws_count = len(workspaces.list_workspaces().get("workspaces") or [])
                self._send_json(200, {**st, "workspace_count": ws_count})
        elif path == "/api/audit/logs":
            if FORCE_DEMO_MODE:
                self._send_json(
                    200,
                    {
                        "logs": [
                            {"id": 1, "created_at": "2026-12-12T10:05:00+08:00", "actor": "ops_lily", "role": "operator", "action": "approval.submit", "target": "xiaohongshu", "detail": "提交小红书草稿审核（演示）"},
                            {"id": 2, "created_at": "2026-12-12T11:30:00+08:00", "actor": "admin", "role": "admin", "action": "approval.decide", "target": "x", "detail": "approved · 文案合规通过（演示）"},
                        ]
                    },
                )
            else:
                self._send_json(200, {"logs": state_db.list_audit_logs(limit=40)})
        elif path == "/api/audit/export":
            if FORCE_DEMO_MODE:
                fname, ctype, content = "social-ops-audit-demo.csv", "text/csv; charset=utf-8", "id,created_at,actor,role,action,target,detail\n1,2026-12-12T10:05:00+08:00,ops_lily,operator,approval.submit,xiaohongshu,demo\n"
            else:
                fname, ctype, content = state_db.export_audit_logs_csv(limit=500)
            raw = content.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        elif path == "/api/assets":
            if FORCE_DEMO_MODE:
                self._send_json(
                    200,
                    {
                        "demo_mode": True,
                        "assets": [
                            {
                                "id": "ast_demo_001",
                                "filename": "product_hero.png",
                                "original_name": "product_hero.png",
                                "kind": "image",
                                "mime_type": "image/png",
                                "size_bytes": 248120,
                                "tags": ["product", "cover"],
                                "note": "主图产品白底素材（演示）",
                                "url": "",
                                "created_at": "2026-12-12T10:00:00+08:00",
                            }
                        ],
                    },
                )
            else:
                kind = (qs.get("kind") or [""])[0].strip().lower() or None
                tag = (qs.get("tag") or [""])[0].strip() or None
                self._send_json(200, {"assets": assets.list_assets(kind=kind, tag=tag)})
        elif path == "/api/plugins":
            if FORCE_DEMO_MODE:
                cat = [{**p, "enabled": p["id"] in ("tiktok", "instagram")} for p in plugins.OVERSEAS_PLUGINS]
                self._send_json(200, {"demo_mode": True, "enabled": ["instagram", "tiktok"], "plugins": cat})
            else:
                self._send_json(200, plugins.list_plugins())
        elif path == "/api/scheduler/status":
            if FORCE_DEMO_MODE:
                self._send_json(
                    200,
                    {
                        "enabled": False,
                        "daemon_running": False,
                        "interval_seconds": 300,
                        "due_jobs_count": 1,
                        "overdue_calendar_count": 1,
                        "last_tick": None,
                        "demo_mode": True,
                    },
                )
            else:
                self._send_json(200, scheduler.get_scheduler_status())
        elif path == "/api/approvals":
            if FORCE_DEMO_MODE:
                self._send_json(
                    200,
                    {
                        "approvals": [
                            {"platform": "x", "target_key": "current", "title": "Macro Liquidity Card", "status": "approved", "submitted_by": "ops_lily", "reviewed_by": "admin", "comment": "文案与配图均符合规范", "updated_at": "2026-12-12T11:30:00+08:00"},
                            {"platform": "xiaohongshu", "target_key": "current", "title": "下班后随手记录的一天", "status": "in_review", "submitted_by": "ops_lily", "reviewed_by": "", "comment": "待主管确认封面配色", "updated_at": "2026-12-12T15:10:00+08:00"},
                        ]
                    },
                )
            else:
                self._send_json(200, {"approvals": state_db.list_approvals()})
        elif path == "/api/overview":
            self._send_json(200, _get_overview_payload())
        elif path == "/api/setup/status":
            self._send_json(200, _get_setup_status_payload())
        elif path == "/api/browser/status":
            self._send_json(200, {"available": False, "active": False, "workspace": None} if FORCE_DEMO_MODE else remote_browser.status())
        elif path == "/api/publish/status":
            if FORCE_DEMO_MODE:
                self._send_json(
                    200,
                    {
                        "demo_mode": True,
                        "x_api_v2": {"configured": True, "api_key_masked": "demo...key9", "access_token_masked": "demo...tok2", "source": "demo"},
                        "browser_handoff": {"ready": True, "container_mount_root": publisher.HANDOFF_CONTAINER_ROOT},
                        "edge_worker": {"ready": True, "token_required": True},
                        "counts": {"queued": 1, "awaiting_confirm": 1, "published": 1, "failed": 0},
                        "jobs": [
                            {
                                "id": "pub_x_demo_001",
                                "platform": "x",
                                "mode": "x_api_v2",
                                "status": "published",
                                "title": "Macro Liquidity vs. Real Yields (Demo)",
                                "external_url": "https://x.com/i/web/status/1900000000000000001",
                                "created_at": "2026-12-12T10:00:00+08:00",
                                "published_at": "2026-12-12T10:01:12+08:00",
                            },
                            {
                                "id": "pub_xhs_demo_002",
                                "platform": "xiaohongshu",
                                "mode": "browser_handoff",
                                "status": "awaiting_confirm",
                                "title": "下班后用这招省下两小时复盘（演示）",
                                "handoff_dir": "/home/seluser/handoff/browser_handoff/default/pub_xhs_demo_002",
                                "created_at": "2026-12-12T14:20:00+08:00",
                            },
                            {
                                "id": "pub_dy_demo_003",
                                "platform": "douyin",
                                "mode": "edge_worker",
                                "status": "queued",
                                "title": "普通人实测AI工作台（演示）",
                                "created_at": "2026-12-12T18:00:00+08:00",
                            },
                        ],
                    },
                )
            else:
                self._send_json(200, publisher.get_publisher_status())
        elif path.startswith("/api/publish/jobs/") and "/artifact/" in path:
            if FORCE_DEMO_MODE:
                self._send_json(403, {"error": "Artifacts are disabled in read-only Demo mode"})
                return
            if not publisher.verify_edge_token(self.headers.get("Authorization")):
                self._send_json(401, {"error": "Invalid Edge Worker token"})
                return
            rest = path[len("/api/publish/jobs/"):]
            job_id, filename = rest.split("/artifact/", 1)
            resolved = publisher.resolve_job_artifact(unquote(job_id), unquote(filename))
            if not resolved:
                self._send_json(404, {"error": "Artifact not found"})
                return
            file_path, ctype = resolved
            data = file_path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        elif path == "/api/presets":
            if FORCE_DEMO_MODE:
                self._send_json(200, {"presets": demo_profiles.get_demo_presets(DEMO_PROFILE)})
            else:
                self._send_json(200, {"presets": workspaces.list_presets()})
        elif path == "/api/brand-kit":
            if FORCE_DEMO_MODE:
                self._send_json(
                    200,
                    {
                        "configured": True,
                        "brand_name": "Demo Brand Studio",
                        "industry": "AI / DTC Consumer Tech",
                        "target_audience": "效率控职场人与独立创作者",
                        "brand_voice": "克制、实测数据导向、不说空洞营销套话",
                        "product_facts": "本地优先、零封号风控闭环、13 套视觉模板秒级出图出片",
                        "forbidden_claims": "全网第一、100%涨粉、永久免费",
                        "default_cta": "评论区聊聊你的工作流",
                    },
                )
            else:
                self._send_json(200, workspaces.load_brand_kit())
        elif path == "/api/workspaces":
            self._send_json(200, _demo_workspaces_payload() if FORCE_DEMO_MODE else workspaces.list_workspaces())
        elif path == "/api/workspaces/summary":
            if FORCE_DEMO_MODE:
                ws = _demo_workspaces_payload()
                items = _demo_calendar_payload().get("items", [])
                today_key = datetime.now().strftime("%Y-%m-%d")
                scheduled_items = [item for item in items if str(item.get("status", "")).lower() == "scheduled"]
                overdue_n = sum(1 for item in scheduled_items if str(item.get("date_key") or "")[:10] < today_key)
                upcoming_n = max(0, len(scheduled_items) - overdue_n)
                demo_counts = {
                    "content_count": len(items),
                    "draft_count": 3,
                    "scheduled_count": len(scheduled_items),
                    "upcoming_count": upcoming_n,
                    "overdue_count": overdue_n,
                    "published_count": sum(1 for item in items if str(item.get("status", "")).lower() == "published"),
                    "pending_approvals": 1,
                    "pending_publish_jobs": 2,
                    "last_activity": datetime.now().astimezone().isoformat(timespec="seconds"),
                    "brand_kit_ready": True,
                    "warnings": [
                        {"code": "pending_approval", "label": "1 篇待审核", "target_view": "studio"},
                        {"code": "pending_publish", "label": "2 条待发布", "target_view": "studio"},
                    ],
                }
                empty_counts = {
                    "content_count": 0,
                    "draft_count": 0,
                    "scheduled_count": 0,
                    "upcoming_count": 0,
                    "overdue_count": 0,
                    "published_count": 0,
                    "pending_approvals": 0,
                    "pending_publish_jobs": 0,
                    "last_activity": "",
                    "brand_kit_ready": False,
                    "warnings": [{"code": "no_brand_kit", "label": "未配 Brand Kit", "target_view": "settings"}],
                }
                self._send_json(
                    200,
                    {
                        "active": ws.get("active"),
                        "demo_sample": True,
                        "workspaces": [
                            {**w, **(demo_counts if w.get("slug") == ws.get("active") else empty_counts)}
                            for w in ws.get("workspaces", [])
                        ],
                    },
                )
            else:
                self._send_json(200, workspaces.get_portfolio_health())
        elif path == "/api/workspaces/export":
            if FORCE_DEMO_MODE:
                buf = io.BytesIO()
                with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                    zf.writestr("demo_overview.json", json.dumps(_demo_overview_payload(), ensure_ascii=False, indent=2))
                    zf.writestr("demo_calendar.json", json.dumps(_demo_calendar_payload(), ensure_ascii=False, indent=2))
                self._send_bytes_download("demo-workspace-backup.zip", "application/zip", buf.getvalue())
            else:
                slug = (qs.get("slug") or [""])[0].strip().lower() or None
                fname, zbytes = workspaces.export_workspace_zip(slug=slug)
                self._send_bytes_download(fname, "application/zip", zbytes)
        elif path == "/api/templates":
            self._send_json(200, renderer.get_template_catalog())
        elif path == "/api/calendar":
            month = (qs.get("month") or [datetime.now().strftime("%Y-%m")])[0].strip() or None
            plat = (qs.get("platform") or [""])[0].strip().lower() or None
            if FORCE_DEMO_MODE:
                self._send_json(200, _demo_calendar_payload(month=month, platform=plat))
            else:
                if not state_db.DEFAULT_DB_PATH.exists():
                    state_db.ingest_all()
                items = state_db.list_calendar_items(month=month, platform=plat)
                self._send_json(
                    200,
                    {
                        "month": month or datetime.now().strftime("%Y-%m"),
                        "items": items,
                        "cadence": {
                            "x": "10:00 & 22:00 (Read-Only)",
                            "xiaohongshu": "19:30 Daily",
                            "douyin": "09:00 Daily",
                        },
                    },
                )
        elif path == "/api/export/report":
            fmt = (qs.get("format") or ["md"])[0].strip().lower()
            plat = (qs.get("platform") or [""])[0].strip().lower() or None
            start_dt = (qs.get("start") or [""])[0].strip() or None
            end_dt = (qs.get("end") or [""])[0].strip() or None
            if FORCE_DEMO_MODE:
                demo_cal = _demo_calendar_payload(month=None, platform=plat)
                demo_ov = _demo_overview_payload()
                fname, ctype, body_text = state_db.export_report(
                    fmt=fmt,
                    platform=plat,
                    override_items=demo_cal["items"],
                    override_attr=demo_ov["attribution"],
                    start_date=start_dt,
                    end_date=end_dt,
                )
            else:
                if not state_db.DEFAULT_DB_PATH.exists():
                    state_db.ingest_all()
                fname, ctype, body_text = state_db.export_report(
                    fmt=fmt,
                    platform=plat,
                    start_date=start_dt,
                    end_date=end_dt,
                )
            self._send_download(fname, ctype, body_text)
        elif path == "/api/hot-topics":
            if FORCE_DEMO_MODE:
                self._send_json(200, _demo_hot_topics_payload())
            else:
                hot = _safe_json_load(RUNTIME_ROOT / "douyin" / "ops_state" / "today_hot_topics.json")
                self._send_json(200, hot or {"fetched_at": None, "total_fetched": 0, "ai_tech_hot_topics": [], "mass_general_top_hot": []})
        elif path == "/api/drafts":
            self._send_json(200, _get_drafts_payload())
        elif path in ("/api/studio/x/history", "/api/studio/xiaohongshu/history"):
            plat = "x" if path == "/api/studio/x/history" else "xiaohongshu"
            hist = demo_profiles.get_demo_draft_history(DEMO_PROFILE, plat) if FORCE_DEMO_MODE else router.list_draft_history(plat)
            self._send_json(200, {"platform": plat, "history": hist})
        elif path == "/api/policies":
            self._send_json(200, {p: guardrails.load_policy(p) for p in ALLOWED_PLATFORMS})
        elif path == "/api/notify/status":
            self._send_json(200, _get_notify_status_payload())
        elif path == "/api/notify/history":
            hist = demo_profiles.get_demo_notify_history(DEMO_PROFILE) if FORCE_DEMO_MODE else state_db.list_notification_logs(limit=25)
            self._send_json(200, {"history": hist})
        elif path == "/api/llm/status":
            self._send_json(200, _demo_llm_status_payload() if FORCE_DEMO_MODE else router.get_llm_status())
        elif path == "/api/tasks":
            self._send_json(200, {"tasks": _demo_tasks_payload() if FORCE_DEMO_MODE else router.list_tasks(limit=15)})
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
        global DEMO_PROFILE
        path = urlparse(self.path).path
        if path == "/api/auth/login":
            if FORCE_DEMO_MODE or not auth.is_auth_enabled():
                self._send_json(200, {"ok": True, "enabled": False, "user": {"username": "local", "role": "admin"}})
                return
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            user = auth.authenticate(str(body.get("username") or ""), str(body.get("password") or ""))
            if not user:
                self._send_json(401, {"error": "用户名或密码错误"})
                return
            token = auth.create_session_token(user["username"], user["role"])
            cookie = f"{auth.SESSION_COOKIE_NAME}={token}; HttpOnly; SameSite=Lax; Path=/; Max-Age={auth.SESSION_TTL_SECONDS}"
            self._send_json_with_cookie(200, {"ok": True, "enabled": True, "user": user}, cookie)
            return
        if path == "/api/auth/logout":
            cookie = f"{auth.SESSION_COOKIE_NAME}=; HttpOnly; SameSite=Lax; Path=/; Max-Age=0"
            self._send_json_with_cookie(200, {"ok": True}, cookie)
            return
        session_user = self._require_auth("POST", path)
        if session_user is None:
            return
        if path in ("/api/browser/start", "/api/browser/stop"):
            if FORCE_DEMO_MODE:
                self._send_json(403, {"error": "Remote browser is disabled in read-only Demo mode"})
                return
            try:
                result = remote_browser.start() if path.endswith("/start") else remote_browser.stop()
                self._send_json(200, result)
            except (OSError, RuntimeError, ValueError) as exc:
                self._send_json(503, {"error": f"Remote browser unavailable: {exc}"})
            return
        if FORCE_DEMO_MODE and path not in (
            "/api/compliance/check",
            "/api/compliance/autofix",
            "/api/studio/preview-html",
            "/api/studio/x/diff",
            "/api/studio/xiaohongshu/diff",
            "/api/notify/test-channel",
            "/api/demo/profile",
        ):
            self._send_json(403, {"error": "Demo 演示模式已锁定本地写入；去掉 --demo 即可启动可写工作台"})
            return
        if path == "/api/demo/profile":
            if not FORCE_DEMO_MODE:
                self._send_json(400, {"error": "Demo profile switching requires --demo mode"})
                return
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            raw = str(body.get("profile") or "").strip().lower()
            if raw not in demo_profiles.ALLOWED_DEMO_PROFILES:
                self._send_json(400, {"error": f"Invalid demo profile: {raw}"})
                return
            DEMO_PROFILE = raw
            self._send_json(
                200,
                {
                    "ok": True,
                    "demo_profile": DEMO_PROFILE,
                    "demo_profiles": demo_profiles.list_demo_profiles(),
                },
            )
            return
        if path == "/api/publish/overseas/dispatch":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            try:
                dry = bool(body.get("dry_run"))
                res = overseas_publishers.dispatch_overseas_publish(
                    platform=str(body.get("platform") or ""),
                    title=str(body.get("title") or ""),
                    caption=str(body.get("caption") or ""),
                    media_url=str(body.get("media_url") or ""),
                    media_type=str(body.get("media_type") or "VIDEO"),
                    privacy=str(body.get("privacy") or "private"),
                    dry_run=dry,
                )
                if not dry and res.get("ok"):
                    state_db.log_audit_event(
                        actor=str(session_user.get("username") or "local"),
                        role=str(session_user.get("role") or "operator"),
                        action="overseas.publish",
                        target=str(res.get("platform") or ""),
                        detail=str(res.get("external_id") or res.get("upload_session_url") or "dispatched"),
                    )
                self._send_json(200 if res.get("ok") else 422, res)
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            return
        if path == "/api/render/enqueue":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            plat = str(body.get("platform") or "").strip().lower()
            kind = str(body.get("kind") or ("x_card" if plat == "x" else "xhs_cards")).strip().lower()
            payload = body.get("draft") if isinstance(body.get("draft"), dict) else body
            try:
                job = render_queue.DEFAULT_POOL.enqueue(platform=plat or "x", kind=kind, payload=payload)
                self._send_json(202, {"ok": True, "job": job})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            return
        if path == "/api/metrics/import":
            body = self._read_json_body(max_bytes=8_000_000)
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body or CSV too large"})
                return
            try:
                dry = bool(body.get("dry_run"))
                res = metrics_import.import_metrics_csv(
                    csv_text=str(body.get("csv_text") or ""),
                    platform=str(body.get("platform") or "auto"),
                    dry_run=dry,
                )
                if not dry:
                    state_db.log_audit_event(
                        actor=str(session_user.get("username") or "local"),
                        role=str(session_user.get("role") or "operator"),
                        action="metrics.import",
                        target=str(res.get("platform") or ""),
                        detail=f"rows={res.get('row_count', 0)} updated={res.get('updated_count', 0)} inserted={res.get('inserted_count', 0)}",
                    )
                self._send_json(200, res)
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            return
        if path == "/api/license/activate":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            try:
                res = licensing.save_license_key(str(body.get("license_key") or ""))
                state_db.log_audit_event(
                    actor=str(session_user.get("username") or "admin"),
                    role=str(session_user.get("role") or "admin"),
                    action="license.activate",
                    target=str(res.get("edition") or ""),
                    detail=f"licensee={res.get('licensee', '')}",
                )
                self._send_json(200, {"ok": True, **res})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            return
        if path == "/api/assets/upload":
            body = self._read_json_body(max_bytes=36_000_000)
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body or file exceeds upload size limit"})
                return
            try:
                rec = assets.save_asset_base64(
                    filename=str(body.get("filename") or ""),
                    data_base64=str(body.get("data_base64") or ""),
                    tags=body.get("tags"),
                    note=str(body.get("note") or ""),
                )
                self._send_json(200, {"ok": True, "asset": rec})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            return
        if path == "/api/assets/delete":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            ok = assets.delete_asset(str(body.get("id") or ""))
            self._send_json(200 if ok else 404, {"ok": ok})
            return
        if path == "/api/plugins/toggle":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            try:
                res = plugins.toggle_plugin(str(body.get("id") or ""), bool(body.get("enabled")))
                self._send_json(200, {"ok": True, **res})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            return
        if path == "/api/scheduler/tick":
            body = self._read_json_body() or {}
            res = scheduler.run_scheduler_tick(
                dry_run=bool(body.get("dry_run")),
                dispatch_x_api=bool(body.get("dispatch_x_api", True)),
                notify_overdue=bool(body.get("notify_overdue", True)),
            )
            self._send_json(200, res)
            return
        if path == "/api/brand-kit":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            saved = workspaces.save_brand_kit(body)
            self._send_json(200, {"ok": True, **saved})
            return
        if path == "/api/branding":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            try:
                updated = branding.save_branding(body)
                self._send_json(200, {"ok": True, **updated})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            return
        if path == "/api/approvals/submit":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            try:
                rec = state_db.set_approval_status(
                    platform=str(body.get("platform") or "").strip().lower(),
                    target_key=str(body.get("target_key") or "current").strip() or "current",
                    status="in_review",
                    title=str(body.get("title") or ""),
                    submitted_by=str(session_user.get("username") or "local"),
                    comment=str(body.get("comment") or ""),
                )
                state_db.log_audit_event(
                    actor=str(session_user.get("username") or "local"),
                    role=str(session_user.get("role") or "operator"),
                    action="approval.submit",
                    target=f"{rec['platform']}:{rec['target_key']}",
                    detail=str(body.get("comment") or rec.get("title") or ""),
                )
                self._send_json(200, {"ok": True, "approval": rec})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            return
        if path == "/api/approvals/decide":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            decision = str(body.get("decision") or "").strip().lower()
            if decision not in ("approved", "rejected"):
                self._send_json(400, {"error": "decision must be 'approved' or 'rejected'"})
                return
            try:
                rec = state_db.set_approval_status(
                    platform=str(body.get("platform") or "").strip().lower(),
                    target_key=str(body.get("target_key") or "current").strip() or "current",
                    status=decision,
                    title=str(body.get("title") or ""),
                    reviewed_by=str(session_user.get("username") or "admin"),
                    comment=str(body.get("comment") or ""),
                )
                state_db.log_audit_event(
                    actor=str(session_user.get("username") or "admin"),
                    role=str(session_user.get("role") or "admin"),
                    action="approval.decide",
                    target=f"{rec['platform']}:{rec['target_key']}",
                    detail=f"{decision} · {body.get('comment') or ''}".strip(" ·"),
                )
                self._send_json(200, {"ok": True, "approval": rec})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            return
        if path == "/api/publish/config":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            try:
                res = publisher.save_publishing_config(
                    api_key=body.get("api_key"),
                    api_secret=body.get("api_secret"),
                    access_token=body.get("access_token"),
                    access_token_secret=body.get("access_token_secret"),
                    clear_x_api=bool(body.get("clear_x_api")),
                )
                self._send_json(200, {"ok": True, **res})
            except Exception as exc:
                self._send_json(400, {"error": str(exc)})
            return
        if path == "/api/publish/enqueue":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            try:
                res = publisher.enqueue_from_studio(
                    platform=str(body.get("platform") or ""),
                    mode=body.get("mode"),
                    episode_id=body.get("episode_id"),
                    scheduled_for=body.get("scheduled_for"),
                    execute_now=bool(body.get("execute_now")),
                    dry_run=bool(body.get("dry_run")),
                )
                self._send_json(200, res)
            except (ValueError, KeyError) as exc:
                self._send_json(400, {"error": str(exc)})
            return
        if path == "/api/publish/execute":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            job_id = str(body.get("job_id") or "").strip()
            if not job_id:
                self._send_json(400, {"error": "Missing job_id"})
                return
            try:
                res = publisher.execute_job(job_id, dry_run=bool(body.get("dry_run")))
                self._send_json(200 if res.get("ok") else 422, res)
            except KeyError as exc:
                self._send_json(404, {"error": str(exc)})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            return
        if path == "/api/publish/confirm":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            job_id = str(body.get("job_id") or "").strip()
            if not job_id:
                self._send_json(400, {"error": "Missing job_id"})
                return
            try:
                res = publisher.confirm_job_published(
                    job_id,
                    external_url=str(body.get("external_url") or ""),
                    external_id=str(body.get("external_id") or ""),
                )
                state_db.log_audit_event(
                    actor=str(session_user.get("username") or "local"),
                    role=str(session_user.get("role") or "operator"),
                    action="publish.confirm",
                    target=job_id,
                    detail=str(body.get("external_url") or "confirmed"),
                )
                self._send_json(200, res)
            except KeyError as exc:
                self._send_json(404, {"error": str(exc)})
            return
        if path == "/api/publish/cancel":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            job_id = str(body.get("job_id") or "").strip()
            if not job_id:
                self._send_json(400, {"error": "Missing job_id"})
                return
            try:
                res = publisher.cancel_job(job_id)
                self._send_json(200, res)
            except KeyError as exc:
                self._send_json(404, {"error": str(exc)})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            return
        if path == "/api/publish/edge/claim":
            if not publisher.verify_edge_token(self.headers.get("Authorization")):
                self._send_json(401, {"error": "Invalid Edge Worker token"})
                return
            body = self._read_json_body() or {}
            worker_id = str(body.get("worker_id") or "edge-worker").strip()
            platforms = body.get("platforms") if isinstance(body.get("platforms"), list) else None
            job = state_db.claim_next_edge_job(worker_id, platforms=platforms)
            if job and not job.get("handoff_dir"):
                res = publisher.execute_job(job["id"], dry_run=False)
                job = res.get("job") or job
                state_db.update_publish_job(job["id"], status="preparing", worker_id=worker_id)
                job = state_db.get_publish_job(job["id"]) or job
            creator_url = publisher.CREATOR_URLS.get(job["platform"], "") if job else ""
            self._send_json(200, {"ok": True, "job": job, "creator_url": creator_url})
            return
        if path == "/api/publish/edge/report":
            if not publisher.verify_edge_token(self.headers.get("Authorization")):
                self._send_json(401, {"error": "Invalid Edge Worker token"})
                return
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            job_id = str(body.get("job_id") or "").strip()
            new_status = str(body.get("status") or "").strip().lower()
            if not job_id or new_status not in ("awaiting_confirm", "published", "failed"):
                self._send_json(400, {"error": "Requires job_id and status in (awaiting_confirm, published, failed)"})
                return
            try:
                if new_status == "published":
                    res = publisher.confirm_job_published(
                        job_id,
                        external_url=str(body.get("external_url") or ""),
                        external_id=str(body.get("external_id") or ""),
                    )
                    self._send_json(200, res)
                else:
                    updated = state_db.update_publish_job(
                        job_id,
                        status=new_status,
                        error_message=str(body.get("error_message") or ""),
                    )
                    if not updated:
                        self._send_json(404, {"error": f"Publish job not found: {job_id}"})
                        return
                    self._send_json(200, {"ok": True, "job": updated})
            except KeyError as exc:
                self._send_json(404, {"error": str(exc)})
            return
        if path == "/api/studio/preview-html":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            plat = str(body.get("platform") or "").strip().lower()
            draft = body.get("draft") if isinstance(body.get("draft"), dict) else body
            if plat == "x":
                style_id, page_html = renderer.build_x_card_html(
                    draft,
                    handle_override=demo_profiles.get_demo_handle(DEMO_PROFILE) if FORCE_DEMO_MODE else None,
                )
                self._send_json(
                    200,
                    {"ok": True, "platform": "x", "card_style": style_id, "width": 1200, "height": 675, "html": page_html},
                )
            elif plat == "xiaohongshu":
                fmt, slides_html = renderer.build_xhs_slides_html(
                    draft,
                    footer_tag_override=demo_profiles.get_demo_xhs_name(DEMO_PROFILE) if FORCE_DEMO_MODE else None,
                )
                self._send_json(
                    200,
                    {"ok": True, "platform": "xiaohongshu", "format_id": fmt, "width": 900, "height": 1200, "slides_html": slides_html},
                )
            else:
                self._send_json(400, {"error": f"Preview unsupported for platform: {plat}"})
            return
        if path in ("/api/studio/x/diff", "/api/studio/xiaohongshu/diff"):
            plat = "x" if path == "/api/studio/x/diff" else "xiaohongshu"
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            version_id = str(body.get("version_id") or "").strip()
            cur_draft = body.get("current_draft") if isinstance(body.get("current_draft"), dict) else None
            if FORCE_DEMO_MODE:
                self._send_json(200, demo_profiles.get_demo_draft_diff(DEMO_PROFILE, plat, version_id, current_draft=cur_draft))
                return
            try:
                res = router.diff_draft_version(plat, version_id, current_draft=cur_draft)
                self._send_json(200, res)
            except FileNotFoundError as exc:
                self._send_json(404, {"error": str(exc)})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            return
        if path == "/api/sync":
            counts = state_db.ingest_all()
            self._send_json(200, {"ok": True, "ingested": counts})
        elif path == "/api/hot-topics/refresh":
            script = REPO_ROOT / "platforms" / "douyin" / "scripts" / "fetch_hot_topics.py"
            out_file = RUNTIME_ROOT / "douyin" / "ops_state" / "today_hot_topics.json"
            res = subprocess.run(
                [sys.executable, str(script), "--out", str(out_file)],
                capture_output=True,
                text=True,
                timeout=25,
            )
            hot = _safe_json_load(out_file)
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
        elif path == "/api/compliance/autofix":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            platform = str(body.get("platform") or "").strip().lower()
            if platform not in ALLOWED_PLATFORMS:
                self._send_json(400, {"error": "Invalid platform"})
                return
            res = guardrails.auto_fix_content(
                platform=platform,
                title=str(body.get("title") or ""),
                body=str(body.get("body") or ""),
                format_id=str(body.get("format_id") or ""),
                target_handle=str(body.get("target_handle") or ""),
                target_url=str(body.get("target_url") or ""),
                is_reply=bool(body.get("is_reply")),
            )
            self._send_json(200, res)
        elif path == "/api/notify/test-channel":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            ch = str(body.get("channel") or "").strip().lower()
            if ch not in notifier.ALLOWED_CHANNELS:
                self._send_json(400, {"error": f"Unsupported channel: {ch}"})
                return
            dry_run = bool(body.get("dry_run"))
            if FORCE_DEMO_MODE:
                demo_ch = _demo_notify_status_payload()["channels"].get(ch, {})
                if not demo_ch.get("configured"):
                    self._send_json(
                        200,
                        {
                            "ok": False,
                            "channel": ch,
                            "dry_run": True,
                            "results": [{"channel": ch, "ok": False, "latency_ms": 0, "error": "Demo 场景下该渠道未配置"}],
                        },
                    )
                else:
                    self._send_json(
                        200,
                        {
                            "ok": True,
                            "channel": ch,
                            "dry_run": True,
                            "results": [{"channel": f"{ch}#1", "ok": True, "http_status": 200, "latency_ms": 42, "status": "demo_ok"}],
                        },
                    )
                return
            try:
                res = notifier.send_notification(
                    title=f"[social-ops-agent] {ch.upper()} 通道连通性检测",
                    body="这是一条单渠道健康探针消息，用于验证 Webhook 延迟与鉴权状态。",
                    dry_run=dry_run,
                    channel=ch,
                )
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
                return
            safe_results = []
            for item in res.get("results", []):
                clean_item = {k: v for k, v in item.items() if k != "payload"}
                if "payload" in item:
                    clean_item["payload_preview"] = item["payload"]
                safe_results.append(clean_item)
            self._send_json(
                200,
                {
                    "ok": bool(safe_results) and all(r.get("ok") or r.get("status") == "dry_run" for r in safe_results),
                    "channel": ch,
                    "dry_run": res["dry_run"],
                    "skipped_disabled": bool(res.get("skipped_disabled")),
                    "configured_channels": res["configured_channels"],
                    "results": safe_results,
                },
            )
        elif path == "/api/notify/send":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            title = str(body.get("title") or "[social-ops-agent] Workbench Notice").strip()
            text = str(body.get("body") or "").strip()
            dry_run = bool(body.get("dry_run"))
            channel = str(body.get("channel") or "").strip().lower() or None
            try:
                res = notifier.send_notification(title, text, dry_run=dry_run, channel=channel)
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
                return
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
                    "skipped_disabled": bool(res.get("skipped_disabled")),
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
                res = router.dispatch_task_to_studios(
                    task_id,
                    x_preset=str(body.get("x_preset") or ""),
                    xhs_preset=str(body.get("xhs_preset") or ""),
                )
                if body.get("auto_render"):
                    rendered: dict[str, Any] = {}
                    dispatched = res.get("dispatched") or {}
                    if dispatched.get("x"):
                        try:
                            x_draft = _safe_json_load(RUNTIME_ROOT / "x" / "current_draft.json") or {}
                            rendered["x"] = renderer.render_x_card(x_draft)
                        except Exception as exc:
                            rendered["x_error"] = str(exc)
                    if dispatched.get("xiaohongshu"):
                        try:
                            xhs_draft = _safe_json_load(RUNTIME_ROOT / "xiaohongshu" / "current_draft.json") or {}
                            rendered["xiaohongshu"] = renderer.render_xhs_cards(xhs_draft)
                        except Exception as exc:
                            rendered["xiaohongshu_error"] = str(exc)
                    if dispatched.get("douyin_episode") and body.get("render_douyin", True):
                        ep_id = str(dispatched["douyin_episode"])
                        ep_loaded = _safe_json_load(RUNTIME_ROOT / "douyin" / "drafts" / ep_id / "episode.json") or {}
                        ep_voice = str(ep_loaded.get("voice") or "zh-CN-XiaoxiaoNeural")
                        ep_rate = str(ep_loaded.get("rate") or "+28%")
                        if ep_rate not in ALLOWED_DOUYIN_RATES:
                            ep_rate = "+28%"
                        job_id = f"job_{uuid.uuid4().hex[:8]}"
                        JOBS[job_id] = {"job_id": job_id, "episode_id": ep_id, "status": "running", "step": "准备任务中...", "log_tail": ""}
                        t = threading.Thread(target=_run_douyin_render_job, args=(job_id, ep_id, ep_voice, ep_rate), daemon=True)
                        t.start()
                        rendered["douyin_job_id"] = job_id
                        rendered["douyin_episode"] = ep_id
                    res["rendered"] = rendered
                self._send_json(200, res)
            except FileNotFoundError as exc:
                self._send_json(404, {"error": str(exc)})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
        elif path == "/api/router/autofix-task":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            task_id = str(body.get("task_id") or "").strip()
            try:
                task = router.autofix_task_bundle(task_id)
                self._send_json(200, task)
            except FileNotFoundError as exc:
                self._send_json(404, {"error": str(exc)})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
        elif path == "/api/router/apply-presets":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            task_id = str(body.get("task_id") or "").strip()
            try:
                task = router.apply_presets_to_task(
                    task_id,
                    x_preset=str(body.get("x_preset") or ""),
                    xhs_preset=str(body.get("xhs_preset") or ""),
                )
                self._send_json(200, task)
            except FileNotFoundError as exc:
                self._send_json(404, {"error": str(exc)})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
        elif path == "/api/router/schedule-task":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            task_id = str(body.get("task_id") or "").strip()
            sched_date = str(body.get("scheduled_date") or "").strip()
            plats = body.get("platforms") if isinstance(body.get("platforms"), list) else None
            try:
                res = router.schedule_task_to_calendar(task_id, sched_date, platforms=plats)
                self._send_json(200, res)
            except FileNotFoundError as exc:
                self._send_json(404, {"error": str(exc)})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
        elif path == "/api/calendar/schedule":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            try:
                item = state_db.schedule_content_item(
                    platform=str(body.get("platform") or ""),
                    title=str(body.get("title") or ""),
                    scheduled_date=str(body.get("scheduled_date") or ""),
                    format_id=str(body.get("format_id") or ""),
                    notes=str(body.get("notes") or ""),
                )
                self._send_json(200, {"ok": True, "item": item})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
        elif path == "/api/calendar/update":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            try:
                updated = state_db.update_content_item(
                    int(body.get("id")),
                    title=body.get("title") if "title" in body else None,
                    scheduled_date=body.get("scheduled_date") if "scheduled_date" in body else None,
                    format_id=body.get("format_id") if "format_id" in body else None,
                    status=body.get("status") if "status" in body else None,
                    notes=body.get("notes") if "notes" in body else None,
                    views=body.get("views") if "views" in body and body.get("views") != "" else None,
                    likes=body.get("likes") if "likes" in body and body.get("likes") != "" else None,
                    comments=body.get("comments") if "comments" in body and body.get("comments") != "" else None,
                    saves=body.get("saves") if "saves" in body and body.get("saves") != "" else None,
                )
                if not updated:
                    self._send_json(404, {"error": "Item not found"})
                    return
                self._send_json(200, {"ok": True, "item": updated})
            except (TypeError, ValueError) as exc:
                self._send_json(400, {"error": str(exc)})
        elif path == "/api/calendar/status":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            try:
                ok = state_db.update_content_status(int(body.get("id")), str(body.get("status") or ""))
                if not ok:
                    self._send_json(404, {"error": "Item not found"})
                    return
                self._send_json(200, {"ok": True})
            except (TypeError, ValueError) as exc:
                self._send_json(400, {"error": str(exc)})
        elif path == "/api/calendar/delete":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            try:
                ok = state_db.delete_content_item(int(body.get("id")))
                if not ok:
                    self._send_json(404, {"error": "Item not found"})
                    return
                self._send_json(200, {"ok": True})
            except (TypeError, ValueError) as exc:
                self._send_json(400, {"error": str(exc)})
        elif path == "/api/calendar/batch-shift":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            try:
                res = state_db.batch_shift_calendar_dates(
                    item_ids=body.get("item_ids") or [],
                    delta_days=int(body.get("delta_days") or 0),
                    dry_run=bool(body.get("dry_run")),
                )
                self._send_json(200, res)
            except (TypeError, ValueError) as exc:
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
                if body.get("title") or body.get("body"):
                    router.save_xhs_draft_files(body)
                res = renderer.render_xhs_cards(body)
                self._send_json(200, res)
            except Exception as exc:
                self._send_json(500, {"error": str(exc)})
        elif path in ("/api/studio/x/rollback", "/api/studio/xiaohongshu/rollback"):
            plat = "x" if path == "/api/studio/x/rollback" else "xiaohongshu"
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            version_id = str(body.get("version_id") or "").strip()
            try:
                res = router.rollback_draft(plat, version_id)
                self._send_json(200, res)
            except FileNotFoundError as exc:
                self._send_json(404, {"error": str(exc)})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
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
            ep_loaded = _safe_json_load(ep_dir / "episode.json") or {}
            raw_rate = str(body.get("rate") or ep_loaded.get("rate") or "+28%").strip()
            rate = raw_rate if raw_rate in ALLOWED_DOUYIN_RATES else "+28%"
            job_id = f"job_{uuid.uuid4().hex[:8]}"
            JOBS[job_id] = {"job_id": job_id, "episode_id": ep_id, "status": "running", "step": "准备任务中...", "log_tail": ""}
            t = threading.Thread(target=_run_douyin_render_job, args=(job_id, ep_id, voice, rate), daemon=True)
            t.start()
            self._send_json(200, {"ok": True, "job_id": job_id, "episode_id": ep_id, "rate": rate})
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
        elif path == "/api/workspaces":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            try:
                entry = workspaces.create_workspace(
                    slug=str(body.get("slug") or ""),
                    name=str(body.get("name") or ""),
                    description=str(body.get("description") or ""),
                )
                reg = workspaces.switch_workspace(entry["slug"])
                _stop_browser_session_on_workspace_change()
                self._send_json(200, {"ok": True, "created": entry, **reg})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
        elif path == "/api/workspaces/switch":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            try:
                reg = workspaces.switch_workspace(str(body.get("slug") or "default"))
                _stop_browser_session_on_workspace_change()
                self._send_json(200, {"ok": True, **reg})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
        elif path == "/api/tasks/delete":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            try:
                res = router.delete_task(str(body.get("task_id") or ""))
                self._send_json(200, res)
            except FileNotFoundError as exc:
                self._send_json(404, {"error": str(exc)})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
        elif path == "/api/workspaces/import":
            body = self._read_json_body(max_bytes=28_000_000)
            if body is None:
                self._send_json(400, {"error": "Invalid or oversized JSON body (max 20 MB ZIP)"})
                return
            b64_raw = str(body.get("zip_base64") or "").strip()
            if not b64_raw:
                self._send_json(400, {"error": "zip_base64 is required"})
                return
            if "," in b64_raw and b64_raw.startswith("data:"):
                b64_raw = b64_raw.split(",", 1)[1]
            try:
                raw_zip = base64.b64decode(b64_raw, validate=True)
                res = workspaces.import_workspace_zip(
                    raw_zip,
                    target_slug=str(body.get("slug") or "").strip() or None,
                    target_name=str(body.get("name") or "").strip() or None,
                    overwrite=bool(body.get("overwrite")),
                )
                _stop_browser_session_on_workspace_change()
                self._send_json(200, res)
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
        elif path == "/api/workspaces/delete":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            try:
                reg = workspaces.delete_workspace(str(body.get("slug") or ""))
                _stop_browser_session_on_workspace_change()
                self._send_json(200, {"ok": True, **reg})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
        elif path == "/api/presets":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            try:
                presets = workspaces.save_preset(
                    name=str(body.get("name") or ""),
                    platform=str(body.get("platform") or ""),
                    config=body.get("config") if isinstance(body.get("config"), dict) else {},
                )
                self._send_json(200, {"ok": True, "presets": presets})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
        elif path == "/api/presets/delete":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            presets = workspaces.delete_preset(
                name=str(body.get("name") or ""),
                platform=str(body.get("platform") or ""),
            )
            self._send_json(200, {"ok": True, "presets": presets})
        else:
            self._send_json(404, {"error": f"Unknown POST endpoint: {path}"})

    def do_PUT(self) -> None:
        path = urlparse(self.path).path
        if self._require_auth("PUT", path) is None:
            return
        if FORCE_DEMO_MODE:
            self._send_json(403, {"error": "Demo 演示模式已锁定本地写入；去掉 --demo 即可启动可写工作台"})
            return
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
            self._send_json(200, router.save_xhs_draft_files(body))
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
            if body.get("rate") in ALLOWED_DOUYIN_RATES:
                ep_data["rate"] = body["rate"]
            if body.get("theme") in ("dark", "editorial"):
                ep_data["theme"] = body["theme"]
                ep_data.setdefault("cover", {})["theme"] = body["theme"]
            if isinstance(body.get("cover"), dict):
                cover_upd = dict(body["cover"])
                comp = cover_upd.pop("compare", "__MISSING__")
                ep_data.setdefault("cover", {}).update(cover_upd)
                if comp is None:
                    ep_data["cover"].pop("compare", None)
                elif isinstance(comp, dict) and any(str(v or "").strip() for v in comp.values()):
                    ep_data["cover"]["compare"] = {
                        "before_label": str(comp.get("before_label") or ""),
                        "before_value": str(comp.get("before_value") or ""),
                        "after_label": str(comp.get("after_label") or ""),
                        "after_value": str(comp.get("after_value") or ""),
                    }
            if isinstance(body.get("beats"), list):
                ep_data["beats"] = body["beats"]
            ep_file.write_text(json.dumps(ep_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            self._send_json(200, {"ok": True, "episode": ep_data})
        elif path == "/api/accounts/config":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON payload"})
                return
            accounts = save_accounts_config(
                browser_profile=body.get("browser_profile"),
                x_handle=body.get("x_handle"),
                xhs_name=body.get("xhs_name"),
                douyin_name=body.get("douyin_name"),
            )
            self._send_json(200, {"ok": True, "accounts": accounts, "setup": _get_setup_status_payload()})
        elif path == "/api/notify/config":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON payload"})
                return
            notifier.save_notification_config(
                enabled=body.get("enabled"),
                feishu_webhook=body.get("feishu_webhook"),
                wework_webhook=body.get("wework_webhook"),
                wework_msg_type=body.get("wework_msg_type"),
                telegram_bot_token=body.get("telegram_bot_token"),
                telegram_chat_id=body.get("telegram_chat_id"),
                dingtalk_webhook=body.get("dingtalk_webhook"),
                clear_channels=body.get("clear_channels") if isinstance(body.get("clear_channels"), list) else None,
            )
            self._send_json(200, {"ok": True, "status": _get_notify_status_payload()})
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
                clear_key=bool(body.get("clear_key")),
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


def run_server(host: str = "127.0.0.1", port: int = 8787, demo_mode: bool = False, demo_profile: str = "default") -> None:
    """Start the local Web Operations Workbench server."""
    global FORCE_DEMO_MODE, DEMO_PROFILE
    DEMO_PROFILE = demo_profiles.normalize_profile(demo_profile)
    if demo_mode or DEMO_PROFILE != "default":
        FORCE_DEMO_MODE = True
    if not FORCE_DEMO_MODE:
        workspaces.apply_active_workspace()
        if not state_db.DEFAULT_DB_PATH.exists():
            state_db.ingest_all()
        if scheduler.start_background_scheduler_if_enabled():
            print("Background schedule runner enabled (SOA_SCHEDULER_ENABLED=true)", flush=True)
    httpd = ThreadingHTTPServer((host, port), WorkbenchHandler)
    mode_tag = f" [DEMO MODE: {DEMO_PROFILE}]" if FORCE_DEMO_MODE else ""
    print(f"Social Ops Workbench{mode_tag} running at http://{host}:{port}", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
