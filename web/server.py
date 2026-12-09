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

from core import __version__, guardrails, notifier, renderer, router, state_db, workspaces  # noqa: E402

RUNTIME_ROOT = (REPO_ROOT / "runtime").resolve()
STATIC_ROOT = (Path(__file__).resolve().parent / "static").resolve()
LOCAL_CONFIG_PATH = REPO_ROOT / "config" / "accounts.local.yaml"
EXAMPLE_CONFIG_PATH = REPO_ROOT / "config" / "accounts.example.yaml"
ALLOWED_MEDIA_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".mp4", ".mp3", ".wav"}
ALLOWED_PLATFORMS = ("x", "xiaohongshu", "douyin")
ALLOWED_DOUYIN_RATES = ("+15%", "+22%", "+28%", "+35%")
JOBS: dict[str, dict[str, Any]] = {}
FORCE_DEMO_MODE = os.environ.get("SOCIAL_OPS_DEMO", "").strip().lower() in ("1", "true", "yes")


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
    return {
        "demo_mode": True,
        "explicit_demo": FORCE_DEMO_MODE,
        "total_items": 15,
        "snapshots": {
            "x": {"platform": "x", "followers": 420, "following": 38, "health_status": "Read-Only Clean", "captured_at": "2026-12-08T09:30:00+08:00"},
            "xiaohongshu": {"platform": "xiaohongshu", "followers": 1280, "impressions_7d": 18400, "views_7d": 3420, "health_status": "ok", "captured_at": "2026-12-08T09:30:00+08:00"},
            "douyin": {"platform": "douyin", "followers": 2150, "health_status": "ok", "captured_at": "2026-12-08T09:30:00+08:00"},
        },
        "xhs_latest": {"impressions_7d": 18400, "views_7d": 3420, "cover_ctr_7d": "21.4%", "likes_and_saves": 296},
        "attribution": {
            "formats": [
                {"platform": "douyin", "format_id": "v3_short_video", "item_count": 6, "avg_views": 2480.0, "max_views": 6200, "avg_likes": 68.0, "avg_comments": 14.0, "avg_saves": 52.0},
                {"platform": "xiaohongshu", "format_id": "life_comic", "item_count": 5, "avg_views": 640.0, "max_views": 1420, "avg_likes": 22.0, "avg_comments": 6.0, "avg_saves": 19.0},
                {"platform": "xiaohongshu", "format_id": "community_chat", "item_count": 3, "avg_views": 490.0, "max_views": 880, "avg_likes": 15.0, "avg_comments": 9.0, "avg_saves": 11.0},
                {"platform": "x", "format_id": "main_post", "item_count": 5, "avg_views": 310.0, "max_views": 740, "avg_likes": 9.0, "avg_comments": 2.0, "avg_saves": 6.0},
            ],
            "active_cooldowns": {"xiaohongshu": {"last_2_formats": ["community_chat", "honest_review"], "light_infographic_blocked": False, "ba_pattern_used_last_7d": False}},
        },
        "top_items": [
            {"platform": "douyin", "external_id": "demo_ep06", "title": "本地AI助手真的能替我干活吗？30秒实测给你看 #AI #AIGC", "format_id": "v3_short_video", "status": "published", "published_at": "2026-12-07", "views": 6200, "likes": 148, "comments": 32, "saves": 94, "shares": 41},
            {"platform": "xiaohongshu", "external_id": "demo_xhs04", "title": "下班后让AI帮我想了一个高情商推掉聚会的理由", "format_id": "life_comic", "status": "published", "published_at": "2026-12-06", "views": 1420, "likes": 46, "comments": 18, "saves": 39, "shares": 12},
            {"platform": "x", "external_id": "demo_x03", "title": "Why browser-first agent workflows beat brittle unofficial APIs", "format_id": "main_post", "status": "draft", "published_at": "2026-12-07", "views": 740, "likes": 24, "comments": 5, "saves": 17, "shares": 8},
        ],
        "policies": {p: {"write_mode": policies[p].get("write_mode", "")} for p in ALLOWED_PLATFORMS},
        "trend": {
            "days": 14,
            "series": [
                {"date": (datetime.now() - timedelta(days=13 - i)).strftime("%Y-%m-%d"), "items": 1 if i % 2 == 0 else 2, "views": v, "likes": max(4, v // 32)}
                for i, v in enumerate([420, 580, 510, 790, 940, 860, 1120, 980, 1340, 1210, 1680, 1520, 1950, 2180])
            ],
            "recent_7d_views": 10860,
            "prev_7d_views": 5220,
            "delta_pct": 108.0,
        },
        "doctor": {
            "state_db": True,
            "douyin_venv": True,
            "remotion": True,
            "ffprobe": True,
            "skill_md": True,
            "policies": True,
        },
    }


def _demo_drafts_payload() -> dict[str, Any]:
    x_svg = _svg_data_uri(
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="675" viewBox="0 0 1200 675">'
        '<rect width="1200" height="675" fill="#0B1120"/>'
        '<rect x="44" y="44" width="1112" height="587" rx="24" fill="#111827" stroke="#1E293B" stroke-width="2"/>'
        '<text x="86" y="116" fill="#38BDF8" font-size="26" font-family="sans-serif" font-weight="700">DESK TAPE · LOCAL BROWSER ARCHITECTURE</text>'
        '<text x="86" y="196" fill="#F8FAFC" font-size="52" font-family="sans-serif" font-weight="800">Zero-Ban Multi-Platform Ops</text>'
        '<rect x="86" y="256" width="490" height="145" rx="16" fill="#0F172A" stroke="#334155"/>'
        '<text x="116" y="308" fill="#94A3B8" font-size="22" font-family="sans-serif">RISK GUARDRAIL</text>'
        '<text x="116" y="366" fill="#10B981" font-size="40" font-family="sans-serif" font-weight="800">0 Headless Hacks</text>'
        '<rect x="614" y="256" width="490" height="145" rx="16" fill="#0F172A" stroke="#334155"/>'
        '<text x="644" y="308" fill="#94A3B8" font-size="22" font-family="sans-serif">ENGINE COST</text>'
        '<text x="644" y="366" fill="#38BDF8" font-size="40" font-family="sans-serif" font-weight="800">$0 Subscription</text>'
        '<text x="86" y="575" fill="#94A3B8" font-size="26" font-family="sans-serif">Real browser session + offline SQLite attribution + Feishu push</text>'
        '</svg>'
    )
    xhs_svg_1 = _svg_data_uri(
        '<svg xmlns="http://www.w3.org/2000/svg" width="900" height="1200" viewBox="0 0 900 1200">'
        '<rect width="900" height="1200" fill="#FFFDF7"/>'
        '<rect x="44" y="44" width="812" height="1112" rx="28" fill="#FFFFFF" stroke="#1F2937" stroke-width="5"/>'
        '<rect x="92" y="110" width="250" height="54" rx="27" fill="#FEF3C7" stroke="#D97706" stroke-width="2"/>'
        '<text x="217" y="146" text-anchor="middle" fill="#92400E" font-size="26" font-family="sans-serif" font-weight="700">普通人用AI日常</text>'
        '<text x="92" y="290" fill="#111827" font-size="68" font-family="sans-serif" font-weight="900">下班后不想</text>'
        '<text x="92" y="380" fill="#DC2626" font-size="68" font-family="sans-serif" font-weight="900">应付无效聚会？</text>'
        '<rect x="92" y="460" width="716" height="460" rx="24" fill="#F9FAFB" stroke="#E5E7EB" stroke-width="3"/>'
        '<text x="132" y="545" fill="#374151" font-size="36" font-family="sans-serif" font-weight="700">以前每次推局都要纠结半小时</text>'
        '<text x="132" y="620" fill="#4B5563" font-size="32" font-family="sans-serif">让AI按语气写了 3 个得体借口，</text>'
        '<text x="132" y="685" fill="#4B5563" font-size="32" font-family="sans-serif">发过去对方秒回：好好休息！</text>'
        '<text x="92" y="1080" fill="#6B7280" font-size="28" font-family="sans-serif">Demo Card · 900×1200@2x</text>'
        '</svg>'
    )
    xhs_svg_2 = _svg_data_uri(
        '<svg xmlns="http://www.w3.org/2000/svg" width="900" height="1200" viewBox="0 0 900 1200">'
        '<rect width="900" height="1200" fill="#FFFDF7"/>'
        '<rect x="44" y="44" width="812" height="1112" rx="28" fill="#FFFFFF" stroke="#1F2937" stroke-width="5"/>'
        '<text x="92" y="150" fill="#DC2626" font-size="34" font-family="sans-serif" font-weight="800">02 · 3 个直接能抄的提问模板</text>'
        '<rect x="92" y="230" width="716" height="220" rx="20" fill="#FEF2F2" stroke="#FCA5A5" stroke-width="2"/>'
        '<text x="128" y="310" fill="#111827" font-size="34" font-family="sans-serif" font-weight="700">1. 给老同学：留出下次约咖啡的台阶</text>'
        '<text x="128" y="370" fill="#4B5563" font-size="28" font-family="sans-serif">“这周连轴转刚收工，下周我请你喝拿铁补上”</text>'
        '<rect x="92" y="490" width="716" height="220" rx="20" fill="#EFF6FF" stroke="#93C5FD" stroke-width="2"/>'
        '<text x="128" y="570" fill="#111827" font-size="34" font-family="sans-serif" font-weight="700">2. 给同事：把拒绝改成时间改约</text>'
        '<text x="128" y="630" fill="#4B5563" font-size="28" font-family="sans-serif">“今晚家里有快递急件要收，明早茶水间碰一下”</text>'
        '<text x="92" y="1080" fill="#6B7280" font-size="28" font-family="sans-serif">Demo Card 2 / 2</text>'
        '</svg>'
    )
    dy_cover_svg = _svg_data_uri(
        '<svg xmlns="http://www.w3.org/2000/svg" width="540" height="960" viewBox="0 0 540 960">'
        '<rect width="540" height="960" fill="#FAF6EE"/>'
        '<rect x="34" y="130" width="210" height="44" rx="22" fill="#DC2626"/>'
        '<text x="139" y="160" text-anchor="middle" fill="#FFFFFF" font-size="20" font-family="sans-serif" font-weight="800">AI 热点实测 · DEMO</text>'
        '<text x="36" y="270" fill="#0F172A" font-size="46" font-family="sans-serif" font-weight="900">1个话题同时做</text>'
        '<rect x="34" y="310" width="440" height="72" rx="14" fill="#FEE2E2" stroke="#DC2626" stroke-width="3"/>'
        '<text x="54" y="360" fill="#DC2626" font-size="40" font-family="sans-serif" font-weight="900">3个平台不同写法</text>'
        '<rect x="34" y="440" width="472" height="210" rx="18" fill="#FFFFFF" stroke="#111827" stroke-width="3"/>'
        '<text x="58" y="510" fill="#111827" font-size="26" font-family="sans-serif" font-weight="800">X 英文深度 · 小红书生活感 · 抖音35s短片</text>'
        '<text x="58" y="575" fill="#4B5563" font-size="22" font-family="sans-serif">报刊编辑风 · Editorial Theme</text>'
        '</svg>'
    )
    dy_prev_svg = _svg_data_uri(
        '<svg xmlns="http://www.w3.org/2000/svg" width="540" height="960" viewBox="0 0 540 960">'
        '<rect width="540" height="960" fill="#FAF6EE"/>'
        '<text x="36" y="140" fill="#DC2626" font-size="22" font-family="sans-serif" font-weight="800">BEAT 01 · 开场钩子</text>'
        '<text x="36" y="210" fill="#111827" font-size="38" font-family="sans-serif" font-weight="900">别再一套文案群发三端</text>'
        '<rect x="36" y="280" width="468" height="260" rx="18" fill="#FFFFFF" stroke="#111827" stroke-width="3"/>'
        '<text x="64" y="355" fill="#111827" font-size="26" font-family="sans-serif">同一个热点，X 要结构化短评，</text>'
        '<text x="64" y="405" fill="#111827" font-size="26" font-family="sans-serif">小红书要真人生活碎片，</text>'
        '<text x="64" y="455" fill="#111827" font-size="26" font-family="sans-serif">抖音需要两秒立住立场。</text>'
        '<rect x="36" y="760" width="468" height="72" rx="14" fill="#111827" stroke="#DC2626" stroke-width="2"/>'
        '<text x="270" y="805" text-anchor="middle" fill="#FFFFFF" font-size="24" font-family="sans-serif" font-weight="700">“你平时发内容会按平台重写吗？”</text>'
        '</svg>'
    )
    return {
        "x": {
            "draft": {
                "main_post": (
                    "Most multi-platform AI tools break because they push one generic paragraph everywhere.\n\n"
                    "What actually works: one topic routed into native formats per platform — "
                    "read-only X drafts, lifestyle Xiaohongshu cards, and 35s Remotion short video — "
                    "running on your local browser session with zero ban risk."
                ),
                "cn_note": "演示草稿：聚焦「一鱼三吃」多端原生改写与本地浏览器零封号闭环",
                "card_headline": "Zero-Ban Multi-Platform Ops",
                "eyebrow": "DESK TAPE · ARCHITECTURE",
                "badge": "Demo Draft",
                "desk_note": "Local browser + offline guardrails beat brittle automation.",
                "card_metrics": [
                    {"label": "BAN RISK", "tag": "Safety", "value": "Zero Hacks", "sub": "Local browser session"},
                    {"label": "ENGINE COST", "tag": "Routing", "value": "$0 / BYOK", "sub": "Subscription or API"},
                    {"label": "GUARDRAILS", "tag": "Offline", "value": "3 Policies", "sub": "Jargon & ban-word check"},
                    {"label": "RENDERER", "tag": "Visuals", "value": "PNG + MP4", "sub": "Chrome + Remotion"},
                ],
                "reply_targets": [
                    {"handle": "@demo_peer_dev", "url": "https://x.com/demo_peer_dev/status/100001", "note": "Local-first builder thread", "reply": "Running drafts through an offline policy gate before touching a browser saved our team hours of cleanup."}
                ],
                "status": "draft",
            },
            "drafts_md": "# Demo X Daily Draft\n\n> Read-only Radar + Draft Mode active.",
            "card_url": x_svg,
            "updated_at": 1796694000,
        },
        "xiaohongshu": {
            "draft": {
                "format_id": "life_comic",
                "title": "下班后让AI帮我想了个推掉聚会的理由",
                "body": "今晚实在累得不想出门social，随手让AI按我和朋友平时的聊天语气写了三版回复。一开始我还怕太假，结果挑了个最自然的发出去，对方秒回说好好休息下周再约。原来把AI当成生活小帮手，真的能省下好多内耗。",
                "hashtags": ["#普通人用AI", "#AI生活日常", "#下班后的松弛感"],
                "slides": [
                    "下班后不想应付无效聚会？30秒让AI写得体回复",
                    "别用太客套的书面语，越像朋友平时发微信越好",
                    "留一个下周见面的小台阶，既休息又不伤感情",
                ],
                "status": "draft",
            },
            "card_urls": [xhs_svg_1, xhs_svg_2],
            "published_today": None,
            "notes": [],
            "cooldowns": {"last_2_formats": ["community_chat", "honest_review"], "light_infographic_blocked": False, "ba_pattern_used_last_7d": False},
        },
        "douyin": {
            "episodes": [
                {
                    "id": "demo_ep01",
                    "title": "别再一套文案群发三个平台！AI 一鱼三吃实测给你看 #AI #AIGC #AI新星计划 #抖音前沿科技首发计划",
                    "voice": "zh-CN-XiaoxiaoNeural",
                    "theme": "editorial",
                    "cover": {
                        "theme": "editorial",
                        "tag": "AI 热点实测 · DEMO",
                        "title_line1": "1个话题同时做",
                        "title_line2": "3个平台不同写法",
                        "stat": "35s 实测对比",
                        "sub": "报刊编辑风 · Editorial Theme",
                        "badge": "AI 辅助生成",
                    },
                    "publish": {
                        "title": "别再一套文案群发三个平台！AI 一鱼三吃实测给你看 #AI #AIGC #AI新星计划 #抖音前沿科技首发计划",
                        "disclosure": "内容由 AI 辅助生成",
                    },
                    "beats": [
                        {"id": "01", "section": "幕 01", "accent": "crimson", "headline": "别再一套文案群发", "layout": "cards", "narration": "很多做自媒体的朋友最容易踩的坑，就是把同一段文案直接群发到所有平台，结果哪边都没流量。", "subtitle": "别再一套文案直接群发所有平台"},
                        {"id": "02", "section": "幕 02", "accent": "amber", "headline": "三端完全不同写法", "layout": "comparison", "narration": "其实同一个热点，X 需要简洁的观点卡片，小红书更吃生活化的聊天感，而抖音前两秒必须抛出对比和立场。", "subtitle": "三个平台需要三种原生表达"},
                        {"id": "03", "section": "幕 03", "accent": "cyan", "headline": "离线先过风控词库", "layout": "hero_cta", "narration": "先把黑话和敏感词在本地拦截干净，再渲染成图和短视频，你会发现哪个平台更省心？评论区聊聊。", "subtitle": "你平发内容会按平台重写吗？"},
                    ],
                    "cover_url": dy_cover_svg,
                    "preview_url": dy_prev_svg,
                    "video_url": None,
                    "receipt": None,
                }
            ]
        },
    }


def _demo_hot_topics_payload() -> dict[str, Any]:
    return {
        "fetched_at": "2026-12-08T09:05:00+08:00",
        "total_fetched": 60,
        "ai_tech_hot_topics": [
            {"rank": 1, "source": "douyin", "score": 9.8, "title": "本地 AI Agent 接管浏览器桌面操作效率翻倍", "url": "https://example.com/topic/1"},
            {"rank": 2, "source": "toutiao", "score": 9.3, "title": "普通人用 AI 做日常副业如何避开同质化黑话", "url": "https://example.com/topic/2"},
            {"rank": 3, "source": "baidu", "score": 8.9, "title": "开源大模型成本下降 80%，BYOK 工作流兴起", "url": "https://example.com/topic/3"},
        ],
        "mass_general_top_hot": [
            {"rank": 1, "source": "douyin", "score": 10.0, "title": "年底加班后如何用半小时恢复精力", "url": "https://example.com/mass/1"},
            {"rank": 2, "source": "baidu", "score": 9.4, "title": "打工人高情商沟通模板走红", "url": "https://example.com/mass/2"},
            {"rank": 3, "source": "toutiao", "score": 9.1, "title": "数码测评如何用30秒讲清核心优缺点", "url": "https://example.com/mass/3"},
        ],
    }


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
    return {
        "active": "default",
        "workspaces": [
            {"slug": "default", "name": "主力 AI 矩阵 (Default)", "description": "主账号矩阵运行时"},
            {"slug": "brand-coffee", "name": "独立咖啡品牌代运营", "description": "线下门店私域与小红书种草"},
            {"slug": "brand-saas", "name": "出海 SaaS 官方号", "description": "X 英文增长与短视频测评"},
        ],
    }


def _demo_calendar_payload(month: str | None = None, platform: str | None = None) -> dict[str, Any]:
    target_month = (month or datetime.now().strftime("%Y-%m")).strip()
    raw = [
        {"id": 101, "platform": "douyin", "external_id": "demo_ep06", "title": "本地 AI 助手真的能替我干活吗？30秒实测", "format_id": "v3_short_video", "status": "published", "published_at": f"{target_month}-03 09:00", "date_key": f"{target_month}-03", "views": 6200, "likes": 148, "comments": 32, "saves": 94, "shares": 41},
        {"id": 102, "platform": "xiaohongshu", "external_id": "demo_xhs04", "title": "下班后让 AI 帮我想了个高情商推掉聚会的理由", "format_id": "life_comic", "status": "published", "published_at": f"{target_month}-05 19:30", "date_key": f"{target_month}-05", "views": 1420, "likes": 46, "comments": 18, "saves": 39, "shares": 12},
        {"id": 103, "platform": "x", "external_id": "demo_x03", "title": "Why browser-first agent workflows beat brittle APIs", "format_id": "main_post", "status": "published", "published_at": f"{target_month}-06 22:00", "date_key": f"{target_month}-06", "views": 740, "likes": 24, "comments": 5, "saves": 17, "shares": 8},
        {"id": 104, "platform": "douyin", "external_id": "demo_ep07", "title": "别再一套文案群发三个平台！一鱼三吃实测对比", "format_id": "v3_short_video", "status": "draft", "published_at": f"{target_month}-08 09:00", "date_key": f"{target_month}-08", "views": 0, "likes": 0, "comments": 0, "saves": 0, "shares": 0},
        {"id": 105, "platform": "xiaohongshu", "external_id": "plan_demo01", "title": "普通人周末用 AI 整理一周账单的真实感受", "format_id": "honest_review", "status": "scheduled", "published_at": f"{target_month}-10 19:30", "date_key": f"{target_month}-10", "views": 0, "likes": 0, "comments": 0, "saves": 0, "shares": 0},
        {"id": 106, "platform": "x", "external_id": "plan_demo02", "title": "Offline policy guardrails before headless rendering", "format_id": "main_post", "status": "scheduled", "published_at": f"{target_month}-12 10:00", "date_key": f"{target_month}-12", "views": 0, "likes": 0, "comments": 0, "saves": 0, "shares": 0},
        {"id": 107, "platform": "douyin", "external_id": "plan_demo03", "title": "开源大模型成本再降 80%，个人创作者怎么用？", "format_id": "v3_short_video", "status": "scheduled", "published_at": f"{target_month}-15 09:00", "date_key": f"{target_month}-15", "views": 0, "likes": 0, "comments": 0, "saves": 0, "shares": 0},
    ]
    if platform and platform in ALLOWED_PLATFORMS:
        raw = [it for it in raw if it["platform"] == platform]
    return {
        "month": target_month,
        "items": raw,
        "cadence": {
            "x": "10:00 & 22:00 (Read-Only)",
            "xiaohongshu": "19:30 Daily",
            "douyin": "09:00 Daily",
        },
    }


def _demo_tasks_payload() -> list[dict[str, Any]]:
    drafts = _demo_drafts_payload()
    return [
        {
            "task_id": "demo_task_01",
            "mode": "subscription_brief",
            "topic": "1个热点同时生成三平台原生表达与合规质检",
            "angle": "强调零封号风险与生活感",
            "platforms": ["x", "xiaohongshu", "douyin"],
            "created_at": "2026-12-08T09:15:00+08:00",
            "prompt_md": "# [DEMO] 一鱼三吃 Agent Brief\n- Topic: 1个热点同时生成三平台原生表达与合规质检\n- Mode A ($0 Subscription Agent) / Mode B (BYOK API)",
            "bundle": {
                "x": drafts["x"]["draft"],
                "xiaohongshu": drafts["xiaohongshu"]["draft"],
                "douyin": {
                    "cover": drafts["douyin"]["episodes"][0]["cover"],
                    "publish": drafts["douyin"]["episodes"][0]["publish"],
                    "beats": drafts["douyin"]["episodes"][0]["beats"],
                },
            },
            "compliance": {
                "all_passed": True,
                "platforms": {
                    "x": {"passed": True, "errors": [], "warnings": []},
                    "xiaohongshu": {"passed": True, "errors": [], "warnings": []},
                    "douyin": {"passed": True, "errors": [], "warnings": []},
                },
            },
        }
    ]


def _is_chrome_ready() -> bool:
    try:
        return bool(renderer.find_chrome_binary())
    except Exception:
        return False


def _get_setup_status_payload() -> dict[str, Any]:
    if FORCE_DEMO_MODE:
        return {
            "demo_mode": True,
            "accounts_local_exists": True,
            "chrome_ready": True,
            "remotion_ready": True,
            "douyin_venv_ready": True,
            "ffprobe_ready": True,
            "notify_configured": True,
            "llm_configured": True,
            "accounts": {
                "browser_profile": "Profile 2",
                "x_handle": "@demo_ai_builder",
                "xhs_name": "AI日常观察室",
                "douyin_name": "AI实测实验室",
            },
        }

    notify = _get_notify_status_payload()
    llm = router.get_llm_status()
    notify_ready = any(v.get("configured") for v in notify.get("channels", {}).values())
    return {
        "demo_mode": False,
        "accounts_local_exists": LOCAL_CONFIG_PATH.exists(),
        "chrome_ready": _is_chrome_ready(),
        "remotion_ready": (REPO_ROOT / "platforms" / "douyin" / "video-engine" / "node_modules" / ".bin" / "remotion").exists(),
        "douyin_venv_ready": (RUNTIME_ROOT / "douyin" / ".venv" / "bin" / "python").exists(),
        "ffprobe_ready": shutil.which("ffprobe") is not None,
        "notify_configured": notify_ready,
        "llm_configured": bool(llm.get("configured")),
        "accounts": _parse_accounts_yaml(LOCAL_CONFIG_PATH),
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
        return _demo_notify_status_payload()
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
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)
        if path in ("/", "/index.html"):
            self._handle_static("index.html")
        elif path.startswith("/static/"):
            self._handle_static(path[len("/static/"):])
        elif path.startswith("/media/"):
            self._handle_media(path[len("/media/"):])
        elif path == "/health":
            self._send_json(200, {"ok": True, "version": __version__, "demo_mode": FORCE_DEMO_MODE})
        elif path == "/api/overview":
            self._send_json(200, _get_overview_payload())
        elif path == "/api/setup/status":
            self._send_json(200, _get_setup_status_payload())
        elif path == "/api/presets":
            if FORCE_DEMO_MODE:
                self._send_json(
                    200,
                    {
                        "presets": [
                            {"name": "Editorial Report", "platform": "x", "config": {"card_style": "editorial_paper"}},
                            {"name": "深夜复盘暗黑", "platform": "xiaohongshu", "config": {"format_id": "memo_dark"}},
                        ]
                    },
                )
            else:
                self._send_json(200, {"presets": workspaces.list_presets()})
        elif path == "/api/workspaces":
            self._send_json(200, _demo_workspaces_payload() if FORCE_DEMO_MODE else workspaces.list_workspaces())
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
        elif path == "/api/policies":
            self._send_json(200, {p: guardrails.load_policy(p) for p in ALLOWED_PLATFORMS})
        elif path == "/api/notify/status":
            self._send_json(200, _get_notify_status_payload())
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
        path = urlparse(self.path).path
        if FORCE_DEMO_MODE and path not in ("/api/compliance/check", "/api/compliance/autofix", "/api/studio/preview-html"):
            self._send_json(403, {"error": "Demo 演示模式已锁定本地写入；去掉 --demo 即可启动可写工作台"})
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
                    handle_override="@demo_ai_builder" if FORCE_DEMO_MODE else None,
                )
                self._send_json(
                    200,
                    {"ok": True, "platform": "x", "card_style": style_id, "width": 1200, "height": 675, "html": page_html},
                )
            elif plat == "xiaohongshu":
                fmt, slides_html = renderer.build_xhs_slides_html(draft)
                self._send_json(
                    200,
                    {"ok": True, "platform": "xiaohongshu", "format_id": fmt, "width": 900, "height": 1200, "slides_html": slides_html},
                )
            else:
                self._send_json(400, {"error": f"Preview unsupported for platform: {plat}"})
            return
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
                        job_id = f"job_{uuid.uuid4().hex[:8]}"
                        JOBS[job_id] = {"job_id": job_id, "episode_id": ep_id, "status": "running", "step": "准备任务中...", "log_tail": ""}
                        t = threading.Thread(target=_run_douyin_render_job, args=(job_id, ep_id, "zh-CN-XiaoxiaoNeural"), daemon=True)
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
                self._send_json(200, {"ok": True, **reg})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
        elif path == "/api/workspaces/delete":
            body = self._read_json_body()
            if body is None:
                self._send_json(400, {"error": "Invalid JSON body"})
                return
            try:
                reg = workspaces.delete_workspace(str(body.get("slug") or ""))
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


def run_server(host: str = "127.0.0.1", port: int = 8787, demo_mode: bool = False) -> None:
    """Start the local Web Operations Workbench server."""
    global FORCE_DEMO_MODE
    if demo_mode:
        FORCE_DEMO_MODE = True
    if not FORCE_DEMO_MODE:
        workspaces.apply_active_workspace()
        if not state_db.DEFAULT_DB_PATH.exists():
            state_db.ingest_all()
    httpd = ThreadingHTTPServer((host, port), WorkbenchHandler)
    mode_tag = " [DEMO MODE]" if FORCE_DEMO_MODE else ""
    print(f"Social Ops Workbench{mode_tag} running at http://{host}:{port}", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
