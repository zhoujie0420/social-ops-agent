"""Zero-dependency industry demo datasets for --demo / --demo-profile showcase modes."""

from __future__ import annotations

import base64
from datetime import datetime, timedelta
from typing import Any

ALLOWED_PLATFORMS = ("x", "xiaohongshu", "douyin")
ALLOWED_DEMO_PROFILES = ("default", "crossborder", "mcn")

DEMO_PROFILES_META: list[dict[str, str]] = [
    {
        "id": "default",
        "label": "通用 AI 创作者",
        "subtitle": "个人矩阵与本地浏览器防封架构",
    },
    {
        "id": "crossborder",
        "label": "跨境电商出海",
        "subtitle": "北美 DTC 独立站 + 国内种草测品矩阵",
    },
    {
        "id": "mcn",
        "label": "MCN 矩阵代运营",
        "subtitle": "多甲方客户隔离 + 达人批量产能复盘",
    },
]


def _svg_data_uri(svg: str) -> str:
    b64 = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}"


def normalize_profile(profile: str | None) -> str:
    raw = (profile or "").strip().lower()
    return raw if raw in ALLOWED_DEMO_PROFILES else "default"


def list_demo_profiles() -> list[dict[str, str]]:
    return [dict(item) for item in DEMO_PROFILES_META]


def get_demo_handle(profile: str = "default") -> str:
    prof = normalize_profile(profile)
    if prof == "crossborder":
        return "@aerobrew_global"
    if prof == "mcn":
        return "@spark_mcn_studio"
    return "@demo_ai_builder"


def get_demo_xhs_name(profile: str = "default") -> str:
    prof = normalize_profile(profile)
    if prof == "crossborder":
        return "AeroBrew 桌面咖啡角"
    if prof == "mcn":
        return "星火 MCN 选品实测"
    return "AI日常观察室"


def get_demo_presets(profile: str = "default") -> list[dict[str, Any]]:
    prof = normalize_profile(profile)
    if prof == "crossborder":
        return [
            {
                "name": "US DTC Launch Card",
                "platform": "x",
                "config": {"card_style": "clean_saas", "desk_note": "DTC Q4 Product Drop · Shopify & Amazon"},
            },
            {
                "name": "跨境选品对比评测",
                "platform": "xiaohongshu",
                "config": {"format_id": "vs_compare", "hashtags": "#跨境好物 #桌面咖啡角 #真实开箱"},
            },
        ]
    if prof == "mcn":
        return [
            {
                "name": "MCN 甲方复盘战报",
                "platform": "x",
                "config": {"card_style": "editorial_paper", "desk_note": "Monthly Client Matrix Attribution"},
            },
            {
                "name": "品牌高转化种草",
                "platform": "xiaohongshu",
                "config": {"format_id": "life_comic", "hashtags": "#品牌种草 #好物实测 #日常分享"},
            },
        ]
    return [
        {"name": "Editorial Report", "platform": "x", "config": {"card_style": "editorial_paper"}},
        {"name": "深夜复盘暗黑", "platform": "xiaohongshu", "config": {"format_id": "memo_dark"}},
    ]


