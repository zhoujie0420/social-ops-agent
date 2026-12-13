#!/usr/bin/env python3
"""Bounded-concurrency async render worker pool & storage diagnostics (stdlib only).

Prevents OOM kills on small VPS/Docker hosts by capping simultaneous Chromium/Remotion
renders via `SOA_RENDER_WORKERS` (default: 1, max: 4) and persisting job state in SQLite.
"""

from __future__ import annotations

import os
import queue
import secrets
import subprocess
import sys
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from core import renderer, router, state_db

REPO_ROOT = Path(__file__).resolve().parent.parent
VALID_KINDS = ("x_card", "xhs_cards", "douyin_video")
ALLOWED_DOUYIN_RATES = ("+15%", "+22%", "+28%", "+35%")


def _dir_size_bytes(path: Path) -> int:
    if not path.exists():
        return 0
    if path.is_file():
        try:
            return path.stat().st_size
        except OSError:
            return 0
    total = 0
    for p in path.rglob("*"):
        if p.is_file():
            try:
                total += p.stat().st_size
            except OSError:
                pass
    return total


def get_storage_diagnostics(runtime_dir: Path | None = None) -> dict[str, Any]:
    rt = (runtime_dir or state_db.RUNTIME_DIR).resolve()
    db_bytes = _dir_size_bytes(rt / "state.db")
    assets_bytes = _dir_size_bytes(rt / "assets")
    handoff_bytes = _dir_size_bytes(rt / "browser_handoff")
    total_bytes = _dir_size_bytes(rt)
    return {
        "runtime_dir": str(rt),
        "db_bytes": db_bytes,
        "assets_bytes": assets_bytes,
        "handoff_bytes": handoff_bytes,
        "total_bytes": total_bytes,
        "total_mb": round(total_bytes / (1024 * 1024), 2),
    }


def _render_douyin_video(payload: dict[str, Any], *, runtime_dir: Path) -> dict[str, Any]:
    ep_id = str(payload.get("episode_id") or "").strip()
    if not ep_id:
        raise ValueError("Douyin render requires episode_id")
    drafts_root = (runtime_dir / "douyin" / "drafts").resolve()
    ep_dir = (drafts_root / ep_id).resolve()
    if not ep_dir.is_relative_to(drafts_root) or not (ep_dir / "episode.json").is_file():
        raise ValueError(f"Douyin episode not found: {ep_id}")

    voice = str(payload.get("voice") or "zh-CN-XiaoxiaoNeural").strip() or "zh-CN-XiaoxiaoNeural"
    raw_rate = str(payload.get("rate") or "+28%").strip()
    safe_rate = raw_rate if raw_rate in ALLOWED_DOUYIN_RATES else "+28%"

    venv_py = runtime_dir / "douyin" / ".venv" / "bin" / "python"
    base_venv_py = REPO_ROOT / "runtime" / "douyin" / ".venv" / "bin" / "python"
    py_audio = str(venv_py if venv_py.exists() else (base_venv_py if base_venv_py.exists() else sys.executable))
    gen_script = str(REPO_ROOT / "platforms" / "douyin" / "scripts" / "generate_audio.py")
    ren_script = str(REPO_ROOT / "platforms" / "douyin" / "scripts" / "render_vibemotion.py")

    r1 = subprocess.run(
        [py_audio, gen_script, "--episode-dir", str(ep_dir), "--voice", voice, "--rate", safe_rate],
        capture_output=True,
        text=True,
        timeout=120,
    )
    if r1.returncode != 0:
        tail = ((r1.stdout or "") + (r1.stderr or ""))[-400:]
        raise RuntimeError(f"generate_audio failed: {tail}")

    r2 = subprocess.run(
        [sys.executable, ren_script, "--episode-dir", str(ep_dir)],
        capture_output=True,
        text=True,
        timeout=300,
    )
    if r2.returncode != 0:
        tail = ((r2.stdout or "") + (r2.stderr or ""))[-400:]
        raise RuntimeError(f"render_vibemotion failed: {tail}")

    out_dir = ep_dir / "output"
    mp4s = sorted(out_dir.glob("*.mp4")) if out_dir.exists() else []
    video_rel = f"/media/douyin/drafts/{ep_id}/output/{mp4s[0].name}" if mp4s else ""
    return {
        "ok": True,
        "episode_id": ep_id,
        "voice": voice,
        "rate": safe_rate,
        "video_url": video_rel,
    }


