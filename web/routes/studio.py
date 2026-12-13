#!/usr/bin/env python3
"""Modular Studio preview, draft diff/rollback, render, and publish-marking routes (stdlib only)."""

from __future__ import annotations

import json
import re
import threading
import uuid
from pathlib import Path
from typing import Any, Callable

from core import demo_profiles, renderer, router, state_db


def _safe_json_load(path: Path) -> Any:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def handle_post(
    handler: Any,
    path: str,
    *,
    demo_mode: bool,
    demo_profile: str,
    runtime_root: Path,
    allowed_platforms: tuple[str, ...],
    allowed_douyin_rates: tuple[str, ...],
    jobs_store: dict[str, dict[str, Any]],
    run_douyin_render_fn: Callable[[str, str, str, str], None],
) -> bool:
    """Handle Studio preview, diff, rollback, render, Douyin episode creation, and mark-published POST routes."""
    if path == "/api/studio/preview-html":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        plat = str(body.get("platform") or "").strip().lower()
        draft = body.get("draft") if isinstance(body.get("draft"), dict) else body
        if plat == "x":
            style_id, page_html = renderer.build_x_card_html(
                draft,
                handle_override=demo_profiles.get_demo_handle(demo_profile) if demo_mode else None,
            )
            handler._send_json(
                200,
                {"ok": True, "platform": "x", "card_style": style_id, "width": 1200, "height": 675, "html": page_html},
            )
        elif plat == "xiaohongshu":
            fmt, slides_html = renderer.build_xhs_slides_html(
                draft,
                footer_tag_override=demo_profiles.get_demo_xhs_name(demo_profile) if demo_mode else None,
            )
            handler._send_json(
                200,
                {"ok": True, "platform": "xiaohongshu", "format_id": fmt, "width": 900, "height": 1200, "slides_html": slides_html},
            )
        else:
            handler._send_json(400, {"error": f"Preview unsupported for platform: {plat}"})
        return True

    if path in ("/api/studio/x/diff", "/api/studio/xiaohongshu/diff"):
        plat = "x" if path == "/api/studio/x/diff" else "xiaohongshu"
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        version_id = str(body.get("version_id") or "").strip()
        cur_draft = body.get("current_draft") if isinstance(body.get("current_draft"), dict) else None
        if demo_mode:
            handler._send_json(200, demo_profiles.get_demo_draft_diff(demo_profile, plat, version_id, current_draft=cur_draft))
            return True
        try:
            res = router.diff_draft_version(plat, version_id, current_draft=cur_draft)
            handler._send_json(200, res)
        except FileNotFoundError as exc:
            handler._send_json(404, {"error": str(exc)})
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/studio/x/render":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        try:
            if body.get("main_post") is not None:
                router.save_x_draft_files(body)
            res = renderer.render_x_card(body)
            handler._send_json(200, res)
        except Exception as exc:
            handler._send_json(500, {"error": str(exc)})
        return True

    if path == "/api/studio/xiaohongshu/render":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        try:
            if body.get("title") or body.get("body"):
                router.save_xhs_draft_files(body)
            res = renderer.render_xhs_cards(body)
            handler._send_json(200, res)
        except Exception as exc:
            handler._send_json(500, {"error": str(exc)})
        return True

    if path in ("/api/studio/x/rollback", "/api/studio/xiaohongshu/rollback"):
        plat = "x" if path == "/api/studio/x/rollback" else "xiaohongshu"
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        version_id = str(body.get("version_id") or "").strip()
        try:
            res = router.rollback_draft(plat, version_id)
            handler._send_json(200, res)
        except FileNotFoundError as exc:
            handler._send_json(404, {"error": str(exc)})
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/studio/douyin/new-episode":
        dy_root = runtime_root / "douyin" / "drafts"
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
        handler._send_json(200, {"ok": True, "episode_id": ep_id, "episode": ep_obj})
        return True

    if path == "/api/studio/douyin/render":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        ep_id = str(body.get("episode_id") or "").strip()
        voice = str(body.get("voice") or "zh-CN-XiaoxiaoNeural").strip()
        drafts_root = (runtime_root / "douyin" / "drafts").resolve()
        ep_dir = (drafts_root / ep_id).resolve()
        if not ep_id or not ep_dir.is_relative_to(drafts_root) or not (ep_dir / "episode.json").is_file():
            handler._send_json(404, {"error": f"Episode not found: {ep_id}"})
            return True
        ep_loaded = _safe_json_load(ep_dir / "episode.json") or {}
        raw_rate = str(body.get("rate") or ep_loaded.get("rate") or "+28%").strip()
        rate = raw_rate if raw_rate in allowed_douyin_rates else "+28%"
        job_id = f"job_{uuid.uuid4().hex[:8]}"
        jobs_store[job_id] = {"job_id": job_id, "episode_id": ep_id, "status": "running", "step": "准备任务中...", "log_tail": ""}
        t = threading.Thread(target=run_douyin_render_fn, args=(job_id, ep_id, voice, rate), daemon=True)
        t.start()
        handler._send_json(200, {"ok": True, "job_id": job_id, "episode_id": ep_id, "rate": rate})
        return True

    if path == "/api/studio/mark-published":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        plat = str(body.get("platform") or "").strip().lower()
        if plat not in allowed_platforms:
            handler._send_json(400, {"error": "Invalid platform"})
            return True
        res = state_db.mark_published(
            platform=plat,
            external_id=str(body.get("external_id") or ""),
            title=str(body.get("title") or f"{plat} post"),
            format_id=str(body.get("format_id") or ""),
            status="published",
        )
        if plat in ("x", "xiaohongshu"):
            p_draft = runtime_root / plat / "current_draft.json"
            if p_draft.exists():
                obj = _safe_json_load(p_draft)
                if isinstance(obj, dict):
                    obj["status"] = "published"
                    p_draft.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        handler._send_json(200, res)
        return True

    return False


def handle_put(
    handler: Any,
    path: str,
    *,
    runtime_root: Path,
    allowed_douyin_rates: tuple[str, ...],
) -> bool:
    """Handle Studio draft & Douyin episode PUT routes."""
    if path == "/api/studio/x/draft":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON payload"})
            return True
        handler._send_json(200, router.save_x_draft_files(body))
        return True

    if path == "/api/studio/xiaohongshu/draft":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON payload"})
            return True
        handler._send_json(200, router.save_xhs_draft_files(body))
        return True

    if path.startswith("/api/studio/douyin/episode/"):
        ep_id = path[len("/api/studio/douyin/episode/"):].strip()
        drafts_root = (runtime_root / "douyin" / "drafts").resolve()
        ep_dir = (drafts_root / ep_id).resolve()
        ep_file = ep_dir / "episode.json"
        if not ep_id or not ep_dir.is_relative_to(drafts_root) or not ep_file.is_file():
            handler._send_json(404, {"error": f"Episode not found: {ep_id}"})
            return True
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON payload"})
            return True
        ep_data = _safe_json_load(ep_file) or {}
        if "title" in body:
            ep_data.setdefault("publish", {})["title"] = str(body["title"])
        if "voice" in body:
            ep_data["voice"] = str(body["voice"])
        if body.get("rate") in allowed_douyin_rates:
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
        handler._send_json(200, {"ok": True, "episode": ep_data})
        return True

    return False