def _build_trend(views_list: list[int], items_pattern: tuple[int, ...] = (1, 2)) -> dict[str, Any]:
    series = [
        {
            "date": (datetime.now() - timedelta(days=13 - i)).strftime("%Y-%m-%d"),
            "items": items_pattern[i % len(items_pattern)],
            "views": v,
            "likes": max(4, v // 32),
        }
        for i, v in enumerate(views_list)
    ]
    recent_7 = sum(p["views"] for p in series[-7:])
    prev_7 = sum(p["views"] for p in series[-14:-7])
    delta_pct = round(((recent_7 - prev_7) / prev_7) * 100.0, 1) if prev_7 > 0 else None
    return {
        "days": 14,
        "series": series,
        "recent_7d_views": recent_7,
        "prev_7d_views": prev_7,
        "delta_pct": delta_pct,
    }


def get_demo_overview(profile: str, policies: dict[str, Any], explicit_demo: bool) -> dict[str, Any]:
    prof = normalize_profile(profile)
    policy_summary = {p: {"write_mode": (policies.get(p) or {}).get("write_mode", "")} for p in ALLOWED_PLATFORMS}
    doctor_ok = {
        "state_db": True,
        "douyin_venv": True,
        "remotion": True,
        "ffprobe": True,
        "skill_md": True,
        "policies": True,
    }

    if prof == "crossborder":
        return {
            "demo_mode": True,
            "explicit_demo": explicit_demo,
            "demo_profile": "crossborder",
            "demo_profiles": list_demo_profiles(),
            "total_items": 42,
            "snapshots": {
                "x": {"platform": "x", "followers": 8640, "following": 112, "health_status": "Read-Only Clean", "captured_at": "2026-12-09T09:30:00+08:00"},
                "xiaohongshu": {"platform": "xiaohongshu", "followers": 6420, "impressions_7d": 64200, "views_7d": 14800, "health_status": "ok", "captured_at": "2026-12-09T09:30:00+08:00"},
                "douyin": {"platform": "douyin", "followers": 18900, "health_status": "ok", "captured_at": "2026-12-09T09:30:00+08:00"},
            },
            "xhs_latest": {"impressions_7d": 64200, "views_7d": 14800, "cover_ctr_7d": "23.1%", "likes_and_saves": 1840},
            "attribution": {
                "formats": [
                    {"platform": "douyin", "format_id": "v3_short_video", "item_count": 14, "avg_views": 8450.0, "max_views": 24600, "avg_likes": 290.0, "avg_comments": 48.0, "avg_saves": 215.0},
                    {"platform": "xiaohongshu", "format_id": "vs_compare", "item_count": 11, "avg_views": 3180.0, "max_views": 8900, "avg_likes": 128.0, "avg_comments": 34.0, "avg_saves": 164.0},
                    {"platform": "xiaohongshu", "format_id": "honest_review", "item_count": 7, "avg_views": 2240.0, "max_views": 5100, "avg_likes": 86.0, "avg_comments": 21.0, "avg_saves": 98.0},
                    {"platform": "x", "format_id": "main_post", "item_count": 10, "avg_views": 1890.0, "max_views": 4700, "avg_likes": 62.0, "avg_comments": 11.0, "avg_saves": 44.0},
                ],
                "active_cooldowns": {"xiaohongshu": {"last_2_formats": ["vs_compare", "honest_review"], "light_infographic_blocked": False, "ba_pattern_used_last_7d": False}},
            },
            "top_items": [
                {"platform": "douyin", "external_id": "cb_ep08", "title": "海外爆卖$199的便携意式机拆箱：国内工厂成本真相？ #跨境选品 #家居好物", "format_id": "v3_short_video", "status": "published", "published_at": "2026-12-08", "views": 24600, "likes": 812, "comments": 96, "saves": 640, "shares": 215},
                {"platform": "xiaohongshu", "external_id": "cb_xhs11", "title": "两款出海爆品咖啡机横评：租房桌面怎么选不踩坑", "format_id": "vs_compare", "status": "published", "published_at": "2026-12-07", "views": 8900, "likes": 342, "comments": 68, "saves": 495, "shares": 104},
                {"platform": "x", "external_id": "cb_x05", "title": "AeroBrew Mini Q4 Drop: 20-bar portable espresso in 480g anodized aluminum", "format_id": "main_post", "status": "published", "published_at": "2026-12-08", "views": 4700, "likes": 164, "comments": 28, "saves": 118, "shares": 49},
            ],
            "policies": policy_summary,
            "trend": {
                **_build_trend([1400, 1850, 2100, 2400, 2950, 3200, 3680, 4120, 4950, 5600, 6200, 6850, 7200, 7560], (2, 3)),
                "delta_pct": 142.5,
            },
            "doctor": doctor_ok,
        }

    if prof == "mcn":
        return {
            "demo_mode": True,
            "explicit_demo": explicit_demo,
            "demo_profile": "mcn",
            "demo_profiles": list_demo_profiles(),
            "total_items": 128,
            "snapshots": {
                "x": {"platform": "x", "followers": 12400, "following": 240, "health_status": "Read-Only Clean", "captured_at": "2026-12-09T09:30:00+08:00"},
                "xiaohongshu": {"platform": "xiaohongshu", "followers": 42800, "impressions_7d": 215000, "views_7d": 48600, "health_status": "ok", "captured_at": "2026-12-09T09:30:00+08:00"},
                "douyin": {"platform": "douyin", "followers": 96500, "health_status": "ok", "captured_at": "2026-12-09T09:30:00+08:00"},
            },
            "xhs_latest": {"impressions_7d": 215000, "views_7d": 48600, "cover_ctr_7d": "22.6%", "likes_and_saves": 6420},
            "attribution": {
                "formats": [
                    {"platform": "douyin", "format_id": "v3_short_video", "item_count": 46, "avg_views": 18200.0, "max_views": 64500, "avg_likes": 620.0, "avg_comments": 88.0, "avg_saves": 410.0},
                    {"platform": "xiaohongshu", "format_id": "life_comic", "item_count": 38, "avg_views": 5420.0, "max_views": 19400, "avg_likes": 215.0, "avg_comments": 52.0, "avg_saves": 318.0},
                    {"platform": "xiaohongshu", "format_id": "honest_review", "item_count": 24, "avg_views": 4180.0, "max_views": 12600, "avg_likes": 172.0, "avg_comments": 41.0, "avg_saves": 246.0},
                    {"platform": "x", "format_id": "main_post", "item_count": 20, "avg_views": 2640.0, "max_views": 8200, "avg_likes": 94.0, "avg_comments": 19.0, "avg_saves": 68.0},
                ],
                "active_cooldowns": {"xiaohongshu": {"last_2_formats": ["life_comic", "honest_review"], "light_infographic_blocked": False, "ba_pattern_used_last_7d": False}},
            },
            "top_items": [
                {"platform": "douyin", "external_id": "mcn_ep19", "title": "【美妆甲方复盘】为什么同样脚本换完前3秒完播翻倍？ #内容运营 #品牌代运营", "format_id": "v3_short_video", "status": "published", "published_at": "2026-12-08", "views": 64500, "likes": 2140, "comments": 284, "saves": 1520, "shares": 490},
                {"platform": "xiaohongshu", "external_id": "mcn_xhs32", "title": "代运营第30天：帮客户把护肤线收藏率拉到8.4%的封面改法", "format_id": "life_comic", "status": "published", "published_at": "2026-12-07", "views": 19400, "likes": 780, "comments": 112, "saves": 920, "shares": 168},
                {"platform": "x", "external_id": "mcn_x14", "title": "How our agency manages 12 brand voices without cross-account contamination", "format_id": "main_post", "status": "published", "published_at": "2026-12-08", "views": 8200, "likes": 295, "comments": 41, "saves": 190, "shares": 74},
            ],
            "policies": policy_summary,
            "trend": {
                **_build_trend([5200, 6100, 6450, 7200, 7900, 8400, 9100, 10200, 11800, 12900, 14100, 14900, 16200, 17400], (4, 6)),
                "delta_pct": 86.4,
            },
            "doctor": doctor_ok,
        }

    return {
        "demo_mode": True,
        "explicit_demo": explicit_demo,
        "demo_profile": "default",
        "demo_profiles": list_demo_profiles(),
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
        "policies": policy_summary,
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
        "doctor": doctor_ok,
    }


def _default_demo_drafts() -> dict[str, Any]:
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
                "card_style": "terminal_dark",
                "desk_note": "Local browser + offline guardrails beat brittle automation.",
                "card_metrics": [
                    {"label": "BAN RISK", "tag": "Safety", "value": "Zero Hacks", "sub": "Local browser session"},
                    {"label": "ENGINE COST", "tag": "Routing", "value": "$0 / BYOK", "sub": "Subscription or API"},
                    {"label": "GUARDRAILS", "tag": "Offline", "value": "3 Policies", "sub": "Jargon &amp; ban-word check"},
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
                        {"id": "03", "section": "幕 03", "accent": "cyan", "headline": "离线先过风控词库", "layout": "hero_cta", "narration": "先把黑话和敏感词在本地拦截干净，再渲染成图和短视频，你会发现哪个平台更省心？评论区聊聊。", "subtitle": "你平时发内容会按平台重写吗？"},
                    ],
                    "cover_url": dy_cover_svg,
                    "preview_url": dy_prev_svg,
                    "video_url": None,
                    "receipt": None,
                }
            ]
        },
    }