def _default_executor(kind: str, payload: dict[str, Any]) -> dict[str, Any]:
    if kind == "x_card":
        if payload.get("main_post") is not None:
            router.save_x_draft_files(payload)
        return renderer.render_x_card(payload)
    if kind == "xhs_cards":
        if payload.get("title") or payload.get("body"):
            router.save_xhs_draft_files(payload)
        return renderer.render_xhs_cards(payload)
    if kind == "douyin_video":
        rt_override = payload.get("_runtime_dir")
        rt = Path(rt_override) if rt_override else state_db.RUNTIME_DIR
        return _render_douyin_video(payload, runtime_dir=rt)
    raise ValueError(f"Unsupported render kind: {kind}")


class RenderQueuePool:
    """Thread-safe bounded render queue backed by SQLite `render_jobs`."""

    def __init__(
        self,
        *,
        max_workers: int | None = None,
        executor: Callable[[str, dict[str, Any]], dict[str, Any]] | None = None,
        db_path: Path | None = None,
    ) -> None:
        raw_w = max_workers if max_workers is not None else int(os.environ.get("SOA_RENDER_WORKERS") or "1")
        self.max_workers = max(1, min(int(raw_w), 4))
        self._executor = executor or _default_executor
        self._db_path = db_path
        self._q: queue.Queue[tuple[str, str, dict[str, Any], Path | None] | None] = queue.Queue()
        self._lock = threading.Lock()
        self._started = False
        self._active_count = 0
        self._threads: list[threading.Thread] = []

    def ensure_started(self) -> None:
        with self._lock:
            if self._started:
                return
            self._started = True
            for i in range(self.max_workers):
                t = threading.Thread(target=self._worker_loop, name=f"soa-render-{i+1}", daemon=True)
                t.start()
                self._threads.append(t)

    def _worker_loop(self) -> None:
        while True:
            item = self._q.get()
            if item is None:
                self._q.task_done()
                return
            job_id, kind, payload, job_db_path = item
            with self._lock:
                self._active_count += 1
            started_at = datetime.now().astimezone().isoformat(timespec="seconds")
            running_step = (
                "正在合成 Edge-TTS 配音并渲染 Remotion MP4..."
                if kind == "douyin_video"
                else "正在执行无头渲染..."
            )
            try:
                state_db.update_render_job(
                    job_id,
                    status="running",
                    step=running_step,
                    started_at=started_at,
                    db_path=job_db_path,
                )
                result = self._executor(kind, payload)
                finished_at = datetime.now().astimezone().isoformat(timespec="seconds")
                state_db.update_render_job(
                    job_id,
                    status="done",
                    step="渲染完成",
                    result=result if isinstance(result, dict) else {"ok": True},
                    error_message="",
                    finished_at=finished_at,
                    db_path=job_db_path,
                )
            except Exception as exc:
                finished_at = datetime.now().astimezone().isoformat(timespec="seconds")
                state_db.update_render_job(
                    job_id,
                    status="error",
                    step="渲染失败",
                    error_message=str(exc),
                    finished_at=finished_at,
                    db_path=job_db_path,
                )
            finally:
                with self._lock:
                    self._active_count = max(0, self._active_count - 1)
                self._q.task_done()

    def enqueue(self, *, platform: str, kind: str, payload: dict[str, Any]) -> dict[str, Any]:
        if kind not in VALID_KINDS:
            raise ValueError(f"Unsupported render kind: {kind}")
        self.ensure_started()
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        job_id = f"rnd_{platform}_{ts}_{secrets.token_hex(3)}"
        job_db_path = self._db_path or state_db.get_db_path()
        safe_payload = dict(payload or {})
        if kind == "douyin_video" and "_runtime_dir" not in safe_payload:
            safe_payload["_runtime_dir"] = str(state_db.RUNTIME_DIR)
        job = state_db.create_render_job(
            job_id=job_id,
            platform=platform,
            kind=kind,
            payload={k: v for k, v in safe_payload.items() if not k.startswith("_")},
            db_path=job_db_path,
        )
        self._q.put((job_id, kind, safe_payload, job_db_path))
        return job

    def wait_idle(self, timeout: float = 5.0) -> bool:
        done_evt = threading.Event()

        def _join() -> None:
            self._q.join()
            done_evt.set()

        t = threading.Thread(target=_join, daemon=True)
        t.start()
        return done_evt.wait(timeout)

    def status(self, limit: int = 20) -> dict[str, Any]:
        with self._lock:
            active = self._active_count
        jobs = state_db.list_render_jobs(limit=limit, db_path=self._db_path)
        return {
            "max_workers": self.max_workers,
            "active_workers": active,
            "queued_in_memory": self._q.qsize(),
            "storage": get_storage_diagnostics(),
            "db": state_db.db_adapter.get_backend_info(),
            "jobs": jobs,
        }


DEFAULT_POOL = RenderQueuePool()
