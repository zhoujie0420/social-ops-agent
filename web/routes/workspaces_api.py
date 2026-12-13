#!/usr/bin/env python3
"""Modular multi-brand workspace, Brand Kit, and style preset routes (stdlib only)."""

from __future__ import annotations

import base64
import io
import json
import zipfile
from datetime import datetime
from typing import Any, Callable

from core import demo_profiles, workspaces


def handle_get(
    handler: Any,
    path: str,
    qs: dict[str, list[str]],
    *,
    demo_mode: bool,
    demo_profile: str,
    demo_workspaces_fn: Callable[[], dict[str, Any]],
    demo_calendar_fn: Callable[..., dict[str, Any]],
    demo_overview_fn: Callable[[], dict[str, Any]],
) -> bool:
    """Handle workspace, preset, Brand Kit, portfolio health, and ZIP export GET routes."""
    if path == "/api/presets":
        if demo_mode:
            handler._send_json(200, {"presets": demo_profiles.get_demo_presets(demo_profile)})
        else:
            handler._send_json(200, {"presets": workspaces.list_presets()})
        return True

    if path == "/api/brand-kit":
        if demo_mode:
            handler._send_json(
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
            handler._send_json(200, workspaces.load_brand_kit())
        return True

    if path == "/api/workspaces":
        handler._send_json(200, demo_workspaces_fn() if demo_mode else workspaces.list_workspaces())
        return True

    if path == "/api/workspaces/summary":
        if demo_mode:
            ws = demo_workspaces_fn()
            items = demo_calendar_fn().get("items", [])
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
            handler._send_json(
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
            handler._send_json(200, workspaces.get_portfolio_health())
        return True

    if path == "/api/workspaces/export":
        if demo_mode:
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                zf.writestr("demo_overview.json", json.dumps(demo_overview_fn(), ensure_ascii=False, indent=2))
                zf.writestr("demo_calendar.json", json.dumps(demo_calendar_fn(), ensure_ascii=False, indent=2))
            handler._send_bytes_download("demo-workspace-backup.zip", "application/zip", buf.getvalue())
        else:
            slug = (qs.get("slug") or [""])[0].strip().lower() or None
            fname, zbytes = workspaces.export_workspace_zip(slug=slug)
            handler._send_bytes_download(fname, "application/zip", zbytes)
        return True

    return False


def handle_post(
    handler: Any,
    path: str,
    *,
    on_workspace_changed: Callable[[], None],
) -> bool:
    """Handle workspace create/switch/import/delete and preset save/delete POST routes."""
    if path == "/api/workspaces":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        try:
            entry = workspaces.create_workspace(
                slug=str(body.get("slug") or ""),
                name=str(body.get("name") or ""),
                description=str(body.get("description") or ""),
            )
            reg = workspaces.switch_workspace(entry["slug"])
            on_workspace_changed()
            handler._send_json(200, {"ok": True, "created": entry, **reg})
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/workspaces/switch":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        try:
            reg = workspaces.switch_workspace(str(body.get("slug") or "default"))
            on_workspace_changed()
            handler._send_json(200, {"ok": True, **reg})
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/workspaces/import":
        body = handler._read_json_body(max_bytes=28_000_000)
        if body is None:
            handler._send_json(400, {"error": "Invalid or oversized JSON body (max 20 MB ZIP)"})
            return True
        b64_raw = str(body.get("zip_base64") or "").strip()
        if not b64_raw:
            handler._send_json(400, {"error": "zip_base64 is required"})
            return True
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
            on_workspace_changed()
            handler._send_json(200, res)
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/workspaces/delete":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        try:
            reg = workspaces.delete_workspace(str(body.get("slug") or ""))
            on_workspace_changed()
            handler._send_json(200, {"ok": True, **reg})
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/presets":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        try:
            presets = workspaces.save_preset(
                name=str(body.get("name") or ""),
                platform=str(body.get("platform") or ""),
                config=body.get("config") if isinstance(body.get("config"), dict) else {},
            )
            handler._send_json(200, {"ok": True, "presets": presets})
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/presets/delete":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        presets = workspaces.delete_preset(
            name=str(body.get("name") or ""),
            platform=str(body.get("platform") or ""),
        )
        handler._send_json(200, {"ok": True, "presets": presets})
        return True

    return False
