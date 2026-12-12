#!/usr/bin/env python3
"""Background schedule runner & overdue alert dispatcher (stdlib only).

Supports both one-shot execution (`agent_cli.py tick` / `POST /api/scheduler/tick`)
and an optional in-process daemon loop enabled via `SOA_SCHEDULER_ENABLED=true`.
"""

from __future__ import annotations

import os
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from core import notifier, publisher, state_db

_STATE_LOCK = threading.Lock()
_LAST_TICK: dict[str, Any] | None = None
_DAEMON_STARTED = False


def _is_due(scheduled_for: str, now_dt: datetime) -> bool:
    raw = (scheduled_for or "").strip()
    if not raw:
        return False
    today_key = now_dt.strftime("%Y-%m-%d")
    now_iso = now_dt.strftime("%Y-%m-%dT%H:%M")
    if len(raw) == 10:
        return raw <= today_key
    normalized = raw.replace(" ", "T")[:16]
    return normalized <= now_iso


def run_scheduler_tick(
    *,
    now: datetime | None = None,
    dry_run: bool = False,
    dispatch_x_api: bool = True,
    notify_overdue: bool = True,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Run one idempotent scheduler pass: dispatch due jobs and alert on overdue items."""
    global _LAST_TICK
    now_dt = now or datetime.now().astimezone()
    today_key = now_dt.strftime("%Y-%m-%d")
    ran_at = now_dt.isoformat(timespec="seconds")

    queued_jobs = state_db.list_publish_jobs(status="queued", limit=100, db_path=db_path)
    due_jobs = [j for j in queued_jobs if _is_due(str(j.get("scheduled_for") or ""), now_dt)]

    dispatched: list[dict[str, Any]] = []
    for job in due_jobs:
        mode = job.get("mode")
        job_id = job["id"]
        if mode == "x_api_v2":
            if not dispatch_x_api:
                dispatched.append({"job_id": job_id, "mode": mode, "action": "skipped_disabled"})
                continue
            res = publisher.execute_job(job_id, dry_run=dry_run, db_path=db_path)
            dispatched.append(
                {
                    "job_id": job_id,
                    "platform": job["platform"],
                    "mode": mode,
                    "ok": bool(res.get("ok")),
                    "status": (res.get("job") or {}).get("status"),
                    "error": res.get("error", ""),
                }
            )
        elif mode == "browser_handoff":
            res = publisher.execute_job(job_id, dry_run=dry_run, db_path=db_path)
            if res.get("ok"):
                notifier.send_notification(
                    title=f"⏰ 到点待确认发布：{job.get('title') or job_id}",
                    body=(
                        f"- 平台：{job['platform']}\n"
                        f"- 计划时间：{job.get('scheduled_for')}\n"
                        f"- 交接目录：{res.get('handoff_dir') or '(dry-run)'}\n"
                        "请打开工作台「服务器浏览器 (/browser/)」确认发布并点击「确认已发」。"
                    ),
                    dry_run=dry_run,
                )
            dispatched.append(
                {
                    "job_id": job_id,
                    "platform": job["platform"],
                    "mode": mode,
                    "ok": bool(res.get("ok")),
                    "status": (res.get("job") or {}).get("status"),
                    "error": res.get("error", ""),
                }
            )
        elif mode == "edge_worker":
            dispatched.append(
                {
                    "job_id": job_id,
                    "platform": job["platform"],
                    "mode": mode,
                    "ok": True,
                    "status": "queued_for_edge",
                }
            )

    cal_items = state_db.list_calendar_items(db_path=db_path)
    overdue_items = [
        it
        for it in cal_items
        if str(it.get("status") or "").lower() == "scheduled"
        and str(it.get("date_key") or "")
        and str(it.get("date_key")) < today_key
    ]

    overdue_notify_result: dict[str, Any] | None = None
    if overdue_items and notify_overdue:
        lines = [f"发现 **{len(overdue_items)} 条已逾期排期**（截至 {today_key}）："]
        for it in overdue_items[:12]:
            lines.append(f"- [{it.get('platform')}] {it.get('date_key')} · {it.get('title')}")
        if len(overdue_items) > 12:
            lines.append(f"- …另有 {len(overdue_items) - 12} 条逾期排期")
        lines.append("\n可在「排期与周报 → 议程视图」一键勾选逾期排期并批量顺延。")
        overdue_notify_result = notifier.send_notification(
            title=f"🔴 排期逾期预警（{len(overdue_items)} 条待处理）",
            body="\n".join(lines),
            dry_run=dry_run,
        )

    summary = {
        "ok": True,
        "ran_at": ran_at,
        "today": today_key,
        "dry_run": dry_run,
        "due_jobs_found": len(due_jobs),
        "dispatched_jobs": dispatched,
        "overdue_calendar_count": len(overdue_items),
        "overdue_notified": bool(overdue_notify_result),
    }
    with _STATE_LOCK:
        _LAST_TICK = summary
    return summary


def get_scheduler_status(db_path: Path | None = None) -> dict[str, Any]:
    enabled = (os.environ.get("SOA_SCHEDULER_ENABLED") or "").strip().lower() in ("1", "true", "yes", "on")
    try:
        interval = max(30, int(os.environ.get("SOA_SCHEDULER_INTERVAL") or "300"))
    except ValueError:
        interval = 300

    today_key = datetime.now().strftime("%Y-%m-%d")
    cal_items = state_db.list_calendar_items(db_path=db_path)
    overdue_count = sum(
        1
        for it in cal_items
        if str(it.get("status") or "").lower() == "scheduled"
        and str(it.get("date_key") or "")
        and str(it.get("date_key")) < today_key
    )
    queued_jobs = state_db.list_publish_jobs(status="queued", limit=100, db_path=db_path)
    now_dt = datetime.now().astimezone()
    due_count = sum(1 for j in queued_jobs if _is_due(str(j.get("scheduled_for") or ""), now_dt))

    with _STATE_LOCK:
        last = dict(_LAST_TICK) if _LAST_TICK else None
        running = _DAEMON_STARTED

    return {
        "enabled": enabled,
        "daemon_running": running,
        "interval_seconds": interval,
        "due_jobs_count": due_count,
        "overdue_calendar_count": overdue_count,
        "last_tick": last,
    }


def start_background_scheduler_if_enabled() -> bool:
    """Start optional daemon thread when SOA_SCHEDULER_ENABLED=true."""
    global _DAEMON_STARTED
    enabled = (os.environ.get("SOA_SCHEDULER_ENABLED") or "").strip().lower() in ("1", "true", "yes", "on")
    if not enabled:
        return False
    with _STATE_LOCK:
        if _DAEMON_STARTED:
            return True
        _DAEMON_STARTED = True
    try:
        interval = max(30, int(os.environ.get("SOA_SCHEDULER_INTERVAL") or "300"))
    except ValueError:
        interval = 300

    def _loop() -> None:
        while True:
            try:
                run_scheduler_tick(dry_run=False)
            except Exception:
                pass
            time.sleep(interval)

    t = threading.Thread(target=_loop, name="soa-scheduler", daemon=True)
    t.start()
    return True