def _crossborder_demo_drafts() -> dict[str, Any]:
    x_svg = _svg_data_uri(
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="675" viewBox="0 0 1200 675">'
        '<rect width="1200" height="675" fill="#F8FAFC"/>'
        '<rect x="44" y="44" width="1112" height="587" rx="24" fill="#FFFFFF" stroke="#CBD5E1" stroke-width="2"/>'
        '<text x="86" y="116" fill="#4F46E5" font-size="24" font-family="sans-serif" font-weight="800">AEROBREW GLOBAL · DTC HARDWARE DROP</text>'
        '<text x="86" y="196" fill="#0F172A" font-size="50" font-family="sans-serif" font-weight="900">20-Bar Portable Espresso in 480g</text>'
        '<rect x="86" y="256" width="490" height="145" rx="16" fill="#EEF2FF" stroke="#C7D2FE"/>'
        '<text x="116" y="308" fill="#4338CA" font-size="22" font-family="sans-serif" font-weight="700">US SHOPIFY CONVERSION</text>'
        '<text x="116" y="366" fill="#0F172A" font-size="40" font-family="sans-serif" font-weight="900">4.6% (+1.8pt)</text>'
        '<rect x="614" y="256" width="490" height="145" rx="16" fill="#ECFDF5" stroke="#A7F3D0"/>'
        '<text x="644" y="308" fill="#047857" font-size="22" font-family="sans-serif" font-weight="700">CREATIVE ROAS</text>'
        '<text x="644" y="366" fill="#0F172A" font-size="40" font-family="sans-serif" font-weight="900">3.8x Localized</text>'
        '<text x="86" y="575" fill="#64748B" font-size="24" font-family="sans-serif">One SKU insight routed into US X launch + CN Xiaohongshu &amp; Douyin test</text>'
        '</svg>'
    )
    xhs_svg_1 = _svg_data_uri(
        '<svg xmlns="http://www.w3.org/2000/svg" width="900" height="1200" viewBox="0 0 900 1200">'
        '<rect width="900" height="1200" fill="#F8FAFC"/>'
        '<rect x="44" y="44" width="812" height="1112" rx="28" fill="#FFFFFF" stroke="#0F172A" stroke-width="5"/>'
        '<rect x="92" y="110" width="290" height="54" rx="27" fill="#DBEAFE" stroke="#2563EB" stroke-width="2"/>'
        '<text x="237" y="146" text-anchor="middle" fill="#1E40AF" font-size="25" font-family="sans-serif" font-weight="800">跨境爆品横评 · 测品</text>'
        '<text x="92" y="285" fill="#0F172A" font-size="62" font-family="sans-serif" font-weight="900">海外卖 $199 的</text>'
        '<text x="92" y="375" fill="#2563EB" font-size="62" font-family="sans-serif" font-weight="900">便携咖啡机值吗？</text>'
        '<rect x="92" y="455" width="716" height="470" rx="24" fill="#F1F5F9" stroke="#CBD5E1" stroke-width="3"/>'
        '<text x="132" y="545" fill="#0F172A" font-size="36" font-family="sans-serif" font-weight="800">实测 7 天出差 + 露营真实出品：</text>'
        '<text x="132" y="625" fill="#334155" font-size="31" font-family="sans-serif">• 铝镁机身仅 480g，冷水直萃 4 分钟出油脂</text>'
        '<text x="132" y="695" fill="#334155" font-size="31" font-family="sans-serif">• 对比旧款：温控更稳但清洗需多冲 10 秒</text>'
        '<text x="92" y="1080" fill="#64748B" font-size="28" font-family="sans-serif">AeroBrew Cross-Border Card · 1 / 2</text>'
        '</svg>'
    )
    xhs_svg_2 = _svg_data_uri(
        '<svg xmlns="http://www.w3.org/2000/svg" width="900" height="1200" viewBox="0 0 900 1200">'
        '<rect width="900" height="1200" fill="#F8FAFC"/>'
        '<rect x="44" y="44" width="812" height="1112" rx="28" fill="#FFFFFF" stroke="#0F172A" stroke-width="5"/>'
        '<text x="92" y="150" fill="#2563EB" font-size="34" font-family="sans-serif" font-weight="800">02 · 国内外用户痛点对照</text>'
        '<rect x="92" y="230" width="716" height="230" rx="20" fill="#EFF6FF" stroke="#93C5FD" stroke-width="2"/>'
        '<text x="128" y="310" fill="#0F172A" font-size="34" font-family="sans-serif" font-weight="800">北美消费者：关心车充续航 &amp; 胶囊兼容</text>'
        '<text x="128" y="375" fill="#334155" font-size="28" font-family="sans-serif">X 英文卡片主打 USB-C 满电萃取 5 杯实测参数</text>'
        '<rect x="92" y="500" width="716" height="230" rx="20" fill="#FEF2F2" stroke="#FCA5A5" stroke-width="2"/>'
        '<text x="128" y="580" fill="#0F172A" font-size="34" font-family="sans-serif" font-weight="800">国内种草人群：看重颜值、清洁和性价比</text>'
        '<text x="128" y="645" fill="#334155" font-size="28" font-family="sans-serif">小红书晒工位桌面实拍，评论区转化直接测品</text>'
        '<text x="92" y="1080" fill="#64748B" font-size="28" font-family="sans-serif">AeroBrew Cross-Border Card · 2 / 2</text>'
        '</svg>'
    )
    dy_cover_svg = _svg_data_uri(
        '<svg xmlns="http://www.w3.org/2000/svg" width="540" height="960" viewBox="0 0 540 960">'
        '<rect width="540" height="960" fill="#0F172A"/>'
        '<rect x="34" y="130" width="230" height="44" rx="22" fill="#2563EB"/>'
        '<text x="149" y="160" text-anchor="middle" fill="#FFFFFF" font-size="20" font-family="sans-serif" font-weight="800">跨境选品拆解 · DTC</text>'
        '<text x="36" y="270" fill="#F8FAFC" font-size="46" font-family="sans-serif" font-weight="900">海外卖 $199 爆品</text>'
        '<rect x="34" y="310" width="460" height="72" rx="14" fill="#1E293B" stroke="#38BDF8" stroke-width="3"/>'
        '<text x="54" y="360" fill="#38BDF8" font-size="38" font-family="sans-serif" font-weight="900">480克便携机真拆箱</text>'
        '<rect x="34" y="440" width="472" height="210" rx="18" fill="#1E293B" stroke="#475569" stroke-width="2"/>'
        '<text x="58" y="510" fill="#F8FAFC" font-size="25" font-family="sans-serif" font-weight="800">北美 X 英文首发 · 小红书测品 · 抖音短片</text>'
        '<text x="58" y="575" fill="#94A3B8" font-size="22" font-family="sans-serif">AeroBrew Mini · Cross-Border Demo</text>'
        '</svg>'
    )
    dy_prev_svg = _svg_data_uri(
        '<svg xmlns="http://www.w3.org/2000/svg" width="540" height="960" viewBox="0 0 540 960">'
        '<rect width="540" height="960" fill="#0F172A"/>'
        '<text x="36" y="140" fill="#38BDF8" font-size="22" font-family="sans-serif" font-weight="800">BEAT 01 · 跨境卖点钩子</text>'
        '<text x="36" y="210" fill="#F8FAFC" font-size="36" font-family="sans-serif" font-weight="900">为什么老外愿意买单$199？</text>'
        '<rect x="36" y="280" width="468" height="260" rx="18" fill="#1E293B" stroke="#38BDF8" stroke-width="2"/>'
        '<text x="64" y="355" fill="#E2E8F0" font-size="25" font-family="sans-serif">出海不能只翻译中文详情页，</text>'
        '<text x="64" y="405" fill="#E2E8F0" font-size="25" font-family="sans-serif">X 要讲清露营与通勤刚需参数，</text>'
        '<text x="64" y="455" fill="#E2E8F0" font-size="25" font-family="sans-serif">国内短视频先看 3 秒出油脂特写。</text>'
        '<rect x="36" y="760" width="468" height="72" rx="14" fill="#2563EB"/>'
        '<text x="270" y="805" text-anchor="middle" fill="#FFFFFF" font-size="24" font-family="sans-serif" font-weight="700">“这个配置你觉得值不值？”</text>'
        '</svg>'
    )
    return {
        "x": {
            "draft": {
                "main_post": (
                    "Shipping hardware globally means adapting the hook, not just translating copy.\n\n"
                    "With AeroBrew Mini (480g, 20-bar USB-C extraction), our US audience cares about camp runtime, "
                    "while domestic buyers want cleanup speed. One product brief routed cleanly across X, "
                    "Xiaohongshu, and Douyin without triggering spam flags."
                ),
                "cn_note": "跨境 DTC 演示：同一 SKU 的海外 X 英文专业卖点 vs 国内测品笔记同步产出",
                "card_headline": "20-Bar Portable Espresso in 480g",
                "eyebrow": "AEROBREW GLOBAL · DTC LAUNCH",
                "badge": "Q4 Launch",
                "card_style": "clean_saas",
                "desk_note": "Localized product framing beat raw translation by +1.8pt CVR.",
                "card_metrics": [
                    {"label": "SHOPIFY CVR", "tag": "US Store", "value": "4.6%", "sub": "+1.8pt vs translated copy"},
                    {"label": "AD ROAS", "tag": "Creative", "value": "3.8x", "sub": "Native multi-angle hooks"},
                    {"label": "EXTRACTION", "tag": "Hardware", "value": "20 Bar", "sub": "480g CNC body · USB-C"},
                    {"label": "MARKETS", "tag": "Routing", "value": "US + CN", "sub": "X + Xiaohongshu + Douyin"},
                ],
                "reply_targets": [
                    {"handle": "@demo_dtc_founder", "url": "https://x.com/demo_dtc_founder/status/200001", "note": "Shopify hardware launch thread", "reply": "Separating US utility specs on X from lifestyle comparisons on CN channels lifted our creative win-rate right away."}
                ],
                "status": "draft",
            },
            "drafts_md": "# AeroBrew Global X Draft\n\n> Cross-border DTC Q4 campaign ready.",
            "card_url": x_svg,
            "updated_at": 1796780000,
        },
        "xiaohongshu": {
            "draft": {
                "format_id": "vs_compare",
                "title": "海外卖爆的便携咖啡机拆箱值不值",
                "body": "后台一直有朋友问这台在欧美卖爆的便携意式机好不好用。我连续带出门露营加办公桌实测了一周，最惊喜的是只有一瓶矿泉水重，冷热双萃都能出厚油脂；不过每次压完粉槽冲洗要比胶囊机多花十几秒。如果你经常出差又喝不惯速溶，这台真的很省心。",
                "hashtags": ["#跨境好物", "#桌面咖啡角", "#真实开箱"],
                "slides": [
                    "海外卖$199的便携咖啡机，国内实测值不值？",
                    "480g冷热双萃对比：出油脂稳，但清洗需10秒",
                    "出差党与露营党闭眼入 vs 纯家用建议选台式",
                ],
                "status": "draft",
            },
            "card_urls": [xhs_svg_1, xhs_svg_2],
            "published_today": None,
            "notes": [],
            "cooldowns": {"last_2_formats": ["vs_compare", "honest_review"], "light_infographic_blocked": False, "ba_pattern_used_last_7d": False},
        },
        "douyin": {
            "episodes": [
                {
                    "id": "demo_cb_ep01",
                    "title": "海外卖爆的480克便携咖啡机真实拆箱！值不值得冲？ #跨境选品 #好物测评 #AI新星计划 #抖音前沿科技首发计划",
                    "voice": "zh-CN-XiaoxiaoNeural",
                    "theme": "cinema",
                    "cover": {
                        "theme": "cinema",
                        "tag": "跨境选品拆解 · DTC",
                        "title_line1": "海外卖 $199 爆品",
                        "title_line2": "480克便携机真拆箱",
                        "stat": "Shopify 转化 4.6%",
                        "sub": "跨境品牌内容中台 Demo",
                        "badge": "实测内容",
                    },
                    "publish": {
                        "title": "海外卖爆的480克便携咖啡机真实拆箱！值不值得冲？ #跨境选品 #好物测评 #AI新星计划 #抖音前沿科技首发计划",
                        "disclosure": "内容由 AI 辅助生成",
                    },
                    "beats": [
                        {"id": "01", "section": "幕 01", "accent": "cyan", "headline": "海外卖$199的秘密", "layout": "cards", "narration": "很多出海卖家把国内详情页直接机翻发到海外，结果转化惨淡。这台便携咖啡机做对了一件事：按地区重做卖点。", "subtitle": "好产品出海也要按地区重写卖点"},
                        {"id": "02", "section": "幕 02", "accent": "amber", "headline": "一鱼三吃多语种产出", "layout": "comparison", "narration": "英文在海外社媒讲清楚四百八十克和车充续航参数，小红书和抖音用实拍对比和出油脂特写快速测品。", "subtitle": "X 英文参数 · 小红书与抖音生活实拍"},
                        {"id": "03", "section": "幕 03", "accent": "crimson", "headline": "合规先检再发不封号", "layout": "hero_cta", "narration": "发出去之前先在本地过一遍夸张词和跨端引流拦截，再交给运营发号。如果是你推这款品会主打哪个场景？", "subtitle": "这款便携咖啡机你最看重哪一点？"},
                    ],
                    "cover_url": dy_cover_svg,
                    "preview_url": dy_prev_svg,
                    "video_url": None,
                    "receipt": None,
                }
            ]
        },
    }


