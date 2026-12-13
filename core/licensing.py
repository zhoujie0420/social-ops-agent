#!/usr/bin/env python3
"""Offline signed Commercial License Key verification (stdlib only).

Format:
    SOA1.<base64url(json_payload)>.<base64url(hmac_sha256)>

When no license key is configured, social-ops-agent runs in `community` (AGPL-3.0)
edition with zero restrictions for personal / open-source self-hosted usage.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
LICENSE_FILE_PATH = REPO_ROOT / "config" / "license.local.key"
LICENSE_PREFIX = "SOA1"
VALID_TIERS = ("community", "pro", "agency", "enterprise")
DEFAULT_VERIFY_SEED = "social-ops-agent-commercial-license-v1"


def _b64u_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64u_decode(text: str) -> bytes:
    pad = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode((text + pad).encode("ascii"))


def _signing_secret(secret: str | None = None) -> bytes:
    raw = (secret or os.environ.get("SOA_LICENSE_VERIFY_KEY") or DEFAULT_VERIFY_SEED).strip()
    return raw.encode("utf-8")


def _mask_key(key: str) -> str:
    s = (key or "").strip()
    if len(s) <= 16:
        return "*" * len(s)
    return f"{s[:10]}...{s[-6:]}"


def issue_license_key(
    *,
    licensee: str,
    tier: str = "agency",
    expires_at: str = "2027-12-31",
    max_workspaces: int = 20,
    features: list[str] | None = None,
    secret: str | None = None,
) -> str:
    """Issue a signed offline commercial license key."""
    clean_tier = (tier or "agency").strip().lower()
    if clean_tier not in ("pro", "agency", "enterprise"):
        raise ValueError(f"Unsupported commercial tier: {tier}")
    clean_licensee = (licensee or "").strip()
    if not clean_licensee:
        raise ValueError("licensee is required")
    datetime.strptime(expires_at, "%Y-%m-%d")

    payload = {
        "licensee": clean_licensee[:120],
        "tier": clean_tier,
        "expires_at": expires_at,
        "max_workspaces": max(1, int(max_workspaces)),
        "features": features or ["white_label", "rbac", "overseas_plugins", "edge_worker"],
        "issued_at": datetime.now().strftime("%Y-%m-%d"),
    }
    body = _b64u_encode(json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
    sig = _b64u_encode(hmac.new(_signing_secret(secret), body.encode("ascii"), hashlib.sha256).digest())
    return f"{LICENSE_PREFIX}.{body}.{sig}"


def verify_license_key(
    key: str,
    *,
    secret: str | None = None,
    today: str | None = None,
) -> dict[str, Any]:
    raw = (key or "").strip()
    parts = raw.split(".")
    if len(parts) != 3 or parts[0] != LICENSE_PREFIX:
        return {"valid": False, "reason": "invalid_format"}
    _, body, sig = parts
    expected = _b64u_encode(hmac.new(_signing_secret(secret), body.encode("ascii"), hashlib.sha256).digest())
    if not hmac.compare_digest(sig, expected):
        return {"valid": False, "reason": "invalid_signature"}
    try:
        payload = json.loads(_b64u_decode(body).decode("utf-8"))
    except Exception:
        return {"valid": False, "reason": "corrupt_payload"}
    if not isinstance(payload, dict):
        return {"valid": False, "reason": "corrupt_payload"}

    exp = str(payload.get("expires_at") or "").strip()
    today_key = today or datetime.now().strftime("%Y-%m-%d")
    expired = bool(exp and exp < today_key)
    return {
        "valid": not expired,
        "expired": expired,
        "reason": "expired" if expired else "ok",
        "licensee": str(payload.get("licensee") or ""),
        "tier": str(payload.get("tier") or "pro"),
        "expires_at": exp,
        "max_workspaces": int(payload.get("max_workspaces") or 10),
        "features": list(payload.get("features") or []),
        "issued_at": str(payload.get("issued_at") or ""),
        "key_masked": _mask_key(raw),
    }


def load_license_status(path: Path | None = None, *, secret: str | None = None, today: str | None = None) -> dict[str, Any]:
    env_key = (os.environ.get("SOA_LICENSE_KEY") or "").strip()
    target = path or LICENSE_FILE_PATH
    source = "none"
    raw_key = ""
    if env_key:
        raw_key = env_key
        source = "env"
    elif target.exists():
        raw_key = target.read_text(encoding="utf-8").strip()
        if raw_key:
            source = "file"

    if not raw_key:
        return {
            "edition": "community",
            "license_type": "AGPL-3.0",
            "valid": True,
            "commercial": False,
            "source": "none",
            "licensee": "",
            "expires_at": "",
            "max_workspaces": None,
            "features": [],
            "key_masked": "",
        }

    verified = verify_license_key(raw_key, secret=secret, today=today)
    return {
        "edition": verified.get("tier", "community") if verified.get("valid") else "community",
        "license_type": "Commercial" if verified.get("valid") else f"Invalid ({verified.get('reason')})",
        "commercial": bool(verified.get("valid")),
        "source": source,
        **verified,
    }


def save_license_key(key: str, path: Path | None = None, *, secret: str | None = None) -> dict[str, Any]:
    verified = verify_license_key(key, secret=secret)
    if not verified.get("valid"):
        raise ValueError(f"License key rejected: {verified.get('reason', 'invalid')}")
    target = path or LICENSE_FILE_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(key.strip() + "\n", encoding="utf-8")
    return load_license_status(target, secret=secret)
