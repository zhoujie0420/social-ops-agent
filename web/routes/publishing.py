#!/usr/bin/env python3
"""Modular server publishing pipeline & Edge Worker routes (stdlib only)."""

from __future__ import annotations

from typing import Any
from urllib.parse import unquote

from core import publisher, state_db


def handle_get(handler: Any, path: str, *, demo_mode: bool) -> bool:
    """Handle publishing queue status & Edge Worker artifact GET routes."""
    if path == "/api/publish/status":
        if demo_mode:
            handler._send_json(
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
            handler._send_json(200, publisher.get_publisher_status())
        return True

    if path.startswith("/api/publish/jobs/") and "/artifact/" in path:
        if demo_mode:
            handler._send_json(403, {"error": "Artifacts are disabled in read-only Demo mode"})
            return True
        if not publisher.verify_edge_token(handler.headers.get("Authorization")):
            handler._send_json(401, {"error": "Invalid Edge Worker token"})
            return True
        rest = path[len("/api/publish/jobs/"):]
        job_id, filename = rest.split("/artifact/", 1)
        resolved = publisher.resolve_job_artifact(unquote(job_id), unquote(filename))
        if not resolved:
            handler._send_json(404, {"error": "Artifact not found"})
            return True
        file_path, ctype = resolved
        data = file_path.read_bytes()
        handler.send_response(200)
        handler.send_header("Content-Type", ctype)
        handler.send_header("Content-Length", str(len(data)))
        handler.end_headers()
        handler.wfile.write(data)
        return True

    return False


def handle_post(handler: Any, path: str, session_user: dict[str, Any]) -> bool:
    """Handle publishing queue, confirmation, cancellation, and Edge Worker POST routes."""
    if path == "/api/publish/config":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        try:
            res = publisher.save_publishing_config(
                api_key=body.get("api_key"),
                api_secret=body.get("api_secret"),
                access_token=body.get("access_token"),
                access_token_secret=body.get("access_token_secret"),
                clear_x_api=bool(body.get("clear_x_api")),
            )
            handler._send_json(200, {"ok": True, **res})
        except Exception as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/publish/enqueue":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        try:
            res = publisher.enqueue_from_studio(
                platform=str(body.get("platform") or ""),
                mode=body.get("mode"),
                episode_id=body.get("episode_id"),
                scheduled_for=body.get("scheduled_for"),
                execute_now=bool(body.get("execute_now")),
                dry_run=bool(body.get("dry_run")),
            )
            handler._send_json(200, res)
        except (ValueError, KeyError) as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/publish/execute":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        job_id = str(body.get("job_id") or "").strip()
        if not job_id:
            handler._send_json(400, {"error": "Missing job_id"})
            return True
        try:
            res = publisher.execute_job(job_id, dry_run=bool(body.get("dry_run")))
            handler._send_json(200 if res.get("ok") else 422, res)
        except KeyError as exc:
            handler._send_json(404, {"error": str(exc)})
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/publish/confirm":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        job_id = str(body.get("job_id") or "").strip()
        if not job_id:
            handler._send_json(400, {"error": "Missing job_id"})
            return True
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
            handler._send_json(200, res)
        except KeyError as exc:
            handler._send_json(404, {"error": str(exc)})
        return True

    if path == "/api/publish/cancel":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        job_id = str(body.get("job_id") or "").strip()
        if not job_id:
            handler._send_json(400, {"error": "Missing job_id"})
            return True
        try:
            res = publisher.cancel_job(job_id)
            handler._send_json(200, res)
        except KeyError as exc:
            handler._send_json(404, {"error": str(exc)})
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/publish/edge/claim":
        if not publisher.verify_edge_token(handler.headers.get("Authorization")):
            handler._send_json(401, {"error": "Invalid Edge Worker token"})
            return True
        body = handler._read_json_body() or {}
        worker_id = str(body.get("worker_id") or "edge-worker").strip()
        platforms = body.get("platforms") if isinstance(body.get("platforms"), list) else None
        job = state_db.claim_next_edge_job(worker_id, platforms=platforms)
        if job and not job.get("handoff_dir"):
            res = publisher.execute_job(job["id"], dry_run=False)
            job = res.get("job") or job
            state_db.update_publish_job(job["id"], status="preparing", worker_id=worker_id)
            job = state_db.get_publish_job(job["id"]) or job
        creator_url = publisher.CREATOR_URLS.get(job["platform"], "") if job else ""
        handler._send_json(200, {"ok": True, "job": job, "creator_url": creator_url})
        return True

    if path == "/api/publish/edge/report":
        if not publisher.verify_edge_token(handler.headers.get("Authorization")):
            handler._send_json(401, {"error": "Invalid Edge Worker token"})
            return True
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        job_id = str(body.get("job_id") or "").strip()
        new_status = str(body.get("status") or "").strip().lower()
        if not job_id or new_status not in ("awaiting_confirm", "published", "failed"):
            handler._send_json(400, {"error": "Requires job_id and status in (awaiting_confirm, published, failed)"})
            return True
        try:
            if new_status == "published":
                res = publisher.confirm_job_published(
                    job_id,
                    external_url=str(body.get("external_url") or ""),
                    external_id=str(body.get("external_id") or ""),
                )
                handler._send_json(200, res)
            else:
                updated = state_db.update_publish_job(
                    job_id,
                    status=new_status,
                    error_message=str(body.get("error_message") or ""),
                )
                if not updated:
                    handler._send_json(404, {"error": f"Publish job not found: {job_id}"})
                    return True
                handler._send_json(200, {"ok": True, "job": updated})
        except KeyError as exc:
            handler._send_json(404, {"error": str(exc)})
        return True

    return False
