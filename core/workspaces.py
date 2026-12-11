#!/usr/bin/env python3
"""Multi-brand / multi-workspace runtime isolation manager (stdlib only)."""

from __future__ import annotations

import io
import json
import re
import shutil
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
BASE_RUNTIME_DIR = REPO_ROOT / "runtime"
DEFAULT_CONFIG_PATH = REPO_ROOT / "config" / "accounts.local.yaml"
EXAMPLE_CONFIG_PATH = REPO_ROOT / "config" / "accounts.example.yaml"
REGISTRY_PATH = BASE_RUNTIME_DIR / "workspaces.json"

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,31}$")


def get_workspace_paths(slug: str) -> tuple[Path, Path]:
    """Return `(runtime_dir, accounts_local_yaml_path)` for a workspace slug.

    `"default"` maps directly to `REPO_ROOT / "runtime"` and
    `REPO_ROOT / "config" / "accounts.local.yaml"` for full backward compatibility.
    """
    clean = (slug or "default").strip().lower()
    if clean == "default":
        return BASE_RUNTIME_DIR.resolve(), DEFAULT_CONFIG_PATH.resolve()
    ws_dir = (BASE_RUNTIME_DIR / "workspaces" / clean).resolve()
    return ws_dir, (ws_dir / "accounts.local.yaml").resolve()


def _default_registry() -> dict[str, Any]:
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    return {
        "active": "default",
        "workspaces": [
            {
                "slug": "default",
                "name": "默认工作区 (Default)",
                "description": "主账号矩阵运行时",
                "created_at": now,
            }
        ],
    }


def _load_registry() -> dict[str, Any]:
    if not REGISTRY_PATH.exists():
        return _default_registry()
    try:
        data = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return _default_registry()
    except Exception:
        return _default_registry()

    ws_list = data.get("workspaces")
    if not isinstance(ws_list, list):
        ws_list = []
    if not any(isinstance(w, dict) and w.get("slug") == "default" for w in ws_list):
        ws_list.insert(0, _default_registry()["workspaces"][0])
    active = str(data.get("active") or "default").strip().lower()
    if not any(isinstance(w, dict) and w.get("slug") == active for w in ws_list):
        active = "default"
    return {"active": active, "workspaces": ws_list}


