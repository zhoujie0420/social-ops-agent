#!/usr/bin/env python3
"""Modular Dual-Engine Creator Router & Task Management routes (stdlib only)."""

from __future__ import annotations

import json
import threading
import uuid
from pathlib import Path
from typing import Any, Callable

from core import renderer, router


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
    runtime_root: Path,
    allowed_douyin_rates: tuple[str, ...],
    jobs_store: dict[str, dict[str, Any]],
    run_douyin_render_fn: Callable[[str, str, str, str], None],
) -> bool:
    """Handle Dual-Engine Creator Studio router & task deletion POST routes."""
    if path == "/api/router/brief":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        try:
            task = router.build_multiplatform_brief(
                topic=str(body.get("topic") or ""),
                angle=str(body.get("angle") or ""),
                platforms=body.get("platforms") or ["x", "xiaohongshu", "douyin"],
            )
            handler._send_json(200, task)
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/router/generate":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        try:
            task = router.generate_via_api(
                topic=str(body.get("topic") or ""),
                angle=str(body.get("angle") or ""),
                platforms=body.get("platforms") or ["x", "xiaohongshu", "douyin"],
                auto_repair=bool(body.get("auto_repair", True)),
            )
            handler._send_json(200, task)
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        except RuntimeError as exc:
            handler._send_json(502, {"error": str(exc)})
        return True

    if path == "/api/router/import-result":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        task_id = str(body.get("task_id") or "").strip()
        raw_json = body.get("bundle") if body.get("bundle") is not None else str(body.get("raw_json") or "")
        if not task_id:
            handler._send_json(400, {"error": "task_id is required"})
            return True
        try:
            task = router.import_agent_result(task_id, raw_json)
            handler._send_json(200, task)
        except FileNotFoundError as exc:
            handler._send_json(404, {"error": str(exc)})
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/router/apply-x-draft":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        task_id = str(body.get("task_id") or "").strip()
        try:
            res = router.apply_x_draft(task_id)
            handler._send_json(200, res)
        except FileNotFoundError as exc:
            handler._send_json(404, {"error": str(exc)})
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/router/dispatch-all":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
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
                        x_draft = _safe_json_load(runtime_root / "x" / "current_draft.json") or {}
                        rendered["x"] = renderer.render_x_card(x_draft)
                    except Exception as exc:
                        rendered["x_error"] = str(exc)
                if dispatched.get("xiaohongshu"):
                    try:
                        xhs_draft = _safe_json_load(runtime_root / "xiaohongshu" / "current_draft.json") or {}
                        rendered["xiaohongshu"] = renderer.render_xhs_cards(xhs_draft)
                    except Exception as exc:
                        rendered["xiaohongshu_error"] = str(exc)
                if dispatched.get("douyin_episode") and body.get("render_douyin", True):
                    ep_id = str(dispatched["douyin_episode"])
                    ep_loaded = _safe_json_load(runtime_root / "douyin" / "drafts" / ep_id / "episode.json") or {}
                    ep_voice = str(ep_loaded.get("voice") or "zh-CN-XiaoxiaoNeural")
                    ep_rate = str(ep_loaded.get("rate") or "+28%")
                    if ep_rate not in allowed_douyin_rates:
                        ep_rate = "+28%"
                    job_id = f"job_{uuid.uuid4().hex[:8]}"
                    jobs_store[job_id] = {"job_id": job_id, "episode_id": ep_id, "status": "running", "step": "准备任务中...", "log_tail": ""}
                    t = threading.Thread(target=run_douyin_render_fn, args=(job_id, ep_id, ep_voice, ep_rate), daemon=True)
                    t.start()
                    rendered["douyin_job_id"] = job_id
                    rendered["douyin_episode"] = ep_id
                res["rendered"] = rendered
            handler._send_json(200, res)
        except FileNotFoundError as exc:
            handler._send_json(404, {"error": str(exc)})
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/router/autofix-task":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        task_id = str(body.get("task_id") or "").strip()
        try:
            task = router.autofix_task_bundle(task_id)
            handler._send_json(200, task)
        except FileNotFoundError as exc:
            handler._send_json(404, {"error": str(exc)})
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/router/apply-presets":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        task_id = str(body.get("task_id") or "").strip()
        try:
            task = router.apply_presets_to_task(
                task_id,
                x_preset=str(body.get("x_preset") or ""),
                xhs_preset=str(body.get("xhs_preset") or ""),
            )
            handler._send_json(200, task)
        except FileNotFoundError as exc:
            handler._send_json(404, {"error": str(exc)})
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/router/schedule-task":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        task_id = str(body.get("task_id") or "").strip()
        sched_date = str(body.get("scheduled_date") or "").strip()
        plats = body.get("platforms") if isinstance(body.get("platforms"), list) else None
        try:
            res = router.schedule_task_to_calendar(task_id, sched_date, platforms=plats)
            handler._send_json(200, res)
        except FileNotFoundError as exc:
            handler._send_json(404, {"error": str(exc)})
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/tasks/delete":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        try:
            res = router.delete_task(str(body.get("task_id") or ""))
            handler._send_json(200, res)
        except FileNotFoundError as exc:
            handler._send_json(404, {"error": str(exc)})
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    return False
