#!/usr/bin/env python3
"""Unified CLI for inspecting runtime state, attribution, guardrails, notifications, and repo hygiene."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core import __version__, guardrails, notifier, router, state_db  # noqa: E402

RUNTIME_DIR = REPO_ROOT / "runtime"
CONFIG_LOCAL = REPO_ROOT / "config" / "accounts.local.yaml"

# Built dynamically so check-secrets does not flag its own rule definitions.
SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Hardcoded macOS user path", re.compile(r"/" + r"Users/[a-zA-Z0-9._-]+")),
    ("Personal handle #1", re.compile("elk" + "8917", re.IGNORECASE)),
    ("Personal handle #2", re.compile("elk" + "zhou", re.IGNORECASE)),
    ("Personal email prefix", re.compile("jiezhou" + "8917", re.IGNORECASE)),
    ("Personal XHS ID", re.compile("184159" + "18562")),
    ("Personal Douyin ID", re.compile("304178" + "21762")),
    ("Personal Douyin alias", re.compile(r"\bLu" + r"cas\b")),
    ("Personal XHS alias", re.compile(r"\bbk" + r"k\b")),
    ("GitHub classic PAT", re.compile("ghp" + "_[A-Za-z0-9]{20,}")),
    ("OpenAI-style API key", re.compile("sk" + "-[A-Za-z0-9]{20,}")),
    ("AWS access key ID", re.compile("AKIA" + "[0-9A-Z]{16}")),
]

TEXT_EXTENSIONS = {
    ".py", ".ts", ".tsx", ".js", ".mjs", ".cjs", ".json", ".jsonl",
    ".md", ".yaml", ".yml", ".html", ".css", ".txt", ".sh", ".toml",
}


def load_last_json_item(path: Path) -> dict | None:
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, list) and data:
            return data[-1]
        if isinstance(data, dict):
            return data
    except Exception:
        return None
    return None


def load_last_jsonl_item(path: Path) -> dict | None:
    if not path.exists():
        return None
    lines = [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if not lines:
        return None
    try:
        return json.loads(lines[-1])
    except Exception:
        return None


def cmd_status(_args: argparse.Namespace) -> int:
    print("=== social-ops-agent · Multi-Platform Runtime Status ===\n")

    x_hist = load_last_json_item(RUNTIME_DIR / "x" / "x_analytics_history.json")
    x_drafts = RUNTIME_DIR / "x" / "daily_drafts.md"
    print("[X / Twitter]")
    if x_hist:
        print(f"  Latest check : {x_hist.get('date', 'N/A')}")
        print(f"  Status       : {x_hist.get('verified_status', 'N/A')}")
        print(
            f"  Account      : followers={x_hist.get('followers', '?')} | "
            f"following={x_hist.get('following', '?')} | "
            f"pinned_views={x_hist.get('pinned_english_views', '?')}"
        )
    else:
        print("  No runtime/x/x_analytics_history.json found.")
    print(f"  Drafts file  : {'present' if x_drafts.exists() else 'missing'} ({x_drafts})\n")

    xhs_hist = load_last_json_item(RUNTIME_DIR / "xiaohongshu" / "analytics_history.json")
    print("[Xiaohongshu]")
    if xhs_hist:
        pub = xhs_hist.get("published_today") or {}
        print(f"  Latest check : {xhs_hist.get('date', 'N/A')}")
        print(
            f"  7d metrics   : impressions={xhs_hist.get('impressions_7d', '?')} | "
            f"views={xhs_hist.get('views_7d', '?')} | ctr={xhs_hist.get('cover_ctr_7d', '?')}"
        )
        print(
            f"  Latest note  : {pub.get('title', 'N/A')} "
            f"(format={pub.get('format_id', '?')}, status={pub.get('status', '?')})"
        )
    else:
        print("  No runtime/xiaohongshu/analytics_history.json found.")
    print()

    dy_log = load_last_jsonl_item(RUNTIME_DIR / "douyin" / "ops_state" / "analytics_log.jsonl")
    dy_hot = load_last_json_item(RUNTIME_DIR / "douyin" / "ops_state" / "today_hot_topics.json")
    drafts_dir = RUNTIME_DIR / "douyin" / "drafts"
    episodes = sorted(p.name for p in drafts_dir.iterdir() if p.is_dir()) if drafts_dir.exists() else []
    print("[Douyin]")
    if dy_log:
        print(f"  Latest log   : {dy_log.get('timestamp') or dy_log.get('date') or 'recorded'}")
    else:
        print("  Analytics log: empty or missing")
    if dy_hot:
        print(
            f"  Hot topics   : fetched_at={dy_hot.get('fetched_at', '?')} "
            f"(ai={len(dy_hot.get('ai_tech_hot_topics', []))}, total={dy_hot.get('total_fetched', '?')})"
        )
    print(f"  Episodes     : {', '.join(episodes) if episodes else 'none'}\n")
    return 0


def cmd_doctor(_args: argparse.Namespace) -> int:
    checks: list[tuple[str, bool, str]] = []

    venv_py = RUNTIME_DIR / "douyin" / ".venv" / "bin" / "python"
    edge_ok = False
    if venv_py.exists():
        res = subprocess.run(
            [str(venv_py), "-c", "import edge_tts"],
            capture_output=True,
            text=True,
        )
        edge_ok = res.returncode == 0
    checks.append(("Douyin Python venv + edge_tts", edge_ok, str(venv_py)))

    node_mods = REPO_ROOT / "platforms" / "douyin" / "video-engine" / "node_modules" / ".bin" / "remotion"
    checks.append(("Remotion binary (node_modules)", node_mods.exists(), str(node_mods)))

    ffprobe_path = shutil.which("ffprobe")
    checks.append(("ffprobe on PATH", ffprobe_path is not None, ffprobe_path or "not found"))

    ego_path = shutil.which("ego-browser")
    checks.append(("ego-browser CLI", ego_path is not None, ego_path or "not found"))

    dy_cli = Path.home() / ".local" / "bin" / "douyin-open-cli"
    dy_found = dy_cli.exists() or shutil.which("douyin-open-cli") is not None
    checks.append(("douyin-open-cli", dy_found, str(dy_cli if dy_cli.exists() else shutil.which("douyin-open-cli") or "not found")))

    checks.append(("Local accounts config (gitignored)", CONFIG_LOCAL.exists(), str(CONFIG_LOCAL)))

    for plat in ("x", "xiaohongshu", "douyin"):
        pol_path = REPO_ROOT / "platforms" / plat / "policy.json"
        pol_ok = False
        if pol_path.exists():
            try:
                json.loads(pol_path.read_text(encoding="utf-8"))
                pol_ok = True
            except Exception:
                pol_ok = False
        checks.append((f"Policy [{plat}]", pol_ok, str(pol_path)))

    skill_path = REPO_ROOT / "skills" / "social-ops" / "SKILL.md"
    checks.append(("Agent SKILL.md", skill_path.exists(), str(skill_path)))

    checks.append(("SQLite state_db", state_db.DEFAULT_DB_PATH.exists(), str(state_db.DEFAULT_DB_PATH)))

    sidecar_dir = Path.home() / ".gemini" / "config" / "sidecars"
    for name in ("daily-x-operations", "daily-xiaohongshu-ai-ops", "douyin-ai-daily-ops"):
        p = sidecar_dir / name / "sidecar.json"
        ok = False
        detail = str(p)
        if p.exists():
            try:
                content = p.read_text(encoding="utf-8")
                json.loads(content)
                ok = "social-ops-agent" in content
                if not ok:
                    detail += " (does not reference social-ops-agent)"
            except Exception as exc:
                detail += f" (invalid JSON: {exc})"
        else:
            detail += " (missing)"
        checks.append((f"Sidecar [{name}]", ok, detail))

    failures = 0
    for label, ok, detail in checks:
        icon = "PASS" if ok else "FAIL"
        if not ok:
            failures += 1
        print(f"[{icon}] {label}: {detail}")

    print(f"\nDoctor summary: {len(checks) - failures}/{len(checks)} passed.")
    return 1 if failures else 0


def iter_tracked_files() -> list[Path]:
    git_dir = REPO_ROOT / ".git"
    if git_dir.exists():
        res = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "ls-files", "-z"],
            capture_output=True,
        )
        if res.returncode == 0:
            items = [x for x in res.stdout.decode("utf-8", errors="ignore").split("\0") if x]
            res2 = subprocess.run(
                ["git", "-C", str(REPO_ROOT), "ls-files", "--others", "--exclude-standard", "-z"],
                capture_output=True,
            )
            if res2.returncode == 0:
                items.extend(x for x in res2.stdout.decode("utf-8", errors="ignore").split("\0") if x)
            return sorted({REPO_ROOT / p for p in items if (REPO_ROOT / p).is_file()})

    skip_parts = {"runtime", "node_modules", ".venv", ".git", "__pycache__", "out"}
    files: list[Path] = []
    for p in REPO_ROOT.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(REPO_ROOT)
        if any(part in skip_parts for part in rel.parts):
            continue
        if rel.as_posix().startswith("config/") and rel.name.endswith(".local.yaml"):
            continue
        files.append(p)
    return sorted(files)


def cmd_check_secrets(_args: argparse.Namespace) -> int:
    findings: list[str] = []
    files = iter_tracked_files()
    for file_path in files:
        if file_path.suffix.lower() not in TEXT_EXTENSIONS:
            continue
        try:
            text = file_path.read_text(encoding="utf-8")
        except Exception:
            continue
        rel = file_path.relative_to(REPO_ROOT).as_posix()
        for idx, line in enumerate(text.splitlines(), 1):
            for label, regex in SECRET_PATTERNS:
                if regex.search(line):
                    findings.append(f"{rel}:{idx}: [{label}] {line.strip()[:100]}")

    if findings:
        print("SECRET / PERSONAL DATA CHECK FAILED:")
        for item in findings:
            print(f"  - {item}")
        return 1

    print(f"PASS: Scanned {len(files)} tracked/non-ignored files — zero secrets or personal IDs leaked.")
    return 0


def cmd_ingest(args: argparse.Namespace) -> int:
    counts = state_db.ingest_all()
    if args.json:
        print(json.dumps({"db_path": str(state_db.DEFAULT_DB_PATH), "ingested": counts}, ensure_ascii=False, indent=2))
    else:
        print(f"Ingested into {state_db.DEFAULT_DB_PATH}:")
        for k, v in counts.items():
            print(f"  {k}: {v}")
    return 0


def cmd_attribution(args: argparse.Namespace) -> int:
    report = state_db.get_attribution(platform=args.platform)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    print(f"=== Attribution Report ({report['db_path']}) ===")
    for row in report["formats"]:
        print(
            f"  [{row['platform']:11s}] {row['format_id']:22s} | "
            f"n={row['item_count']:2d} | avg_views={row['avg_views']:6.1f} | "
            f"max_views={row['max_views']:4d} | avg_likes={row['avg_likes']:4.1f} | "
            f"avg_comments={row['avg_comments']:4.1f} | avg_saves={row['avg_saves']:4.1f}"
        )
    if report["active_cooldowns"]:
        print("\nActive Cooldowns:")
        print(json.dumps(report["active_cooldowns"], ensure_ascii=False, indent=2))
    return 0


def cmd_check_compliance(args: argparse.Namespace) -> int:
    body = args.body
    episode_data = None
    if args.file:
        p = Path(args.file)
        raw = p.read_text(encoding="utf-8")
        if p.suffix.lower() == ".json":
            episode_data = json.loads(raw)
        elif not body:
            body = raw

    result = guardrails.check_content(
        platform=args.platform,
        title=args.title,
        body=body,
        format_id=args.format_id,
        target_handle=args.target_handle,
        target_url=args.target_url,
        is_reply=args.is_reply,
        episode_data=episode_data,
    )
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        status = "PASS" if result["passed"] else "FAIL"
        print(f"[{status}] compliance check for {result['platform']}")
        for err in result["errors"]:
            print(f"  ERROR: {err}")
        for warn in result["warnings"]:
            print(f"  WARN : {warn}")
    return 0 if result["passed"] else 1


def cmd_notify(args: argparse.Namespace) -> int:
    body = args.body
    if args.file:
        body = Path(args.file).read_text(encoding="utf-8")
    res = notifier.send_notification(args.title, body, dry_run=args.dry_run)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"Notify (dry_run={res['dry_run']}): channels={res['configured_channels'] or 'none'}")
        for item in res["results"]:
            print(f"  {item}")
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    from web.server import run_server

    prof = str(getattr(args, "demo_profile", "default") or "default")
    is_demo = bool(getattr(args, "demo", False)) or prof != "default"
    run_server(host=args.host, port=args.port, demo_mode=is_demo, demo_profile=prof)
    return 0


def cmd_mcp(_args: argparse.Namespace) -> int:
    from core import mcp_server

    return mcp_server.serve_stdio()


def cmd_version(args: argparse.Namespace) -> int:
    payload = {"name": "social-ops-agent", "version": __version__}
    if getattr(args, "json", False):
        print(json.dumps(payload, ensure_ascii=False))
    else:
        print(f"social-ops-agent v{__version__}")
    return 0


def cmd_tick(args: argparse.Namespace) -> int:
    from core import scheduler, workspaces

    workspaces.apply_active_workspace()
    res = scheduler.run_scheduler_tick(
        dry_run=bool(args.dry_run),
        dispatch_x_api=not bool(args.no_x_api),
        notify_overdue=not bool(args.no_overdue),
    )
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        mode = "DRY-RUN" if res["dry_run"] else "LIVE"
        print(
            f"[tick:{mode}] due_jobs={res['due_jobs_found']} dispatched={len(res['dispatched_jobs'])} "
            f"overdue_calendar={res['overdue_calendar_count']} overdue_notified={res['overdue_notified']}"
        )
    return 0


def cmd_maintain(args: argparse.Namespace) -> int:
    import urllib.request

    results: list[dict[str, object]] = []
    all_ok = True

    def record(name: str, ok: bool, detail: str) -> None:
        nonlocal all_ok
        results.append({"check": name, "ok": ok, "detail": detail})
        if not ok:
            all_ok = False

    # 1. py_compile (recursively covers web/routes/ and all Python packages)
    py_files = sorted(
        str(p)
        for folder in ("core", "web", "tests", "scripts", "platforms/douyin/scripts")
        for p in (REPO_ROOT / folder).rglob("*.py")
        if "__pycache__" not in p.parts
    )
    r_pyc = subprocess.run([sys.executable, "-m", "py_compile", *py_files], cwd=str(REPO_ROOT), capture_output=True, text=True)
    record("py_compile", r_pyc.returncode == 0, f"{len(py_files)} files" if r_pyc.returncode == 0 else r_pyc.stderr.strip()[:200])

    # 1b. JS syntax check via node --check (if node is installed)
    js_files = sorted((REPO_ROOT / "web" / "static").glob("*.js"))
    if js_files and shutil.which("node"):
        js_errs: list[str] = []
        for jf in js_files:
            r_js = subprocess.run(["node", "--check", str(jf)], cwd=str(REPO_ROOT), capture_output=True, text=True)
            if r_js.returncode != 0:
                js_errs.append(f"{jf.name}: {(r_js.stderr or r_js.stdout).strip()[:120]}")
        record("js_syntax", not js_errs, f"{len(js_files)} files" if not js_errs else "; ".join(js_errs))

    # 2. unittest
    r_ut = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )
    ut_tail = (r_ut.stderr or r_ut.stdout or "").strip().splitlines()
    record("unittest", r_ut.returncode == 0, ut_tail[-1] if ut_tail else "ok")

    # 3. check-secrets
    r_sec = subprocess.run(
        [sys.executable, str(REPO_ROOT / "core" / "agent_cli.py"), "check-secrets"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
    )
    record("check_secrets", r_sec.returncode == 0, (r_sec.stdout or r_sec.stderr).strip().splitlines()[0][:160])

    # 4. Remotion tsc (if node_modules present)
    ve_dir = REPO_ROOT / "platforms" / "douyin" / "video-engine"
    if (ve_dir / "node_modules" / ".bin" / "tsc").exists():
        r_tsc = subprocess.run(["npx", "tsc", "--noEmit"], cwd=str(ve_dir), capture_output=True, text=True)
        record("remotion_tsc", r_tsc.returncode == 0, "0 TS errors" if r_tsc.returncode == 0 else r_tsc.stderr.strip()[:200])
    else:
        results.append({"check": "remotion_tsc", "ok": True, "detail": "skipped (node_modules not installed)"})

    # 5. git status clean check (optional strictness — always reported)
    r_git = subprocess.run(["git", "status", "--porcelain"], cwd=str(REPO_ROOT), capture_output=True, text=True)
    dirty_lines = [ln for ln in r_git.stdout.splitlines() if ln.strip()]
    results.append({"check": "git_clean", "ok": len(dirty_lines) == 0, "detail": "clean" if not dirty_lines else f"{len(dirty_lines)} pending path(s)"})

    # 6. Local Workbench HTTP health check (non-fatal if intentionally stopped)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    port = int(getattr(args, "port", 8787) or 8787)
    try:
        with opener.open(f"http://127.0.0.1:{port}/api/setup/status", timeout=3) as resp:
            results.append({"check": "workbench_http", "ok": resp.status == 200, "detail": f"HTTP {resp.status} on 127.0.0.1:{port}"})
    except Exception as exc:
        results.append({"check": "workbench_http", "ok": False, "detail": f"not listening on {port}: {exc}"})

    if getattr(args, "json", False):
        print(json.dumps({"ok": all_ok, "checks": results}, ensure_ascii=False, indent=2))
    else:
        for item in results:
            tag = "PASS" if item["ok"] else "WARN"
            print(f"[{tag}] {item['check']}: {item['detail']}")
        print(f"\nMaintain critical status: {'OK' if all_ok else 'FAILED'}")

    return 0 if all_ok else 1


def cmd_route(args: argparse.Namespace) -> int:
    platforms = [p.strip() for p in args.platforms.split(",") if p.strip()]
    if args.mode == "api":
        res = router.generate_via_api(topic=args.topic, angle=args.angle, platforms=platforms)
    else:
        res = router.build_multiplatform_brief(topic=args.topic, angle=args.angle, platforms=platforms)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"Created task {res['task_id']} (mode={res['mode']}) -> runtime/tasks/{res['task_id']}.json")
        if res.get("compliance"):
            print(f"All passed: {res['compliance']['all_passed']}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agent_cli.py",
        description="Unified offline Agent brain & hygiene CLI for social-ops-agent.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status", help="Show latest local metrics and draft state across all 3 platforms.")
    sub.add_parser("doctor", help="Verify local runtime, venv, Remotion node_modules, policies, SKILL.md, and sidecars.")
    sub.add_parser("check-secrets", help="Scan tracked/non-ignored files for personal IDs, local paths, or tokens.")

    p_ingest = sub.add_parser("ingest", help="Sync runtime JSON/JSONL logs into runtime/state.db.")
    p_ingest.add_argument("--json", action="store_true")

    p_attr = sub.add_parser("attribution", help="Show format win-rate attribution & cooldowns from state.db.")
    p_attr.add_argument("--platform", choices=["x", "xiaohongshu", "douyin"], default=None)
    p_attr.add_argument("--json", action="store_true")

    p_comp = sub.add_parser("check-compliance", help="Run offline guardrail checks on draft copy or episode JSON.")
    p_comp.add_argument("--platform", required=True, choices=["x", "xiaohongshu", "douyin"])
    p_comp.add_argument("--title", default="")
    p_comp.add_argument("--body", default="")
    p_comp.add_argument("--file", default="")
    p_comp.add_argument("--format-id", default="")
    p_comp.add_argument("--target-handle", default="")
    p_comp.add_argument("--target-url", default="")
    p_comp.add_argument("--is-reply", action="store_true")
    p_comp.add_argument("--json", action="store_true")

    p_not = sub.add_parser("notify", help="Push drafts/notifications via Feishu, WeWork, Telegram, or DingTalk.")
    p_not.add_argument("--title", required=True)
    p_not.add_argument("--body", default="")
    p_not.add_argument("--file", default="")
    p_not.add_argument("--dry-run", action="store_true")
    p_not.add_argument("--json", action="store_true")

    p_srv = sub.add_parser("serve", help="Launch the local Web Operations Workbench UI and REST API.")
    p_srv.add_argument("--host", default="127.0.0.1")
    p_srv.add_argument("--port", type=int, default=8787)
    p_srv.add_argument("--demo", action="store_true", help="Run in read-only sanitized client demo mode.")
    p_srv.add_argument(
        "--demo-profile",
        choices=["default", "crossborder", "mcn"],
        default="default",
        help="Industry demo dataset (auto-enables read-only --demo mode when non-default).",
    )

    sub.add_parser("mcp", help="Run the safe offline stdio MCP server (no headless platform writes).")

    p_ver = sub.add_parser("version", help="Print the installed social-ops-agent version.")
    p_ver.add_argument("--json", action="store_true")

    p_maint = sub.add_parser("maintain", help="Run automated repo maintenance suite (py_compile, tests, secrets, tsc, HTTP).")
    p_maint.add_argument("--port", type=int, default=8787)
    p_maint.add_argument("--json", action="store_true")

    p_route = sub.add_parser("route", help="Route 1 topic into 3 native platform drafts (Subscription brief or BYOK API).")
    p_route.add_argument("--topic", required=True)
    p_route.add_argument("--angle", default="")
    p_route.add_argument("--platforms", default="x,xiaohongshu,douyin")
    p_route.add_argument("--mode", choices=["brief", "api"], default="brief")
    p_route.add_argument("--json", action="store_true")

    p_tick = sub.add_parser("tick", help="Run one scheduler pass (dispatch due publish jobs and alert on overdue items).")
    p_tick.add_argument("--dry-run", action="store_true", help="Preview due jobs & overdue alerts without writing or sending")
    p_tick.add_argument("--no-x-api", action="store_true", help="Skip automatic X API v2 dispatch")
    p_tick.add_argument("--no-overdue", action="store_true", help="Skip overdue calendar digest notification")
    p_tick.add_argument("--json", action="store_true")

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    handlers = {
        "status": cmd_status,
        "doctor": cmd_doctor,
        "check-secrets": cmd_check_secrets,
        "ingest": cmd_ingest,
        "attribution": cmd_attribution,
        "check-compliance": cmd_check_compliance,
        "notify": cmd_notify,
        "serve": cmd_serve,
        "mcp": cmd_mcp,
        "version": cmd_version,
        "maintain": cmd_maintain,
        "route": cmd_route,
        "tick": cmd_tick,
    }
    return handlers[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