def _mcn_demo_drafts() -> dict[str, Any]:
    x_svg = _svg_data_uri(
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="675" viewBox="0 0 1200 675">'
        '<rect width="1200" height="675" fill="#FAF6EE"/>'
        '<rect x="44" y="44" width="1112" height="587" rx="18" fill="#FFFFFF" stroke="#111827" stroke-width="3"/>'
        '<text x="86" y="116" fill="#DC2626" font-size="24" font-family="sans-serif" font-weight="800">SPARK MCN · MONTHLY CLIENT OPS REPORT</text>'
        '<text x="86" y="196" fill="#111827" font-size="48" font-family="sans-serif" font-weight="900">12 Brand Workspaces, Zero Cross-Leaks</text>'
        '<rect x="86" y="256" width="490" height="145" rx="14" fill="#FEF2F2" stroke="#FCA5A5" stroke-width="2"/>'
        '<text x="116" y="308" fill="#991B1B" font-size="22" font-family="sans-serif" font-weight="800">7D MATRIX VIEWS</text>'
        '<text x="116" y="366" fill="#111827" font-size="40" font-family="sans-serif" font-weight="900">215K (+86.4%)</text>'
        '<rect x="614" y="256" width="490" height="145" rx="14" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="2"/>'
        '<text x="644" y="308" fill="#334155" font-size="22" font-family="sans-serif" font-weight="800">DELIVERY EFFICIENCY</text>'
        '<text x="644" y="366" fill="#111827" font-size="40" font-family="sans-serif" font-weight="900">3.2x Output / FTE</text>'
        '<text x="86" y="575" fill="#475569" font-size="24" font-family="sans-serif">Isolated SQLite + Client ZIP Backup + Feishu Approval Cards</text>'
        '</svg>'
    )
    xhs_svg_1 = _svg_data_uri(
        '<svg xmlns="http://www.w3.org/2000/svg" width="900" height="1200" viewBox="0 0 900 1200">'
        '<rect width="900" height="1200" fill="#FFFBF5"/>'
        '<rect x="44" y="44" width="812" height="1112" rx="28" fill="#FFFFFF" stroke="#18181B" stroke-width="5"/>'
        '<rect x="92" y="110" width="280" height="54" rx="27" fill="#FEE2E2" stroke="#DC2626" stroke-width="2"/>'
        '<text x="232" y="146" text-anchor="middle" fill="#991B1B" font-size="25" font-family="sans-serif" font-weight="800">MCN 客户复盘 · 案例</text>'
        '<text x="92" y="285" fill="#111827" font-size="62" font-family="sans-serif" font-weight="900">护肤客户代运营</text>'
        '<text x="92" y="375" fill="#DC2626" font-size="62" font-family="sans-serif" font-weight="900">收藏率拉到 8.4%</text>'
        '<rect x="92" y="455" width="716" height="470" rx="24" fill="#F9FAFB" stroke="#E5E7EB" stroke-width="3"/>'
        '<text x="132" y="545" fill="#111827" font-size="35" font-family="sans-serif" font-weight="800">不改预算，只用工作台做了两件事：</text>'
        '<text x="132" y="625" fill="#374151" font-size="31" font-family="sans-serif">1. 用版式冷却机制错开同质化测评封面</text>'
        '<text x="132" y="695" fill="#374151" font-size="31" font-family="sans-serif">2. 所有脚本先过违禁词库再进飞书审批</text>'
        '<text x="92" y="1080" fill="#6B7280" font-size="28" font-family="sans-serif">Spark MCN Case · 1 / 2</text>'
        '</svg>'
    )
    xhs_svg_2 = _svg_data_uri(
        '<svg xmlns="http://www.w3.org/2000/svg" width="900" height="1200" viewBox="0 0 900 1200">'
        '<rect width="900" height="1200" fill="#FFFBF5"/>'
        '<rect x="44" y="44" width="812" height="1112" rx="28" fill="#FFFFFF" stroke="#18181B" stroke-width="5"/>'
        '<text x="92" y="150" fill="#DC2626" font-size="34" font-family="sans-serif" font-weight="800">02 · 给甲方交账不再熬夜做表</text>'
        '<rect x="92" y="230" width="716" height="230" rx="20" fill="#FEF2F2" stroke="#FCA5A5" stroke-width="2"/>'
        '<text x="128" y="310" fill="#111827" font-size="34" font-family="sans-serif" font-weight="800">每个甲方独立工作区，数据零串号</text>'
        '<text x="128" y="375" fill="#4B5563" font-size="28" font-family="sans-serif">美妆、咖啡、数码客户切换即看各自草稿与排期</text>'
        '<rect x="92" y="500" width="716" height="230" rx="20" fill="#ECFDF5" stroke="#6EE7B7" stroke-width="2"/>'
        '<text x="128" y="580" fill="#111827" font-size="34" font-family="sans-serif" font-weight="800">月底 1 秒导出月度 Markdown / CSV 周报</text>'
        '<text x="128" y="645" fill="#4B5563" font-size="28" font-family="sans-serif">自动汇总各版式平均曝光、点赞与收藏归因</text>'
        '<text x="92" y="1080" fill="#6B7280" font-size="28" font-family="sans-serif">Spark MCN Case · 2 / 2</text>'
        '</svg>'
    )
    dy_cover_svg = _svg_data_uri(
        '<svg xmlns="http://www.w3.org/2000/svg" width="540" height="960" viewBox="0 0 540 960">'
        '<rect width="540" height="960" fill="#FAF6EE"/>'
        '<rect x="34" y="130" width="230" height="44" rx="22" fill="#DC2626"/>'
        '<text x="149" y="160" text-anchor="middle" fill="#FFFFFF" font-size="20" font-family="sans-serif" font-weight="800">MCN 团队复盘 · DEMO</text>'
        '<text x="36" y="270" fill="#111827" font-size="44" font-family="sans-serif" font-weight="900">1个运营管12个号</text>'
        '<rect x="34" y="310" width="460" height="72" rx="14" fill="#FEE2E2" stroke="#DC2626" stroke-width="3"/>'
        '<text x="54" y="360" fill="#DC2626" font-size="38" font-family="sans-serif" font-weight="900">产能翻3倍不违规</text>'
        '<rect x="34" y="440" width="472" height="210" rx="18" fill="#FFFFFF" stroke="#111827" stroke-width="3"/>'
        '<text x="58" y="510" fill="#111827" font-size="25" font-family="sans-serif" font-weight="800">工作区隔离 · 飞书审稿 · 一键甲方月报</text>'
        '<text x="58" y="575" fill="#4B5563" font-size="22" font-family="sans-serif">Spark MCN Agency Edition</text>'
        '</svg>'
    )
    dy_prev_svg = _svg_data_uri(
        '<svg xmlns="http://www.w3.org/2000/svg" width="540" height="960" viewBox="0 0 540 960">'
        '<rect width="540" height="960" fill="#FAF6EE"/>'
        '<text x="36" y="140" fill="#DC2626" font-size="22" font-family="sans-serif" font-weight="800">BEAT 01 · MCN 痛点开场</text>'
        '<text x="36" y="210" fill="#111827" font-size="36" font-family="sans-serif" font-weight="900">新人容易写错甲方违禁词</text>'
        '<rect x="36" y="280" width="468" height="260" rx="18" fill="#FFFFFF" stroke="#111827" stroke-width="3"/>'
        '<text x="64" y="355" fill="#111827" font-size="25" font-family="sans-serif">代运营团队最怕两件事：</text>'
        '<text x="64" y="405" fill="#111827" font-size="25" font-family="sans-serif">文案发错品牌或踩平台限流词，</text>'
        '<text x="64" y="455" fill="#111827" font-size="25" font-family="sans-serif">还有月底人工统计十几个账号周报。</text>'
        '<rect x="36" y="760" width="468" height="72" rx="14" fill="#111827" stroke="#DC2626" stroke-width="2"/>'
        '<text x="270" y="805" text-anchor="middle" fill="#FFFFFF" font-size="24" font-family="sans-serif" font-weight="700">“你们团队现在怎么交甲方复盘？”</text>'
        '</svg>'
    )
    return {
        "x": {
            "draft": {
                "main_post": (
                    "Agencies rarely fail on creativity — they burn out on client-switching errors and manual reporting.\n\n"
                    "With isolated client workspaces, pre-publish compliance checks, and 1-click CSV/Markdown reporting, "
                    "a lean 3-person squad ships 3x more localized assets with clean audit trails."
                ),
                "cn_note": "MCN 代运营演示：多品牌工作区物理隔离 + 飞书审稿 + 甲方月底一键交付报表",
                "card_headline": "12 Brand Workspaces, Zero Cross-Leaks",
                "eyebrow": "SPARK MCN · OPS BENCHMARK",
                "badge": "Agency Ops",
                "card_style": "editorial_paper",
                "desk_note": "Workspaces + Guardrails + Monthly Client Exports.",
                "card_metrics": [
                    {"label": "7D MATRIX VIEWS", "tag": "All Clients", "value": "215K", "sub": "+86.4% vs previous week"},
                    {"label": "TEAM OUTPUT", "tag": "Leverage", "value": "3.2x / FTE", "sub": "Automated cards &amp; video"},
                    {"label": "SAVES RATE", "tag": "XHS Avg", "value": "8.4%", "sub": "Format cooldown protected"},
                    {"label": "CLIENT REPORTS", "tag": "1-Click", "value": "MD + CSV", "sub": "Monthly scoped export"},
                ],
                "reply_targets": [
                    {"handle": "@demo_agency_lead", "url": "https://x.com/demo_agency_lead/status/300001", "note": "Creative ops workflow discussion", "reply": "Isolating each brand's drafts, presets, and attribution DB stopped copy mixups completely."}
                ],
                "status": "draft",
            },
            "drafts_md": "# Spark MCN Agency Draft\n\n> Client isolation + monthly reporting ready.",
            "card_url": x_svg,
            "updated_at": 1796860000,
        },
        "xiaohongshu": {
            "draft": {
                "format_id": "honest_review",
                "title": "接手护肤品牌第30天：怎么把收藏率拉高",
                "body": "上个月接手这个护肤客户时，账号笔记连续一周播放卡在五百。我们没有加投流预算，只是在工作台里把连续重复的硬广模板做了冷却切换，把干巴巴的成分清单改成下班护肤真实日记，再把所有极限词在本地过滤干净。第三周单篇收藏率直接爬到了百分之八点四。",
                "hashtags": ["#品牌种草", "#好物实测", "#日常分享"],
                "slides": [
                    "代运营第30天：没加预算，收藏率怎么拉到8.4%？",
                    "避开连续同版式限流：图文轮盘与生活日记错峰",
                    "上线前本地过一遍敏感词，月底一键导出甲方战报",
                ],
                "status": "draft",
            },
            "card_urls": [xhs_svg_1, xhs_svg_2],
            "published_today": None,
            "notes": [],
            "cooldowns": {"last_2_formats": ["life_comic", "honest_review"], "light_infographic_blocked": False, "ba_pattern_used_last_7d": False},
        },
        "douyin": {
            "episodes": [
                {
                    "id": "demo_mcn_ep01",
                    "title": "1个运营同时管12个品牌账号怎么做不翻车？MCN工作流拆解 #内容运营 #品牌代运营 #AI新星计划 #抖音前沿科技首发计划",
                    "voice": "zh-CN-XiaoxiaoNeural",
                    "theme": "editorial",
                    "cover": {
                        "theme": "editorial",
                        "tag": "MCN 团队复盘 · DEMO",
                        "title_line1": "1个运营管12个号",
                        "title_line2": "产能翻3倍不违规",
                        "stat": "7天矩阵 21.5万曝光",
                        "sub": "多甲方隔离 · 一键月度汇报",
                        "badge": "机构版演示",
                    },
                    "publish": {
                        "title": "1个运营同时管12个品牌账号怎么做不翻车？MCN工作流拆解 #内容运营 #品牌代运营 #AI新星计划 #抖音前沿科技首发计划",
                        "disclosure": "内容由 AI 辅助生成",
                    },
                    "beats": [
                        {"id": "01", "section": "幕 01", "accent": "crimson", "headline": "最怕串号和违禁词", "layout": "cards", "narration": "很多MCN团队新人一多就容易出两个事故：一是甲方素材串号，二是脚本踩到平台黑话限流。", "subtitle": "多品牌运营最怕串号和限流"},
                        {"id": "02", "section": "幕 02", "accent": "amber", "headline": "一客一工作区物理隔离", "layout": "comparison", "narration": "现在给每个客户建独立工作区，模板预设、合规规则和排期日历完全分开，批量出图和配音短视频三分钟备齐。", "subtitle": "客户隔离 · 模板固定 · 自动出片"},
                        {"id": "03", "section": "幕 03", "accent": "cyan", "headline": "飞书审批加月报交付", "layout": "hero_cta", "narration": "成片直接推飞书让客户点确认，月底按月筛选导出一份对比周报交给甲方，你们团队现在怎么出月报？", "subtitle": "你们团队现在怎么交甲方复盘？"},
                    ],
                    "cover_url": dy_cover_svg,
                    "preview_url": dy_prev_svg,
                    "video_url": None,
                    "receipt": None,
                }
            ]
        },
    }


