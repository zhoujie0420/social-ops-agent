#!/usr/bin/env python3
"""Zero-dependency end-to-end HTTP smoke test CLI for local / Docker / VPS / PostgreSQL stacks.

Usage:
    # Verify a live deployment (Docker Compose, Nginx, VPS, or local server)
    python3 scripts/smoke_stack.py --url http://127.0.0.1:8787

    # Authenticate first when RBAC auth is enabled
    python3 scripts/smoke_stack.py --url https://ops.example.com --username admin --password "$SOA_ADMIN_PASSWORD"

    # Run a self-contained ephemeral Demo-mode smoke test (great for CI)
    python3 scripts/smoke_stack.py --self-test --json
"""

from __future__ import annotations

import argparse
import http.cookiejar
import json
import sys
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _build_opener() -> urllib.request.OpenerDirector:
    jar = http.cookiejar.CookieJar()
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        urllib.request.HTTPCookieProcessor(jar),
    )


def run_smoke_suite(
    base_url: str,
    *,
    username: str = "",
    password: str = "",
    workspace: str = "",
    timeout: float = 8.0,
) -> dict[str, Any]:
    base = base_url.rstrip("/")
    opener = _build_opener()
    extra_headers: dict[str, str] = {}
    if workspace.strip():
        extra_headers["X-SOA-Workspace"] = workspace.strip()

    checks: list[dict[str, Any]] = []

    def record(name: str, ok: bool, detail: str) -> None:
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    def req_json(method: str, path: str, payload: dict[str, Any] | None = None) -> tuple[int, Any]:
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {**extra_headers}
        if data is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(f"{base}{path}", data=data, headers=headers, method=method)
        try:
            with opener.open(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                return resp.status, json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
            try:
                body = json.loads(raw) if raw else {}
            except Exception:
                body = {"raw": raw[:200]}
            return exc.code, body

    def req_text(path: str) -> tuple[int, str]:
        req = urllib.request.Request(f"{base}{path}", headers=extra_headers, method="GET")
        try:
            with opener.open(req, timeout=timeout) as resp:
                return resp.status, resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            return exc.code, ""

    # 1. Health & backend metadata
    st, health = req_json("GET", "/health")
    record(
        "health",
        st == 200 and bool(health.get("ok")),
        f"HTTP {st} v={health.get('version')} db={health.get('db_backend')} demo={health.get('demo_mode')}",
    )

    # 2. Optional RBAC login
    if username and password:
        st_l, body_l = req_json("POST", "/api/auth/login", {"username": username, "password": password})
        record("auth_login", st_l == 200 and bool(body_l.get("ok")), f"HTTP {st_l} user={username}")

    # 3. Static Workbench assets (HTML + modular JS)
    for asset_path in ("/", "/static/draft_recovery.js", "/static/app.js", "/static/calendar_ui.js", "/static/workspaces_ui.js", "/static/commercial_ui.js"):
        st_a, txt = req_text(asset_path)
        record(f"static:{asset_path}", st_a == 200 and len(txt) > 100, f"HTTP {st_a} ({len(txt)} chars)")

    # 4. Core read APIs across all route modules
    read_endpoints = (
        "/api/branding",
        "/api/auth/status",
        "/api/overview",
        "/api/workspaces",
        "/api/workspaces/summary",
        "/api/calendar",
        "/api/publish/status",
        "/api/publish/overseas/status",
        "/api/render/jobs",
        "/api/plugins",
        "/api/assets",
    )
    for ep in read_endpoints:
        st_e, body_e = req_json("GET", ep)
        ok_e = st_e == 200 and isinstance(body_e, dict)
        record(f"get:{ep}", ok_e, f"HTTP {st_e}")

    # 5. Safe read-only POST checks (compliance + overseas dry_run)
    st_c, body_c = req_json("POST", "/api/compliance/check", {"platform": "x", "text": "Clean macro liquidity note."})
    record("post:/api/compliance/check", st_c == 200 and "passed" in body_c, f"HTTP {st_c} passed={body_c.get('passed')}")

    st_ov, body_ov = req_json(
        "POST",
        "/api/publish/overseas/dispatch",
        {"platform": "youtube_shorts", "title": "Smoke Test Clip", "dry_run": True},
    )
    record("post:/api/publish/overseas/dispatch(dry_run)", st_ov == 200 and bool(body_ov.get("ok")), f"HTTP {st_ov}")

    passed = sum(1 for c in checks if c["ok"])
    return {
        "ok": passed == len(checks),
        "base_url": base,
        "passed": passed,
        "total": len(checks),
        "checks": checks,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="End-to-end HTTP smoke check for social-ops-agent deployments.")
    parser.add_argument("--url", default="http://127.0.0.1:8787", help="Target Workbench base URL")
    parser.add_argument("--username", default="", help="Optional RBAC username")
    parser.add_argument("--password", default="", help="Optional RBAC password")
    parser.add_argument("--workspace", default="", help="Optional X-SOA-Workspace header slug")
    parser.add_argument("--self-test", action="store_true", help="Spawn an ephemeral Demo server locally and run smoke checks")
    parser.add_argument("--json", action="store_true", help="Print JSON summary")
    args = parser.parse_args(argv)

    if args.self_test:
        from web import server

        orig_demo = server.FORCE_DEMO_MODE
        server.FORCE_DEMO_MODE = True
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.WorkbenchHandler)
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        try:
            res = run_smoke_suite(f"http://127.0.0.1:{port}", workspace=args.workspace)
        finally:
            httpd.shutdown()
            httpd.server_close()
            server.FORCE_DEMO_MODE = orig_demo
    else:
        res = run_smoke_suite(
            args.url,
            username=args.username,
            password=args.password,
            workspace=args.workspace,
        )

    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        for c in res["checks"]:
            tag = "PASS" if c["ok"] else "FAIL"
            print(f"[{tag}] {c['check']}: {c['detail']}")
        print(f"\nSmoke summary: {res['passed']}/{res['total']} passed ({res['base_url']})")

    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