def _save_registry(reg: dict[str, Any]) -> None:
    REGISTRY_PATH.parent.mkdir(parents=True, exist_ok=True)
    REGISTRY_PATH.write_text(json.dumps(reg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def list_workspaces() -> dict[str, Any]:
    """Return registered workspaces and currently active slug."""
    return _load_registry()


def create_workspace(slug: str, name: str, description: str = "") -> dict[str, Any]:
    """Create a new isolated brand workspace directory and register it."""
    clean_slug = (slug or "").strip().lower()
    clean_name = (name or "").strip() or clean_slug
    if clean_slug == "default" or not SLUG_RE.match(clean_slug):
        raise ValueError("Slug must match ^[a-z0-9][a-z0-9_-]{1,31}$ and cannot be 'default'.")

    reg = _load_registry()
    if any(w.get("slug") == clean_slug for w in reg["workspaces"]):
        raise ValueError(f"Workspace already exists: {clean_slug}")

    ws_runtime, ws_cfg = get_workspace_paths(clean_slug)
    for sub in ("x", "xiaohongshu", "douyin/drafts", "tasks"):
        (ws_runtime / sub).mkdir(parents=True, exist_ok=True)

    if not ws_cfg.exists():
        if EXAMPLE_CONFIG_PATH.exists():
            ws_cfg.write_text(EXAMPLE_CONFIG_PATH.read_text(encoding="utf-8"), encoding="utf-8")
        else:
            ws_cfg.write_text('browser:\n  profile: "Profile 2"\n', encoding="utf-8")

    entry = {
        "slug": clean_slug,
        "name": clean_name,
        "description": (description or "").strip() or "独立品牌运营工作区",
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    reg["workspaces"].append(entry)
    _save_registry(reg)
    return entry


def apply_workspace_paths(slug: str) -> tuple[Path, Path]:
    """Update runtime & config module globals across core modules and web.server."""
    ws_runtime, ws_cfg = get_workspace_paths(slug)
    ws_runtime.mkdir(parents=True, exist_ok=True)

    from core import notifier, renderer, router, state_db  # noqa: WPS433

    state_db.RUNTIME_DIR = ws_runtime
    state_db.DEFAULT_DB_PATH = ws_runtime / "state.db"

    router.RUNTIME_DIR = ws_runtime
    router.TASKS_DIR = ws_runtime / "tasks"
    router.LOCAL_CONFIG_PATH = ws_cfg

    renderer.RUNTIME_DIR = ws_runtime
    renderer.LOCAL_CONFIG_PATH = ws_cfg

    notifier.LOCAL_CONFIG_PATH = ws_cfg

    try:
        from web import server  # noqa: WPS433

        server.RUNTIME_ROOT = ws_runtime
        server.LOCAL_CONFIG_PATH = ws_cfg
    except Exception:
        pass

    return ws_runtime, ws_cfg


def switch_workspace(slug: str) -> dict[str, Any]:
    """Switch active workspace, apply module paths, and ensure SQLite DB exists."""
    clean = (slug or "default").strip().lower()
    reg = _load_registry()
    if not any(w.get("slug") == clean for w in reg["workspaces"]):
        raise ValueError(f"Workspace not found: {clean}")

    reg["active"] = clean
    _save_registry(reg)
    ws_runtime, _ = apply_workspace_paths(clean)

    from core import state_db  # noqa: WPS433

    if not (ws_runtime / "state.db").exists():
        if clean == "default":
            state_db.ingest_all()
        else:
            conn = state_db._connect(ws_runtime / "state.db")
            conn.close()

    return reg


def apply_active_workspace() -> str:
    """Apply the persisted active workspace on server startup."""
    reg = _load_registry()
    active = str(reg.get("active") or "default")
    apply_workspace_paths(active)
    return active


def delete_workspace(slug: str) -> dict[str, Any]:
    """Delete a non-default workspace directory and unregister it."""
    clean = (slug or "").strip().lower()
    if clean == "default" or not clean:
        raise ValueError("Cannot delete the 'default' workspace.")
    reg = _load_registry()
    before = len(reg["workspaces"])
    reg["workspaces"] = [w for w in reg["workspaces"] if w.get("slug") != clean]
    if len(reg["workspaces"]) == before:
        raise ValueError(f"Workspace not found: {clean}")

    ws_runtime, _ = get_workspace_paths(clean)
    target_parent = (BASE_RUNTIME_DIR / "workspaces").resolve()
    if ws_runtime.is_relative_to(target_parent) and ws_runtime.exists():
        shutil.rmtree(ws_runtime)

    if reg.get("active") == clean:
        reg["active"] = "default"
    _save_registry(reg)
    apply_workspace_paths(reg["active"])
    return reg


def export_workspace_zip(slug: str | None = None) -> tuple[str, bytes]:
    """Export a sanitized workspace backup ZIP (excludes secrets, accounts.local.yaml, and media binaries)."""
    reg = _load_registry()
    clean = (slug or reg.get("active") or "default").strip().lower()
    ws_runtime, _ = get_workspace_paths(clean)

    buf = io.BytesIO()
    included: list[str] = []
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        candidates: list[tuple[Path, str]] = [
            (ws_runtime / "state.db", "state.db"),
            (ws_runtime / "workspace_templates.json", "workspace_templates.json"),
            (ws_runtime / "x" / "current_draft.json", "x/current_draft.json"),
            (ws_runtime / "x" / "daily_drafts.md", "x/daily_drafts.md"),
            (ws_runtime / "xiaohongshu" / "current_draft.json", "xiaohongshu/current_draft.json"),
        ]
        tasks_dir = ws_runtime / "tasks"
        if tasks_dir.is_dir():
            for tf in sorted(tasks_dir.glob("*.json"))[-30:]:
                candidates.append((tf, f"tasks/{tf.name}"))
        dy_drafts = ws_runtime / "douyin" / "drafts"
        if dy_drafts.is_dir():
            for ep_file in sorted(dy_drafts.glob("*/episode.json")):
                candidates.append((ep_file, f"douyin/drafts/{ep_file.parent.name}/episode.json"))

        for src, arcname in candidates:
            if src.is_file() and src.name != "accounts.local.yaml":
                zf.write(src, arcname=arcname)
                included.append(arcname)

        manifest = {
            "workspace": clean,
            "exported_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "included_files": included,
            "excluded": ["accounts.local.yaml", ".env", ".venv", "*.mp4", "*.mp3", "*.wav"],
        }
        zf.writestr("workspace_manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")

    return f"{clean}-workspace-backup.zip", buf.getvalue()


def _presets_path() -> Path:
    from core import state_db  # noqa: WPS433

    return state_db.RUNTIME_DIR / "workspace_templates.json"


def list_presets() -> list[dict[str, Any]]:
    """List saved brand card/style presets for the active workspace."""
    path = _presets_path()
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def save_preset(name: str, platform: str, config: dict[str, Any]) -> list[dict[str, Any]]:
    """Create or update a named brand style preset in workspace_templates.json."""
    clean_name = (name or "").strip()
    clean_plat = (platform or "").strip().lower()
    if not clean_name:
        raise ValueError("Preset name is required")
    if clean_plat not in ("x", "xiaohongshu", "douyin"):
        raise ValueError(f"Invalid platform: {platform}")
    items = [p for p in list_presets() if not (p.get("name") == clean_name and p.get("platform") == clean_plat)]
    items.insert(
        0,
        {
            "name": clean_name,
            "platform": clean_plat,
            "config": config if isinstance(config, dict) else {},
            "updated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        },
    )
    path = _presets_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(items[:30], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return items[:30]


def delete_preset(name: str, platform: str) -> list[dict[str, Any]]:
    """Delete a saved preset by (name, platform)."""
    items = [p for p in list_presets() if not (p.get("name") == name and p.get("platform") == platform)]
    path = _presets_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return items
