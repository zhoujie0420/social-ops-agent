#!/usr/bin/env python3
"""Modular content calendar & report export routes (stdlib only)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Callable

from core import state_db


def handle_get(
    handler: Any,
    path: str,
    qs: dict[str, list[str]],
    *,
    demo_mode: bool,
    demo_calendar_fn: Callable[..., dict[str, Any]],
    demo_overview_fn: Callable[[], dict[str, Any]],
) -> bool:
    """Handle calendar listing and Markdown/CSV report export GET routes."""
    if path == "/api/calendar":
        month = (qs.get("month") or [datetime.now().strftime("%Y-%m")])[0].strip() or None
        plat = (qs.get("platform") or [""])[0].strip().lower() or None
        if demo_mode:
            handler._send_json(200, demo_calendar_fn(month=month, platform=plat))
        else:
            if not state_db.DEFAULT_DB_PATH.exists():
                state_db.ingest_all()
            items = state_db.list_calendar_items(month=month, platform=plat)
            handler._send_json(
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
        return True

    if path == "/api/export/report":
        fmt = (qs.get("format") or ["md"])[0].strip().lower()
        plat = (qs.get("platform") or [""])[0].strip().lower() or None
        start_dt = (qs.get("start") or [""])[0].strip() or None
        end_dt = (qs.get("end") or [""])[0].strip() or None
        if demo_mode:
            demo_cal = demo_calendar_fn(month=None, platform=plat)
            demo_ov = demo_overview_fn()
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
        handler._send_download(fname, ctype, body_text)
        return True

    return False


def handle_post(handler: Any, path: str) -> bool:
    """Handle calendar schedule, update, status, delete, and batch-shift POST routes."""
    if path == "/api/calendar/schedule":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        try:
            item = state_db.schedule_content_item(
                platform=str(body.get("platform") or ""),
                title=str(body.get("title") or ""),
                scheduled_date=str(body.get("scheduled_date") or ""),
                format_id=str(body.get("format_id") or ""),
                notes=str(body.get("notes") or ""),
            )
            handler._send_json(200, {"ok": True, "item": item})
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/calendar/update":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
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
                handler._send_json(404, {"error": "Item not found"})
                return True
            handler._send_json(200, {"ok": True, "item": updated})
        except (TypeError, ValueError) as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/calendar/status":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        try:
            ok = state_db.update_content_status(int(body.get("id")), str(body.get("status") or ""))
            if not ok:
                handler._send_json(404, {"error": "Item not found"})
                return True
            handler._send_json(200, {"ok": True})
        except (TypeError, ValueError) as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/calendar/delete":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        try:
            ok = state_db.delete_content_item(int(body.get("id")))
            if not ok:
                handler._send_json(404, {"error": "Item not found"})
                return True
            handler._send_json(200, {"ok": True})
        except (TypeError, ValueError) as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/calendar/batch-shift":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        try:
            res = state_db.batch_shift_calendar_dates(
                item_ids=body.get("item_ids") or [],
                delta_days=int(body.get("delta_days") or 0),
                dry_run=bool(body.get("dry_run")),
            )
            handler._send_json(200, res)
        except (TypeError, ValueError) as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    return False
