#!/usr/bin/env python3
"""Standalone, zero-dependency Residential-IP Edge Publisher Worker for social-ops-agent.

Run this on a home Mac, Mini PC, or AdsPower host with a residential IP to pull
`edge_worker` publish jobs from your cloud social-ops-agent server, download
rendered PNG/MP4 assets locally, and hand off to your real browser profile.

Usage:
    python3 scripts/edge_worker.py \
        --server https://ops.yourdomain.com \
        --token "$SOA_EDGE_WORKER_TOKEN" \
        --platforms xiaohongshu,douyin \
        --open-browser
"""

from __future__ import annotations

import argparse
import json
import os
import platform as sys_platform
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path
from typing import Any, Callable

CREATOR_URLS = {
    "x": "https://x.com/compose/post",
    "xiaohongshu": "https://creator.xiaohongshu.com/publish/publish",
    "douyin": "https://creator.douyin.com/creator-micro/content/upload",
}


class EdgeWorkerClient:
    """Pure-stdlib HTTPS client for social-ops-agent Edge Worker endpoints."""

    def __init__(
        self,
        server_url: str,
        *,
        token: str = "",
        timeout: int = 30,
        opener: Callable[[urllib.request.Request, int], bytes] | None = None,
    ) -> None:
        self.server_url = server_url.rstrip("/")
        self.token = token.strip()
        self.timeout = timeout
        self._opener = opener

    def _headers(self, content_type: str | None = None) -> dict[str, str]:
        hdrs: dict[str, str] = {"User-Agent": "social-ops-edge-worker/1.0"}
        if content_type:
            hdrs["Content-Type"] = content_type
        if self.token:
            hdrs["Authorization"] = f"Bearer {self.token}"
        return hdrs

    def _raw_request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> bytes:
        url = f"{self.server_url}{path}"
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(
            url,
            data=data,
            method=method,
            headers=self._headers("application/json" if data is not None else None),
        )
        if self._opener is not None:
            return self._opener(req, self.timeout)
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return resp.read()

    def claim_job(self, worker_id: str, platforms: list[str] | None = None) -> dict[str, Any]:
        raw = self._raw_request(
            "POST",
            "/api/publish/edge/claim",
            {"worker_id": worker_id, "platforms": platforms or []},
        )
        return json.loads(raw.decode("utf-8"))

    def download_artifact(self, job_id: str, filename: str) -> bytes:
        safe_job = urllib.parse.quote(job_id, safe="")
        safe_file = urllib.parse.quote(filename, safe="")
        return self._raw_request("GET", f"/api/publish/jobs/{safe_job}/artifact/{safe_file}")

    def report_job(
        self,
        job_id: str,
        *,
        status: str,
        external_url: str = "",
        external_id: str = "",
        error_message: str = "",
    ) -> dict[str, Any]:
        raw = self._raw_request(
            "POST",
            "/api/publish/edge/report",
            {
                "job_id": job_id,
                "status": status,
                "external_url": external_url,
                "external_id": external_id,
                "error_message": error_message,
            },
        )
        return json.loads(raw.decode("utf-8"))


def _safe_filename(name: str) -> str | None:
    clean = Path(str(name or "")).name
    if not clean or clean != name or clean in (".", ".."):
        return None
    return clean


def _format_copy_text(job: dict[str, Any], manifest: dict[str, Any]) -> str:
    payload = manifest.get("payload") or job.get("payload") or {}
    lines = [
        f"Job ID: {job.get('id', '')}",
        f"Platform: {job.get('platform', '')}",
        f"Creator URL: {manifest.get('creator_url') or CREATOR_URLS.get(job.get('platform', ''), '')}",
        "",
        "=== TITLE ===",
        str(payload.get("title") or job.get("title") or ""),
        "",
        "=== BODY / SCRIPT ===",
        str(payload.get("body") or ""),
    ]
    tags = payload.get("hashtags") or []
    if tags:
        lines.extend(["", "=== HASHTAGS ===", " ".join(str(t) for t in tags)])
    return "\n".join(lines).strip() + "\n"


def _open_local_folder(path: Path) -> None:
    try:
        system = sys_platform.system()
        if system == "Darwin":
            subprocess.Popen(["open", str(path)])
        elif system == "Windows":
            os.startfile(str(path))  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["xdg-open", str(path)])
    except Exception:
        pass


