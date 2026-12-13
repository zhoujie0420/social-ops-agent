#!/usr/bin/env python3
"""Modular commercial, RBAC, overseas publishing, render pool, and asset routes (stdlib only)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from core import (
    assets,
    auth,
    branding,
    licensing,
    metrics_import,
    overseas_publishers,
    plugins,
    render_queue,
    scheduler,
    state_db,
    workspaces,
)


def _load_douyin_episode_dict(ep_id: str, runtime_root: Path) -> dict[str, Any] | None:
    clean = (ep_id or "").strip()
    if not clean:
        return None
    drafts_root = (runtime_root / "douyin" / "drafts").resolve()
    ep_dir = (drafts_root / clean).resolve()
    ep_json = ep_dir / "episode.json"
    if not ep_dir.is_relative_to(drafts_root) or not ep_json.is_file():
        return None
    try:
        obj = json.loads(ep_json.read_text(encoding="utf-8"))
        if not isinstance(obj, dict):
            return None
    except Exception:
        return None
    out_dir = ep_dir / "output"
    mp4s = sorted(out_dir.glob("*.mp4")) if out_dir.is_dir() else []
    video_url = f"/media/douyin/drafts/{clean}/output/{mp4s[0].name}" if mp4s else ""
    return {**obj, "id": clean, "video_url": video_url}


def handle_get(handler: Any, path: str, qs: dict[str, list[str]], *, demo_mode: bool, runtime_root: Path) -> bool:
    """Handle commercial/RBAC/overseas/render/asset GET routes. Returns True if handled."""
    if path == "/api/auth/users":
        if demo_mode:
            handler._send_json(
                200,
                {
                    "demo_mode": True,
                    "auth_enabled": True,
                    "users": [
                        {"username": "admin", "role": "admin", "display_name": "运营主管 (Demo)", "source": "env"},
                        {"username": "ops_lily", "role": "operator", "display_name": "内容运营 Lily", "source": "file"},
                        {"username": "client_brand_a", "role": "viewer", "display_name": "品牌方只读", "source": "file"},
                    ],
                },
            )
        else:
            handler._send_json(200, {"auth_enabled": auth.is_auth_enabled(), "users": auth.list_users()})
        return True

    if path == "/api/publish/overseas/status":
        if demo_mode:
            handler._send_json(
                200,
                {
                    "demo_mode": True,
                    "tiktok": {"configured": True, "token_masked": "demo...tt01", "env_vars": ["SOA_TIKTOK_ACCESS_TOKEN"]},
                    "instagram": {"configured": True, "token_masked": "demo...ig02", "user_id_set": True, "env_vars": ["SOA_IG_ACCESS_TOKEN", "SOA_IG_USER_ID"]},
                    "youtube_shorts": {"configured": False, "token_masked": "", "env_vars": ["SOA_YT_ACCESS_TOKEN"]},
                    "media_candidates": [
                        {
                            "id": "dy_demo_ep01",
                            "source": "douyin_render",
                            "episode_id": "ep01_demo",
                            "label": "[抖音成片 · ep01_demo] AI 实战工作流拆解（演示）",
                            "media_type": "VIDEO",
                            "path": "/media/douyin/drafts/ep01_demo/output/video.mp4",
                            "size_bytes": 4820190,
                        },
                        {
                            "id": "ast_demo_001",
                            "source": "media_library",
                            "label": "[素材库 · IMAGE] product_hero.png",
                            "media_type": "IMAGE",
                            "path": "/media/assets/product_hero.png",
                            "size_bytes": 248120,
                        },
                    ],
                },
            )
        else:
            st = overseas_publishers.get_overseas_publisher_status()
            st["media_candidates"] = overseas_publishers.list_overseas_media_candidates(runtime_dir=runtime_root)
            handler._send_json(200, st)
        return True

    if path == "/api/render/jobs":
        if demo_mode:
            handler._send_json(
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
            handler._send_json(200, render_queue.DEFAULT_POOL.status())
        return True

    if path == "/api/license/status":
        if demo_mode:
            handler._send_json(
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
            handler._send_json(200, {**st, "workspace_count": ws_count})
        return True

    if path == "/api/audit/logs":
        if demo_mode:
            handler._send_json(
                200,
                {
                    "logs": [
                        {"id": 1, "created_at": "2026-12-12T10:05:00+08:00", "actor": "ops_lily", "role": "operator", "action": "approval.submit", "target": "xiaohongshu", "detail": "提交小红书草稿审核（演示）"},
                        {"id": 2, "created_at": "2026-12-12T11:30:00+08:00", "actor": "admin", "role": "admin", "action": "approval.decide", "target": "x", "detail": "approved · 文案合规通过（演示）"},
                    ]
                },
            )
        else:
            handler._send_json(200, {"logs": state_db.list_audit_logs(limit=40)})
        return True

    if path == "/api/audit/export":
        if demo_mode:
            fname, ctype, content = (
                "social-ops-audit-demo.csv",
                "text/csv; charset=utf-8",
                "id,created_at,actor,role,action,target,detail\n1,2026-12-12T10:05:00+08:00,ops_lily,operator,approval.submit,xiaohongshu,demo\n",
            )
        else:
            fname, ctype, content = state_db.export_audit_logs_csv(limit=500)
        raw = content.encode("utf-8")
        handler.send_response(200)
        handler.send_header("Content-Type", ctype)
        handler.send_header("Content-Disposition", f'attachment; filename="{fname}"')
        handler.send_header("Content-Length", str(len(raw)))
        handler.end_headers()
        handler.wfile.write(raw)
        return True

    if path == "/api/assets":
        if demo_mode:
            handler._send_json(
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
            handler._send_json(200, {"assets": assets.list_assets(kind=kind, tag=tag)})
        return True

    if path == "/api/plugins":
        if demo_mode:
            cat = [{**p, "enabled": p["id"] in ("tiktok", "instagram")} for p in plugins.OVERSEAS_PLUGINS]
            handler._send_json(200, {"demo_mode": True, "enabled": ["instagram", "tiktok"], "plugins": cat})
        else:
            handler._send_json(200, plugins.list_plugins())
        return True

    if path == "/api/scheduler/status":
        if demo_mode:
            handler._send_json(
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
            handler._send_json(200, scheduler.get_scheduler_status())
        return True

    if path == "/api/approvals":
        if demo_mode:
            handler._send_json(
                200,
                {
                    "approvals": [
                        {"platform": "x", "target_key": "current", "title": "Macro Liquidity Card", "status": "approved", "submitted_by": "ops_lily", "reviewed_by": "admin", "comment": "文案与配图均符合规范", "updated_at": "2026-12-12T11:30:00+08:00"},
                        {"platform": "xiaohongshu", "target_key": "current", "title": "下班后随手记录的一天", "status": "in_review", "submitted_by": "ops_lily", "reviewed_by": "", "comment": "待主管确认封面配色", "updated_at": "2026-12-12T15:10:00+08:00"},
                    ]
                },
            )
        else:
            handler._send_json(200, {"approvals": state_db.list_approvals()})
        return True

    return False


def handle_post(
    handler: Any,
    path: str,
    session_user: dict[str, Any],
    *,
    demo_mode: bool,
    runtime_root: Path,
) -> bool:
    """Handle commercial/RBAC/overseas/render/asset POST routes. Returns True if handled."""
    if path == "/api/auth/users":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        try:
            rec = auth.upsert_user(
                username=str(body.get("username") or ""),
                role=str(body.get("role") or "operator"),
                display_name=str(body.get("display_name") or ""),
                password=str(body.get("password") or ""),
            )
            state_db.log_audit_event(
                actor=str(session_user.get("username") or "admin"),
                role=str(session_user.get("role") or "admin"),
                action="user.upsert",
                target=rec["username"],
                detail=f"role={rec['role']} display_name={rec['display_name']}",
            )
            handler._send_json(
                200,
                {"ok": True, "user": rec, "auth_enabled": auth.is_auth_enabled(), "users": auth.list_users()},
            )
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/auth/users/delete":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        try:
            res = auth.delete_user(
                str(body.get("username") or ""),
                actor=str(session_user.get("username") or ""),
            )
            state_db.log_audit_event(
                actor=str(session_user.get("username") or "admin"),
                role=str(session_user.get("role") or "admin"),
                action="user.delete",
                target=res["deleted"],
                detail=f"remaining={res['remaining']}",
            )
            handler._send_json(
                200,
                {"ok": True, **res, "auth_enabled": auth.is_auth_enabled(), "users": auth.list_users()},
            )
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/publish/overseas/adapt":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        platform = str(body.get("platform") or "tiktok").strip().lower()
        ep_obj = body.get("episode") if isinstance(body.get("episode"), dict) else None
        if ep_obj is None:
            ep_id = str(body.get("episode_id") or "").strip()
            ep_obj = _load_douyin_episode_dict(ep_id, runtime_root)
            if ep_obj is None:
                handler._send_json(404, {"error": f"Douyin episode not found: {ep_id or '(empty)'}"})
                return True
        try:
            adapted = overseas_publishers.adapt_douyin_episode_for_overseas(ep_obj, platform)
            handler._send_json(200, adapted)
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/publish/overseas/dispatch":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        try:
            dry = bool(body.get("dry_run"))
            if demo_mode and not dry:
                handler._send_json(403, {"error": "Demo 演示模式仅允许海外发布演练（dry_run=true）"})
                return True
            res = overseas_publishers.dispatch_overseas_publish(
                platform=str(body.get("platform") or ""),
                title=str(body.get("title") or ""),
                caption=str(body.get("caption") or ""),
                media_url=str(body.get("media_url") or ""),
                video_path=str(body.get("video_path") or ""),
                media_type=str(body.get("media_type") or "VIDEO"),
                privacy=str(body.get("privacy") or "private"),
                dry_run=dry,
                runtime_dir=runtime_root,
            )
            if not dry and res.get("ok"):
                state_db.log_audit_event(
                    actor=str(session_user.get("username") or "local"),
                    role=str(session_user.get("role") or "operator"),
                    action="overseas.publish",
                    target=str(res.get("platform") or ""),
                    detail=str(res.get("external_id") or res.get("upload_session_url") or "dispatched"),
                )
            handler._send_json(200 if res.get("ok") else 422, res)
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/render/enqueue":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        plat = str(body.get("platform") or "").strip().lower()
        default_kind = "douyin_video" if plat == "douyin" else ("x_card" if plat == "x" else "xhs_cards")
        kind = str(body.get("kind") or default_kind).strip().lower()
        payload = body.get("draft") if isinstance(body.get("draft"), dict) else body
        try:
            job = render_queue.DEFAULT_POOL.enqueue(platform=plat or "x", kind=kind, payload=payload)
            handler._send_json(202, {"ok": True, "job": job})
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/metrics/import":
        body = handler._read_json_body(max_bytes=8_000_000)
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body or CSV too large"})
            return True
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
            handler._send_json(200, res)
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/license/activate":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        try:
            res = licensing.save_license_key(str(body.get("license_key") or ""))
            state_db.log_audit_event(
                actor=str(session_user.get("username") or "admin"),
                role=str(session_user.get("role") or "admin"),
                action="license.activate",
                target=str(res.get("edition") or ""),
                detail=f"licensee={res.get('licensee', '')}",
            )
            handler._send_json(200, {"ok": True, **res})
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/assets/upload":
        body = handler._read_json_body(max_bytes=36_000_000)
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body or file exceeds upload size limit"})
            return True
        try:
            rec = assets.save_asset_base64(
                filename=str(body.get("filename") or ""),
                data_base64=str(body.get("data_base64") or ""),
                tags=body.get("tags"),
                note=str(body.get("note") or ""),
            )
            handler._send_json(200, {"ok": True, "asset": rec})
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/assets/delete":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        ok = assets.delete_asset(str(body.get("id") or ""))
        handler._send_json(200 if ok else 404, {"ok": ok})
        return True

    if path == "/api/plugins/toggle":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        try:
            res = plugins.toggle_plugin(str(body.get("id") or ""), bool(body.get("enabled")))
            handler._send_json(200, {"ok": True, **res})
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/scheduler/tick":
        body = handler._read_json_body() or {}
        res = scheduler.run_scheduler_tick(
            dry_run=bool(body.get("dry_run")),
            dispatch_x_api=bool(body.get("dispatch_x_api", True)),
            notify_overdue=bool(body.get("notify_overdue", True)),
        )
        handler._send_json(200, res)
        return True

    if path == "/api/brand-kit":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        saved = workspaces.save_brand_kit(body)
        handler._send_json(200, {"ok": True, **saved})
        return True

    if path == "/api/branding":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        try:
            updated = branding.save_branding(body)
            handler._send_json(200, {"ok": True, **updated})
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/approvals/submit":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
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
            handler._send_json(200, {"ok": True, "approval": rec})
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    if path == "/api/approvals/decide":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        decision = str(body.get("decision") or "").strip().lower()
        if decision not in ("approved", "rejected"):
            handler._send_json(400, {"error": "decision must be 'approved' or 'rejected'"})
            return True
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
            handler._send_json(200, {"ok": True, "approval": rec})
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
        return True

    return False
