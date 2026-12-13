#!/usr/bin/env python3
"""Automated sanitized backup script for all registered social-ops-agent workspaces (stdlib only).

Exports sanitized ZIP backups (excluding secrets & accounts.local.yaml) for every
workspace into `<out-dir>/<YYYY-MM-DD>/` and prunes dated folders older than `--keep-days`.

Example cron (daily at 03:30):
    30 3 * * * cd /opt/social-ops-agent && python3 scripts/backup_workspaces.py --out-dir ./backups --keep-days 14
"""

from __future__ import annotations

import argparse
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core import workspaces  # noqa: E402


def run_backup(out_dir: Path, *, keep_days: int = 14, today: str | None = None) -> dict[str, object]:
    today_dt = datetime.strptime(today, "%Y-%m-%d") if today else datetime.now()
    date_folder = today_dt.strftime("%Y-%m-%d")
    dest_dir = out_dir.resolve() / date_folder
    dest_dir.mkdir(parents=True, exist_ok=True)

    reg = workspaces.list_workspaces()
    exported: list[str] = []
    for entry in reg.get("workspaces") or []:
        slug = str(entry.get("slug") or "default")
        filename, zip_bytes = workspaces.export_workspace_zip(slug)
        target = dest_dir / filename
        target.write_bytes(zip_bytes)
        exported.append(str(target))

    pruned: list[str] = []
    cutoff = (today_dt - timedelta(days=max(1, int(keep_days)))).strftime("%Y-%m-%d")
    if out_dir.exists():
        for child in sorted(out_dir.iterdir()):
            if child.is_dir() and len(child.name) == 10 and child.name < cutoff:
                try:
                    datetime.strptime(child.name, "%Y-%m-%d")
                except ValueError:
                    continue
                shutil.rmtree(child, ignore_errors=True)
                pruned.append(child.name)

    return {"ok": True, "date": date_folder, "exported": exported, "pruned": pruned}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export sanitized ZIP backups for all workspaces")
    parser.add_argument("--out-dir", default="./backups", help="Directory to store dated backup folders")
    parser.add_argument("--keep-days", type=int, default=14, help="Retention days for dated backup folders")
    args = parser.parse_args(argv)
    res = run_backup(Path(args.out_dir), keep_days=args.keep_days)
    print(f"[backup] date={res['date']} exported={len(res['exported'])} pruned={len(res['pruned'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