def process_one_cycle(
    client: EdgeWorkerClient,
    *,
    worker_id: str,
    work_dir: Path,
    platforms: list[str] | None = None,
    open_browser: bool = False,
    interactive: bool = False,
) -> dict[str, Any] | None:
    """Poll once, stage artifacts locally, and report status back to the server."""
    claimed = client.claim_job(worker_id, platforms=platforms)
    job = claimed.get("job")
    if not job:
        return None

    job_id = str(job["id"])
    job_dir = (work_dir / job_id).resolve()
    job_dir.mkdir(parents=True, exist_ok=True)

    try:
        manifest_raw = client.download_artifact(job_id, "handoff_manifest.json")
        (job_dir / "handoff_manifest.json").write_bytes(manifest_raw)
        manifest = json.loads(manifest_raw.decode("utf-8"))

        downloaded: list[str] = []
        for fname in manifest.get("files") or []:
            safe_name = _safe_filename(fname)
            if not safe_name:
                continue
            dest = (job_dir / safe_name).resolve()
            if not dest.is_relative_to(job_dir):
                continue
            dest.write_bytes(client.download_artifact(job_id, safe_name))
            downloaded.append(safe_name)

        copy_txt = job_dir / "copy_text.txt"
        copy_txt.write_text(_format_copy_text(job, manifest), encoding="utf-8")

        creator_url = str(manifest.get("creator_url") or CREATOR_URLS.get(job.get("platform", ""), ""))
        print(f"[edge-worker] Staged {job_id} ({job.get('platform')}) -> {job_dir}")
        print(f"[edge-worker] Files: {', '.join(downloaded) if downloaded else '(text only)'}")
        print(f"[edge-worker] Creator URL: {creator_url}")

        if open_browser:
            _open_local_folder(job_dir)
            if creator_url:
                webbrowser.open(creator_url)

        if interactive:
            ans = input("Action: [p] Mark published / [w] Awaiting confirm (default) / [f] Failed > ").strip().lower()
            if ans == "p":
                ext_url = input("Optional published URL: ").strip()
                rep = client.report_job(job_id, status="published", external_url=ext_url)
                return {"job_id": job_id, "status": "published", "dir": str(job_dir), "files": downloaded, "report": rep}
            if ans == "f":
                err = input("Failure reason: ").strip() or "Marked failed by operator"
                rep = client.report_job(job_id, status="failed", error_message=err)
                return {"job_id": job_id, "status": "failed", "dir": str(job_dir), "files": downloaded, "report": rep}

        rep = client.report_job(job_id, status="awaiting_confirm")
        return {"job_id": job_id, "status": "awaiting_confirm", "dir": str(job_dir), "files": downloaded, "report": rep}
    except Exception as exc:
        try:
            client.report_job(job_id, status="failed", error_message=f"Edge worker error: {exc}")
        except Exception:
            pass
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Residential-IP Edge Publisher Worker for social-ops-agent")
    parser.add_argument("--server", default=os.environ.get("SOA_SERVER_URL", "http://127.0.0.1:8787"))
    parser.add_argument("--token", default=os.environ.get("SOA_EDGE_WORKER_TOKEN", ""))
    parser.add_argument("--worker-id", default=os.environ.get("SOA_EDGE_WORKER_ID", socket.gethostname()))
    parser.add_argument("--platforms", default="xiaohongshu,douyin", help="Comma-separated platforms to claim")
    parser.add_argument("--work-dir", default="./edge_jobs", help="Local folder to stage downloaded assets")
    parser.add_argument("--poll-interval", type=int, default=15, help="Seconds between polls")
    parser.add_argument("--once", action="store_true", help="Poll once and exit")
    parser.add_argument("--open-browser", action="store_true", help="Open staged folder and creator URL locally")
    parser.add_argument("--interactive", action="store_true", help="Prompt in terminal to confirm published/failed")
    args = parser.parse_args(argv)

    plats = [p.strip().lower() for p in args.platforms.split(",") if p.strip()]
    client = EdgeWorkerClient(args.server, token=args.token)
    work_dir = Path(args.work_dir).expanduser().resolve()
    work_dir.mkdir(parents=True, exist_ok=True)

    print(f"[edge-worker] Starting worker={args.worker_id} server={args.server} platforms={plats or ['all']}")
    while True:
        try:
            res = process_one_cycle(
                client,
                worker_id=args.worker_id,
                work_dir=work_dir,
                platforms=plats,
                open_browser=args.open_browser,
                interactive=args.interactive,
            )
            if res is None and args.once:
                print("[edge-worker] No queued edge_worker jobs.")
                return 0
            if res is not None and args.once:
                return 0
        except urllib.error.HTTPError as exc:
            print(f"[edge-worker] HTTP {exc.code}: {exc.reason}", file=sys.stderr)
            if args.once:
                return 1
        except Exception as exc:
            print(f"[edge-worker] Error: {exc}", file=sys.stderr)
            if args.once:
                return 1
        time.sleep(max(2, args.poll_interval))


if __name__ == "__main__":
    raise SystemExit(main())
