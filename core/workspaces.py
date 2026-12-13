#!/usr/bin/env python3
"""Multi-brand / multi-workspace runtime isolation manager (stdlib only)."""

from __future__ import annotations

import io
import json
import re
import shutil
import sqlite3
import zipfile
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

REPO_ROOT = Path(__file__).resolve().parent.parent
BASE_RUNTIME_DIR = REPO_ROOT / "runtime"
DEFAULT_CONFIG_PATH = REPO_ROOT / "config" / "accounts.local.yaml"
EXAMPLE_CONFIG_PATH = REPO_ROOT / "config" / "accounts.example.yaml"
REGISTRY_PATH = BASE_RUNTIME_DIR / "workspaces.json"

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,31}$")
_REQUEST_WORKSPACE_CTX: ContextVar[str | None] = ContextVar("soa_request_workspace", default=None)


def get_request_workspace_slug() -> str | None:
    """Return the active request-scoped workspace slug if set via `workspace_context`, else None."""
    return _REQUEST_WORKSPACE_CTX.get()


def is_registered_workspace(slug: str) -> bool:
    clean = (slug or "").strip().lower()
    if not clean:
        return False
    reg = _load_registry()
    return any(w.get("slug") == clean for w in reg["workspaces"])


def get_current_workspace_slug() -> str:
    """Return request-scoped workspace slug if set, otherwise the persisted active workspace."""
    req = _REQUEST_WORKSPACE_CTX.get()
    if req:
        return req
    return str(_load_registry().get("active") or "default")


@contextmanager
def workspace_context(slug: str | None) -> Iterator[str | None]:
    """Bind a request-scoped workspace slug without mutating global module paths."""
    clean = (slug or "").strip().lower() or None
    if clean is None:
        yield None
        return
    if not is_registered_workspace(clean):
        raise ValueError(f"Workspace not found: {clean}")
    token = _REQUEST_WORKSPACE_CTX.set(clean)
    try:
        yield clean
    finally:
        _REQUEST_WORKSPACE_CTX.reset(token)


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
            (ws_runtime / "brand_kit.json", "brand_kit.json"),
            (ws_runtime / "plugins.json", "plugins.json"),
            (ws_runtime / "x" / "current_draft.json", "x/current_draft.json"),
            (ws_runtime / "x" / "daily_drafts.md", "x/daily_drafts.md"),
            (ws_runtime / "xiaohongshu" / "current_draft.json", "xiaohongshu/current_draft.json"),
        ]
        for plat in ("x", "xiaohongshu"):
            hist_dir = ws_runtime / plat / "history"
            if hist_dir.is_dir():
                for hf in sorted(hist_dir.glob("rev_*.json"))[-15:]:
                    candidates.append((hf, f"{plat}/history/{hf.name}"))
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


_RESTORE_ALLOWED_RE = re.compile(
    r"^(?:"
    r"state\.db"
    r"|workspace_templates\.json"
    r"|x/current_draft\.json"
    r"|x/daily_drafts\.md"
    r"|x/history/rev_[A-Za-z0-9_-]+\.json"
    r"|xiaohongshu/current_draft\.json"
    r"|xiaohongshu/history/rev_[A-Za-z0-9_-]+\.json"
    r"|tasks/[A-Za-z0-9_-]+\.json"
    r"|douyin/drafts/[A-Za-z0-9_-]+/episode\.json"
    r"|brand_kit\.json"
    r"|plugins\.json"
    r")$"
)