def get_demo_drafts(profile: str = "default") -> dict[str, Any]:
    prof = normalize_profile(profile)
    if prof == "crossborder":
        return _crossborder_demo_drafts()
    if prof == "mcn":
        return _mcn_demo_drafts()
    return _default_demo_drafts()


def get_demo_hot_topics(profile: str = "default") -> dict[str, Any]:
    prof = normalize_profile(profile)
    if prof == "crossborder":
        return {
            "fetched_at": "2026-12-09T09:05:00+08:00",
            "total_fetched": 48,
            "ai_tech_hot_topics": [
                {"rank": 1, "source": "x", "score": 9.8, "title": "北美 Q4 独立站高转化短测评卡片：参数对比替代纯文案", "url": "https://example.com/cb/1"},
                {"rank": 2, "source": "douyin", "score": 9.4, "title": "便携咖啡机与桌面 3C 出海：欧美露营与车载场景热议", "url": "https://example.com/cb/2"},
                {"rank": 3, "source": "toutiao", "score": 8.9, "title": "跨境品牌内容合规避坑：避开医疗功效词与绝对化宣称", "url": "https://example.com/cb/3"},
            ],
            "mass_general_top_hot": [
                {"rank": 1, "source": "douyin", "score": 9.9, "title": "打工人桌面好物真实开箱：480g 便携装备走红", "url": "https://example.com/cb/mass/1"},
                {"rank": 2, "source": "baidu", "score": 9.2, "title": "年末礼赠季高颜值小家电选购指南", "url": "https://example.com/cb/mass/2"},
                {"rank": 3, "source": "toutiao", "score": 8.8, "title": "家用与差旅产品横评怎么拍前 3 秒留存最高", "url": "https://example.com/cb/mass/3"},
            ],
        }
    if prof == "mcn":
        return {
            "fetched_at": "2026-12-09T09:05:00+08:00",
            "total_fetched": 72,
            "ai_tech_hot_topics": [
                {"rank": 1, "source": "douyin", "score": 9.9, "title": "Q4 美妆个护种草趋势：成分真实日记完播率反超硬广测评", "url": "https://example.com/mcn/1"},
                {"rank": 2, "source": "toutiao", "score": 9.5, "title": "MCN 人效提升路径：脚本预审 + 自动化图文渲染减半返工", "url": "https://example.com/mcn/2"},
                {"rank": 3, "source": "baidu", "score": 9.0, "title": "品牌代运营月度复盘指标升级：从曝光转向收藏与自然流占比", "url": "https://example.com/mcn/3"},
            ],
            "mass_general_top_hot": [
                {"rank": 1, "source": "douyin", "score": 10.0, "title": "换季护肤精简步骤实测对比", "url": "https://example.com/mcn/mass/1"},
                {"rank": 2, "source": "baidu", "score": 9.3, "title": "新消费品牌联名礼盒开箱热度攀升", "url": "https://example.com/mcn/mass/2"},
                {"rank": 3, "source": "toutiao", "score": 9.1, "title": "城市独立咖啡店打卡与居家特调教程", "url": "https://example.com/mcn/mass/3"},
            ],
        }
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


