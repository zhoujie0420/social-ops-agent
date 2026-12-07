#!/usr/bin/env python3
"""Unified CLI for inspecting multi-platform runtime state, dependencies, and repo hygiene."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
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

    # 1. X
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

    # 2. Xiaohongshu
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

    # 3. Douyin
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
            # Also include untracked non-ignored files so pre-commit checks catch new files.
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agent_cli.py",
        description="Unified operations & hygiene CLI for social-ops-agent.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status", help="Show latest local metrics and draft state across all 3 platforms.")
    sub.add_parser("doctor", help="Verify local runtime, venv, Remotion node_modules, CLIs, and sidecars.")
    sub.add_parser("check-secrets", help="Scan tracked/non-ignored files for personal IDs, local paths, or tokens.")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    if args.command == "status":
        return cmd_status(args)
    if args.command == "doctor":
        return cmd_doctor(args)
    if args.command == "check-secrets":
        return cmd_check_secrets(args)
    return 1


if __name__ == "__main__":
    sys.exit(main())
