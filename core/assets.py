#!/usr/bin/env python3
"""Per-workspace Media Asset Library (product photos, logos, B-roll clips; stdlib only)."""

from __future__ import annotations

import base64
import json
import secrets
from datetime import datetime
from pathlib import Path
from typing import Any

from core import state_db

MAX_ASSET_BYTES = 25 * 1024 * 1024  # 25 MB safety limit
ALLOWED_ASSETS = {
    ".png": ("image", "image/png", (b"\x89PNG\r\n\x1a\n",)),
    ".jpg": ("image", "image/jpeg", (b"\xff\xd8\xff",)),
    ".jpeg": ("image", "image/jpeg", (b"\xff\xd8\xff",)),
    ".webp": ("image", "image/webp", (b"RIFF",)),
    ".gif": ("image", "image/gif", (b"GIF87a", b"GIF89a")),
    ".mp4": ("video", "video/mp4", (b"ftyp",)),
    ".webm": ("video", "video/webm", (b"\x1a\x45\xdf\xa3",)),
}


def _assets_dir() -> Path:
    return state_db.RUNTIME_DIR.resolve() / "assets"


def _index_path() -> Path:
    return _assets_dir() / "index.json"


def _load_index() -> list[dict[str, Any]]:
    idx_path = _index_path()
    if not idx_path.exists():
        return []
    try:
        raw = json.loads(idx_path.read_text(encoding="utf-8"))
        return raw if isinstance(raw, list) else []
    except Exception:
        return []


def _save_index(items: list[dict[str, Any]]) -> None:
    d = _assets_dir()
    d.mkdir(parents=True, exist_ok=True)
    _index_path().write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _matches_magic(ext: str, data: bytes) -> bool:
    sigs = ALLOWED_ASSETS[ext][2]
    if ext == ".mp4":
        return len(data) >= 12 and data[4:8] == b"ftyp"
    if ext == ".webp":
        return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    return any(data.startswith(sig) for sig in sigs)


def list_assets(*, kind: str | None = None, tag: str | None = None) -> list[dict[str, Any]]:
    d = _assets_dir()
    items = _load_index()
    out: list[dict[str, Any]] = []
    for it in items:
        fname = str(it.get("filename") or "")
        if not fname or not (d / fname).is_file():
            continue
        if kind and kind in ("image", "video") and it.get("kind") != kind:
            continue
        if tag:
            tags = [str(t).lower() for t in (it.get("tags") or [])]
            if tag.strip().lower() not in tags:
                continue
        out.append(it)
    return out


def save_asset_base64(
    *,
    filename: str,
    data_base64: str,
    tags: list[str] | str | None = None,
    note: str = "",
) -> dict[str, Any]:
    clean_orig = Path(str(filename or "")).name.strip()
    ext = Path(clean_orig).suffix.lower()
    if ext not in ALLOWED_ASSETS:
        raise ValueError(f"Unsupported asset file type: {ext or '(none)'}. Allowed: {', '.join(sorted(ALLOWED_ASSETS))}")

    raw_b64 = (data_base64 or "").strip()
    if raw_b64.startswith("data:") and "," in raw_b64:
        raw_b64 = raw_b64.split(",", 1)[1]
    try:
        raw_bytes = base64.b64decode(raw_b64, validate=True)
    except Exception as exc:
        raise ValueError(f"Invalid base64 payload: {exc}") from exc

    if not raw_bytes:
        raise ValueError("Uploaded asset is empty")
    if len(raw_bytes) > MAX_ASSET_BYTES:
        raise ValueError(f"Asset exceeds {MAX_ASSET_BYTES // (1024 * 1024)} MB safety limit")
    if not _matches_magic(ext, raw_bytes):
        raise ValueError(f"File content does not match declared extension {ext}")

    kind, mime_type, _ = ALLOWED_ASSETS[ext]
    asset_id = f"ast_{secrets.token_hex(6)}"
    stored_name = f"{asset_id}{ext}"

    d = _assets_dir()
    d.mkdir(parents=True, exist_ok=True)
    dest = (d / stored_name).resolve()
    if not dest.is_relative_to(d):
        raise ValueError("Unsafe asset destination path")
    dest.write_bytes(raw_bytes)

    if isinstance(tags, str):
        tag_list = [t.strip() for t in tags.replace("，", ",").split(",") if t.strip()][:8]
    elif isinstance(tags, list):
        tag_list = [str(t).strip() for t in tags if str(t).strip()][:8]
    else:
        tag_list = []

    record = {
        "id": asset_id,
        "filename": stored_name,
        "original_name": clean_orig[:120],
        "kind": kind,
        "mime_type": mime_type,
        "size_bytes": len(raw_bytes),
        "tags": tag_list,
        "note": (note or "").strip()[:240],
        "url": f"/media/assets/{stored_name}",
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    items = _load_index()
    items.insert(0, record)
    _save_index(items)
    return record


def delete_asset(asset_id: str) -> bool:
    clean_id = (asset_id or "").strip()
    if not clean_id:
        return False
    d = _assets_dir()
    items = _load_index()
    kept: list[dict[str, Any]] = []
    removed = False
    for it in items:
        if it.get("id") == clean_id:
            removed = True
            fname = Path(str(it.get("filename") or "")).name
            if fname:
                target = (d / fname).resolve()
                if target.is_relative_to(d):
                    target.unlink(missing_ok=True)
        else:
            kept.append(it)
    if removed:
        _save_index(kept)
    return removed