def get_demo_workspaces(profile: str = "default") -> dict[str, Any]:
    prof = normalize_profile(profile)
    if prof == "crossborder":
        return {
            "active": "dtc-us-flagship",
            "workspaces": [
                {"slug": "dtc-us-flagship", "name": "AeroBrew 北美独立站旗舰店", "description": "US Shopify 主站 + X 英文增长 + 测品回流"},
                {"slug": "dtc-eu-audio", "name": "NovaAudio 欧洲 3C 出海线", "description": "桌面声学产品海外测评与开箱脚本"},
                {"slug": "dtc-cn-testing", "name": "国内小红书/抖音快速测品池", "description": "低成本国内种草测图后反哺海外投放"},
            ],
        }
    if prof == "mcn":
        return {
            "active": "mcn-hq",
            "workspaces": [
                {"slug": "mcn-hq", "name": "星火 MCN 总控中心 (HQ)", "description": "机构标准模板库与月度战报汇总"},
                {"slug": "client-skincare", "name": "甲方A · 植萃护肤品牌线", "description": "成分种草与高收藏率封面矩阵"},
                {"slug": "client-coffee", "name": "甲方B · 精品挂耳咖啡品牌", "description": "办公桌面日常短视频 + 小红书打卡"},
                {"slug": "talent-tech-01", "name": "孵化达人 · 3C 数码测评号", "description": "硬核开箱口播 + X 海外资讯同步"},
            ],
        }
    return {
        "active": "default",
        "workspaces": [
            {"slug": "default", "name": "主力 AI 矩阵 (Default)", "description": "主账号矩阵运行时"},
            {"slug": "brand-coffee", "name": "独立咖啡品牌代运营", "description": "线下门店私域与小红书种草"},
            {"slug": "brand-saas", "name": "出海 SaaS 官方号", "description": "X 英文增长与短视频测评"},
        ],
    }