def import_workspace_zip(
    zip_bytes: bytes,
    *,
    target_slug: str | None = None,
    target_name: str | None = None,
    overwrite: bool = False,
) -> dict[str, Any]:
    """Safely restore a sanitized workspace backup ZIP into a new or existing workspace.

    Strictly whitelists non-secret runtime files, blocks path traversal / symlinks / zip bombs,
    and never writes accounts.local.yaml or executable files.
    """
    if not zip_bytes:
        raise ValueError("Backup ZIP payload is empty.")
    if len(zip_bytes) > 20 * 1024 * 1024:
        raise ValueError("Backup ZIP exceeds 20 MB safety limit.")

    try:
        zf = zipfile.ZipFile(io.BytesIO(zip_bytes), "r")
    except zipfile.BadZipFile as exc:
        raise ValueError("Invalid ZIP archive.") from exc

    with zf:
        infos = zf.infolist()
        if len(infos) > 500:
            raise ValueError("Backup ZIP contains too many entries (max 500).")

        total_uncompressed = 0
        manifest_slug = ""
        files_to_write: list[tuple[str, bytes]] = []
        skipped: list[str] = []

        for info in infos:
            if info.is_dir():
                continue
            name = info.filename.replace("\\", "/").lstrip("/")
            if ".." in Path(name).parts or name.startswith("/"):
                raise ValueError(f"Unsafe path in ZIP archive: {info.filename}")
            # Reject Unix symlinks (mode 0120000)
            unix_mode = info.external_attr >> 16
            if unix_mode and (unix_mode & 0o170000) == 0o120000:
                raise ValueError(f"Symlink entries are not allowed in backup ZIP: {info.filename}")

            total_uncompressed += info.file_size
            if total_uncompressed > 50 * 1024 * 1024:
                raise ValueError("Backup ZIP uncompressed payload exceeds 50 MB safety limit.")

            if name == "workspace_manifest.json":
                try:
                    m = json.loads(zf.read(info).decode("utf-8"))
                    if isinstance(m, dict) and isinstance(m.get("workspace"), str):
                        manifest_slug = m["workspace"].strip().lower()
                except Exception:
                    pass
                continue

            if not _RESTORE_ALLOWED_RE.match(name):
                skipped.append(name)
                continue

            data = zf.read(info)
            if name == "state.db" and not data.startswith(b"SQLite format 3\x00"):
                raise ValueError("Invalid state.db file inside backup ZIP (missing SQLite header).")
            if name.endswith(".json"):
                try:
                    json.loads(data.decode("utf-8"))
                except Exception as exc:
                    raise ValueError(f"Invalid JSON inside backup ZIP ({name}): {exc}") from exc

            files_to_write.append((name, data))

    if not files_to_write:
        raise ValueError("No restorable workspace files found in backup ZIP.")

    reg = _load_registry()
    desired_slug = (target_slug or "").strip().lower()
    if not desired_slug:
        base_candidate = manifest_slug if (manifest_slug and manifest_slug != "default" and SLUG_RE.match(manifest_slug)) else "restored"
        desired_slug = base_candidate
        idx = 2
        existing_slugs = {w.get("slug") for w in reg["workspaces"]}
        while desired_slug in existing_slugs:
            desired_slug = f"{base_candidate[:26]}-{idx}"
            idx += 1

    existing = next((w for w in reg["workspaces"] if w.get("slug") == desired_slug), None)
    created_new = False
    if existing:
        if not overwrite:
            raise ValueError(f"Workspace '{desired_slug}' already exists. Enable overwrite or choose a new slug.")
    else:
        create_workspace(
            slug=desired_slug,
            name=(target_name or "").strip() or f"已恢复：{desired_slug}",
            description="从脱敏备份 ZIP 恢复的工作区",
        )
        created_new = True

    ws_runtime, _ = get_workspace_paths(desired_slug)
    ws_runtime.mkdir(parents=True, exist_ok=True)
    restored_paths: list[str] = []
    for rel_name, raw_bytes in files_to_write:
        dest = (ws_runtime / rel_name).resolve()
        if not dest.is_relative_to(ws_runtime):
            raise ValueError(f"Unsafe target path: {rel_name}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw_bytes)
        restored_paths.append(rel_name)

    final_reg = switch_workspace(desired_slug)
    return {
        "ok": True,
        "slug": desired_slug,
        "created_new": created_new,
        "restored_count": len(restored_paths),
        "restored_files": restored_paths,
        "skipped_files": skipped,
        **final_reg,
    }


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


DEFAULT_BRAND_KIT = {
    "brand_name": "",
    "industry": "",
    "target_audience": "",
    "brand_voice": "",
    "product_facts": "",
    "forbidden_claims": "",
    "default_cta": "",
}


def _brand_kit_path(runtime_dir: Path | None = None) -> Path:
    if runtime_dir is not None:
        return runtime_dir / "brand_kit.json"
    from core import state_db  # noqa: WPS433

    return state_db.RUNTIME_DIR / "brand_kit.json"


def load_brand_kit(runtime_dir: Path | None = None) -> dict[str, Any]:
    path = _brand_kit_path(runtime_dir)
    kit = dict(DEFAULT_BRAND_KIT)
    if path.exists():
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                for k in DEFAULT_BRAND_KIT:
                    if isinstance(raw.get(k), str):
                        kit[k] = raw[k].strip()
        except Exception:
            pass
    kit["configured"] = any(bool(kit[k]) for k in ("brand_name", "brand_voice", "product_facts", "target_audience"))
    return kit


def save_brand_kit(updates: dict[str, Any], runtime_dir: Path | None = None) -> dict[str, Any]:
    cur = load_brand_kit(runtime_dir)
    payload: dict[str, str] = {}
    for k in DEFAULT_BRAND_KIT:
        if k in updates and updates[k] is not None:
            payload[k] = str(updates[k]).strip()[:2000]
        else:
            payload[k] = str(cur.get(k) or "")
    path = _brand_kit_path(runtime_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return load_brand_kit(runtime_dir)


def format_brand_kit_prompt_context(runtime_dir: Path | None = None) -> str:
    """Format active workspace Brand Kit as a compact prompt context block."""
    kit = load_brand_kit(runtime_dir)
    if not kit.get("configured"):
        return ""
    lines = ["## Active Brand Kit (Workspace Context)"]
    labels = [
        ("brand_name", "Brand Name"),
        ("industry", "Industry / Niche"),
        ("target_audience", "Target Audience"),
        ("brand_voice", "Brand Voice & Tone"),
        ("product_facts", "Key Product Facts & Differentiators"),
        ("forbidden_claims", "Brand Forbidden Claims"),
        ("default_cta", "Preferred Call-to-Action"),
    ]
    for key, label in labels:
        if kit.get(key):
            lines.append(f"- **{label}**: {kit[key]}")
    return "\n".join(lines)


def _count_workspace_drafts(ws_runtime: Path) -> int:
    count = 0
    if (ws_runtime / "x" / "current_draft.json").is_file():
        count += 1
    if (ws_runtime / "xiaohongshu" / "current_draft.json").is_file():
        count += 1
    dy_dir = ws_runtime / "douyin" / "drafts"
    if dy_dir.is_dir():
        for ep in dy_dir.iterdir():
            if ep.is_dir() and ((ep / "episode.json").is_file() or (ep / "script.json").is_file()):
                count += 1
    return count


def get_portfolio_health(*, today: str | None = None) -> dict[str, Any]:
    """Read-only portfolio health overview across all workspaces without switching active workspace."""
    reg = _load_registry()
    today_key = today or datetime.now().strftime("%Y-%m-%d")
    summaries: list[dict[str, Any]] = []

    for entry in reg.get("workspaces", []):
        slug = str(entry.get("slug") or "default")
        ws_runtime, _ = get_workspace_paths(slug)
        db_path = ws_runtime / "state.db"

        content_count = 0
        scheduled_count = 0
        published_count = 0
        upcoming_count = 0
        overdue_count = 0
        pending_approvals = 0
        pending_publish_jobs = 0
        last_activity = ""

        if db_path.is_file():
            try:
                with sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=2) as conn:
                    conn.row_factory = sqlite3.Row
                    tables = {
                        r[0]
                        for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
                    }
                    if "content_items" in tables:
                        rows = conn.execute(
                            "SELECT status, published_at, updated_at FROM content_items"
                        ).fetchall()
                        content_count = len(rows)
                        for r in rows:
                            st = str(r["status"] or "").lower()
                            upd = str(r["updated_at"] or "")
                            if upd > last_activity:
                                last_activity = upd
                            if st == "published":
                                published_count += 1
                            elif st == "scheduled":
                                scheduled_count += 1
                                dk = str(r["published_at"] or "")[:10]
                                if dk and dk < today_key:
                                    overdue_count += 1
                                else:
                                    upcoming_count += 1
                    if "approval_records" in tables:
                        row = conn.execute(
                            "SELECT COUNT(*), MAX(updated_at) FROM approval_records WHERE status = 'in_review'"
                        ).fetchone()
                        pending_approvals = int(row[0] or 0)
                        if row[1] and str(row[1]) > last_activity:
                            last_activity = str(row[1])
                    if "publish_jobs" in tables:
                        row = conn.execute(
                            "SELECT COUNT(*), MAX(updated_at) FROM publish_jobs WHERE status IN ('queued', 'awaiting_confirm')"
                        ).fetchone()
                        pending_publish_jobs = int(row[0] or 0)
                        if row[1] and str(row[1]) > last_activity:
                            last_activity = str(row[1])
            except sqlite3.Error:
                pass

        draft_count = _count_workspace_drafts(ws_runtime)
        brand_kit_ready = bool(load_brand_kit(ws_runtime).get("configured"))

        warnings: list[dict[str, str]] = []
        if overdue_count > 0:
            warnings.append({"code": "overdue_schedule", "label": f"{overdue_count} 条排期逾期", "target_view": "calendar"})
        if pending_approvals > 0:
            warnings.append({"code": "pending_approval", "label": f"{pending_approvals} 篇待审核", "target_view": "studio"})
        if pending_publish_jobs > 0:
            warnings.append({"code": "pending_publish", "label": f"{pending_publish_jobs} 条待发布", "target_view": "studio"})
        if not brand_kit_ready:
            warnings.append({"code": "no_brand_kit", "label": "未配 Brand Kit", "target_view": "settings"})

        summaries.append(
            {
                **entry,
                "content_count": content_count,
                "draft_count": draft_count,
                "scheduled_count": scheduled_count,
                "upcoming_count": upcoming_count,
                "overdue_count": overdue_count,
                "published_count": published_count,
                "pending_approvals": pending_approvals,
                "pending_publish_jobs": pending_publish_jobs,
                "last_activity": last_activity,
                "brand_kit_ready": brand_kit_ready,
                "warnings": warnings,
            }
        )

    return {"active": reg.get("active"), "workspaces": summaries}