def get_demo_calendar(profile: str = "default", month: str | None = None, platform: str | None = None) -> dict[str, Any]:
    prof = normalize_profile(profile)
    target_month = (month or datetime.now().strftime("%Y-%m")).strip()

    if prof == "crossborder":
        raw = [
            {"id": 201, "platform": "douyin", "external_id": "cb_ep08", "title": "海外爆卖$199的便携意式机拆箱：国内工厂成本真相？", "format_id": "v3_short_video", "status": "published", "published_at": f"{target_month}-02 09:00", "date_key": f"{target_month}-02", "views": 24600, "likes": 812, "comments": 96, "saves": 640, "shares": 215},
            {"id": 202, "platform": "xiaohongshu", "external_id": "cb_xhs11", "title": "两款出海爆品咖啡机横评：租房桌面怎么选不踩坑", "format_id": "vs_compare", "status": "published", "published_at": f"{target_month}-04 19:30", "date_key": f"{target_month}-04", "views": 8900, "likes": 342, "comments": 68, "saves": 495, "shares": 104},
            {"id": 203, "platform": "x", "external_id": "cb_x05", "title": "AeroBrew Mini Q4 Drop: 20-bar portable espresso in 480g", "format_id": "main_post", "status": "published", "published_at": f"{target_month}-05 22:00", "date_key": f"{target_month}-05", "views": 4700, "likes": 164, "comments": 28, "saves": 118, "shares": 49},
            {"id": 204, "platform": "douyin", "external_id": "cb_ep09", "title": "圣诞礼赠季桌面好物盘点：欧美用户最买单的三点设计", "format_id": "v3_short_video", "status": "draft", "published_at": f"{target_month}-08 09:00", "date_key": f"{target_month}-08", "views": 0, "likes": 0, "comments": 0, "saves": 0, "shares": 0},
            {"id": 205, "platform": "xiaohongshu", "external_id": "cb_plan01", "title": "出海新品欧洲插头版本居家实拍测图", "format_id": "honest_review", "status": "scheduled", "published_at": f"{target_month}-11 19:30", "date_key": f"{target_month}-11", "views": 0, "likes": 0, "comments": 0, "saves": 0, "shares": 0},
            {"id": 206, "platform": "x", "external_id": "cb_plan02", "title": "Why USB-C camp runtime beat wattage claims in our Q4 ad test", "format_id": "main_post", "status": "scheduled", "published_at": f"{target_month}-14 10:00", "date_key": f"{target_month}-14", "views": 0, "likes": 0, "comments": 0, "saves": 0, "shares": 0},
            {"id": 207, "platform": "douyin", "external_id": "cb_plan03", "title": "海外售后退货率降到 1.2% 的开箱说明书改法", "format_id": "v3_short_video", "status": "scheduled", "published_at": f"{target_month}-17 09:00", "date_key": f"{target_month}-17", "views": 0, "likes": 0, "comments": 0, "saves": 0, "shares": 0},
        ]
    elif prof == "mcn":
        raw = [
            {"id": 301, "platform": "douyin", "external_id": "mcn_ep19", "title": "【甲方A·护肤】为什么同样脚本换完前3秒完播翻倍？", "format_id": "v3_short_video", "status": "published", "published_at": f"{target_month}-01 09:00", "date_key": f"{target_month}-01", "views": 64500, "likes": 2140, "comments": 284, "saves": 1520, "shares": 490},
            {"id": 302, "platform": "xiaohongshu", "external_id": "mcn_xhs32", "title": "【甲方A·护肤】代运营第30天收藏率8.4%的封面改法", "format_id": "life_comic", "status": "published", "published_at": f"{target_month}-04 19:30", "date_key": f"{target_month}-04", "views": 19400, "likes": 780, "comments": 112, "saves": 920, "shares": 168},
            {"id": 303, "platform": "x", "external_id": "mcn_x14", "title": "How our agency manages 12 brand voices without contamination", "format_id": "main_post", "status": "published", "published_at": f"{target_month}-06 22:00", "date_key": f"{target_month}-06", "views": 8200, "likes": 295, "comments": 41, "saves": 190, "shares": 74},
            {"id": 304, "platform": "douyin", "external_id": "mcn_ep20", "title": "【甲方B·咖啡】早八工位 15 秒冷萃实拍脚本", "format_id": "v3_short_video", "status": "draft", "published_at": f"{target_month}-09 09:00", "date_key": f"{target_month}-09", "views": 0, "likes": 0, "comments": 0, "saves": 0, "shares": 0},
            {"id": 305, "platform": "xiaohongshu", "external_id": "mcn_plan01", "title": "【甲方B·咖啡】打工人一周冰美式不踩雷打卡清单", "format_id": "honest_review", "status": "scheduled", "published_at": f"{target_month}-12 19:30", "date_key": f"{target_month}-12", "views": 0, "likes": 0, "comments": 0, "saves": 0, "shares": 0},
            {"id": 306, "platform": "x", "external_id": "mcn_plan02", "title": "Pre-publish guardrail gates cut agency compliance rework by 70%", "format_id": "main_post", "status": "scheduled", "published_at": f"{target_month}-15 10:00", "date_key": f"{target_month}-15", "views": 0, "likes": 0, "comments": 0, "saves": 0, "shares": 0},
            {"id": 307, "platform": "douyin", "external_id": "mcn_plan03", "title": "【孵化达人·3C】年末桌面升级 3 件百元实测", "format_id": "v3_short_video", "status": "scheduled", "published_at": f"{target_month}-18 09:00", "date_key": f"{target_month}-18", "views": 0, "likes": 0, "comments": 0, "saves": 0, "shares": 0},
        ]
    else:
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


def get_demo_tasks(profile: str = "default") -> list[dict[str, Any]]:
    prof = normalize_profile(profile)
    drafts = get_demo_drafts(prof)
    meta = {
        "default": {
            "task_id": "demo_task_01",
            "topic": "1个热点同时生成三平台原生表达与合规质检",
            "angle": "强调零封号风险与生活感",
        },
        "crossborder": {
            "task_id": "demo_task_cb_01",
            "topic": "AeroBrew Mini 便携咖啡机：北美独立站首发 + 国内种草测品",
            "angle": "X 突出 480g/USB-C 户外参数，小红书做性价比对比，抖音做35s拆箱",
        },
        "mcn": {
            "task_id": "demo_task_mcn_01",
            "topic": "【甲方A护肤客户】成分种草内容改版与收藏率提升复盘",
            "angle": "工作区隔离不串号 + 合规预检免返工 + 一键导出客户月报",
        },
    }[prof]
    return [
        {
            "task_id": meta["task_id"],
            "mode": "subscription_brief",
            "topic": meta["topic"],
            "angle": meta["angle"],
            "platforms": ["x", "xiaohongshu", "douyin"],
            "created_at": "2026-12-09T09:15:00+08:00",
            "prompt_md": f"# [DEMO · {prof}] 一鱼三吃 Agent Brief\n- Topic: {meta['topic']}\n- Angle: {meta['angle']}\n- Mode A ($0 Subscription Agent) / Mode B (BYOK API)",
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


def get_demo_notify_history(profile: str = "default") -> list[dict[str, Any]]:
    prof = normalize_profile(profile)
    if prof == "crossborder":
        return [
            {"id": 3, "sent_at": "2026-12-09T10:15:00+08:00", "channel": "feishu#1", "title": "[AeroBrew] Q4 便携咖啡机三端包待审", "status": "ok", "http_status": 200, "dry_run": False, "detail": "HTTP 200"},
            {"id": 2, "sent_at": "2026-12-08T19:40:00+08:00", "channel": "wework#1", "title": "[AeroBrew] 小红书测品对比卡片渲染完成", "status": "ok", "http_status": 200, "dry_run": False, "detail": "HTTP 200"},
            {"id": 1, "sent_at": "2026-12-08T11:00:00+08:00", "channel": "feishu#1", "title": "[Demo] 跨境工作区干跑预览测试", "status": "dry_run", "http_status": None, "dry_run": True, "detail": "dry-run preview"},
        ]
    if prof == "mcn":
        return [
            {"id": 3, "sent_at": "2026-12-09T11:20:00+08:00", "channel": "feishu#1", "title": "[甲方A·护肤] 本周 3 篇高收藏方案请确认", "status": "ok", "http_status": 200, "dry_run": False, "detail": "HTTP 200"},
            {"id": 2, "sent_at": "2026-12-08T18:10:00+08:00", "channel": "wework#1", "title": "[星火 MCN] 12 月第 1 周甲方归因战报已生成", "status": "ok", "http_status": 200, "dry_run": False, "detail": "HTTP 200"},
            {"id": 1, "sent_at": "2026-12-08T09:30:00+08:00", "channel": "feishu#1", "title": "[甲方B·咖啡] 早八短视频分镜干跑校验", "status": "dry_run", "http_status": None, "dry_run": True, "detail": "dry-run preview"},
        ]
    return [
        {"id": 3, "sent_at": "2026-12-09T09:30:00+08:00", "channel": "feishu#1", "title": "[social-ops-agent] 一鱼三吃三端成品已就绪", "status": "ok", "http_status": 200, "dry_run": False, "detail": "HTTP 200"},
        {"id": 2, "sent_at": "2026-12-08T21:15:00+08:00", "channel": "feishu#1", "title": "[social-ops-agent] 每日 X 草稿 + 小红书封面图已生成", "status": "ok", "http_status": 200, "dry_run": False, "detail": "HTTP 200"},
        {"id": 1, "sent_at": "2026-12-08T10:00:00+08:00", "channel": "feishu#1", "title": "[social-ops-agent] 工作台干跑测试推送", "status": "dry_run", "http_status": None, "dry_run": True, "detail": "dry-run preview"},
    ]


def get_demo_draft_history(profile: str = "default", platform: str = "x") -> list[dict[str, Any]]:
    prof = normalize_profile(profile)
    plat = (platform or "x").strip().lower()
    if plat == "x":
        if prof == "crossborder":
            return [
                {"version_id": "rev_20261209_091500_demo01", "saved_at": "2026-12-09T09:15:00+08:00", "label": "AeroBrew Mini Q4 Launch Spec", "style": "clean_saas", "status": "draft"},
                {"version_id": "rev_20261208_214000_demo02", "saved_at": "2026-12-08T21:40:00+08:00", "label": "DTC Coffee Gear Unit Economics", "style": "terminal_dark", "status": "published"},
            ]
        return [
            {"version_id": "rev_20261209_100500_demo01", "saved_at": "2026-12-09T10:05:00+08:00", "label": "Local Browser Workflows vs API Risk", "style": "terminal_dark", "status": "draft"},
            {"version_id": "rev_20261208_221000_demo02", "saved_at": "2026-12-08T22:10:00+08:00", "label": "Macro Tape & Desk Liquidity Watch", "style": "editorial_paper", "status": "published"},
        ]
    if prof == "mcn":
        return [
            {"version_id": "rev_20261209_113000_demo01", "saved_at": "2026-12-09T11:30:00+08:00", "label": "早八实测｜三款平价防晒不搓泥对比", "style": "vs_compare", "status": "draft"},
            {"version_id": "rev_20261208_192000_demo02", "saved_at": "2026-12-08T19:20:00+08:00", "label": "干皮秋冬底妆避坑清单（真实自费）", "style": "honest_review", "status": "published"},
        ]
    return [
        {"version_id": "rev_20261209_094500_demo01", "saved_at": "2026-12-09T09:45:00+08:00", "label": "下班后让AI帮我想个不尴尬的理由", "style": "life_comic", "status": "draft"},
        {"version_id": "rev_20261208_193000_demo02", "saved_at": "2026-12-08T19:30:00+08:00", "label": "周末用AI整理一周账单的真实体验", "style": "memo_dark", "status": "published"},
    ]


def get_demo_draft_diff(
    profile: str,
    platform: str,
    version_id: str,
    current_draft: dict[str, Any] | None = None,
) -> dict[str, Any]:
    prof = normalize_profile(profile)
    plat = (platform or "x").strip().lower()
    hist = get_demo_draft_history(prof, plat)
    hit = next((h for h in hist if h["version_id"] == version_id), hist[0] if hist else None)
    cur = current_draft or (get_demo_drafts(prof).get(plat, {}).get("draft") or {})

    if plat == "x":
        old_draft = {
            "card_style": hit["style"] if hit else "editorial_paper",
            "card_headline": hit["label"] if hit else "Previous Headline",
            "main_post": "Earlier draft revision: watching real yields and overnight depth before sizing risk across Q4.",
            "desk_note": "Previous snapshot desk note.",
            "card_metrics": [{"label": "PREV METRIC", "value": "3.8%", "sub": "Prior snapshot"}],
        }
        specs = [
            ("card_style", "卡片皮肤 (card_style)"),
            ("card_headline", "卡片标题 (Headline)"),
            ("main_post", "纯英文主贴 (main_post)"),
            ("desk_note", "底部备注 (desk_note)"),
        ]
    else:
        old_draft = {
            "format_id": hit["style"] if hit else "memo_dark",
            "title": hit["label"] if hit else "上一版小红书标题",
            "body": "上一版草稿正文：下班太累了，随手记了一条真实生活省心小经验，还没加细节对比。",
            "hashtags": ["#普通人用AI", "#效率日常"],
            "slides": ["上一版封面文案", "上一版第二页切片"],
        }
        specs = [
            ("format_id", "视觉版式 (format_id)"),
            ("title", "笔记标题 (title)"),
            ("body", "笔记正文 (body)"),
            ("hashtags", "话题标签 (hashtags)"),
            ("slides", "分卡文案 (slides)"),
        ]

    def _fmt(v: Any) -> str:
        if isinstance(v, list):
            return "\n".join(str(x) for x in v)
        return str(v or "")

    fields = []
    changed_count = 0
    for key, label in specs:
        old_txt = _fmt(old_draft.get(key))
        cur_txt = _fmt(cur.get(key))
        changed = old_txt.strip() != cur_txt.strip()
        if changed:
            changed_count += 1
        fields.append({"key": key, "label": label, "old": old_txt, "current": cur_txt, "changed": changed})

    return {
        "ok": True,
        "platform": plat,
        "version_id": hit["version_id"] if hit else version_id,
        "saved_at": hit["saved_at"] if hit else "",
        "label": hit["label"] if hit else "",
        "changed_count": changed_count,
        "fields": fields,
    }
