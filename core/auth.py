#!/usr/bin/env python3
"""Zero-dependency authentication, 3-role RBAC, and signed session cookies (stdlib only).

Roles:
- `admin`: Full access (settings, secrets, workspaces, approvals, publishing, editing).
- `operator`: Create/edit drafts, render media, submit approvals, enqueue publishing, manage calendar.
- `viewer`: Read-only access (Overview, Studio preview, Calendar, Report export).

Backward-compatible by default:
Auth is OFF unless `SOA_AUTH_ENABLED=true`, `SOA_ADMIN_PASSWORD` is set, or
`config/users.local.yaml` defines at least one user.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
USERS_CONFIG_PATH = REPO_ROOT / "config" / "users.local.yaml"
SESSION_SECRET_PATH = REPO_ROOT / "runtime" / ".session_secret"
SESSION_COOKIE_NAME = "soa_session"
SESSION_TTL_SECONDS = 7 * 24 * 3600
VALID_ROLES = ("admin", "operator", "viewer")
USERNAME_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{1,31}$")

# Method-aware public routes accessible without a user session
PUBLIC_GET_PATHS = {
    "/health",
    "/api/auth/status",
    "/api/branding",
}
PUBLIC_POST_PATHS = {
    "/api/auth/login",
    "/api/auth/logout",
}
PUBLIC_PATHS = PUBLIC_GET_PATHS | PUBLIC_POST_PATHS

# Read routes restricted to admin only
ADMIN_ONLY_READ_PATHS = {
    "/api/auth/users",
}

# Write routes restricted to admin only (secrets, destructive workspace ops, approvals decision, branding, users)
ADMIN_ONLY_PATHS = {
    "/api/notify/config",
    "/api/llm/config",
    "/api/publish/config",
    "/api/policies",
    "/api/workspaces",
    "/api/workspaces/delete",
    "/api/workspaces/import",
    "/api/approvals/decide",
    "/api/branding",
    "/api/license/activate",
    "/api/auth/users",
    "/api/auth/users/delete",
}


def is_public_request(method: str, path: str) -> bool:
    """Return True only when the specific (method, path) pair is intentionally public."""
    m = (method or "GET").upper()
    if m in ("GET", "HEAD", "OPTIONS"):
        return path in PUBLIC_GET_PATHS
    if m == "POST":
        return path in PUBLIC_POST_PATHS
    return False


def hash_password(password: str, *, salt_hex: str | None = None, iterations: int = 200_000) -> str:
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"pbkdf2_sha256${iterations}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    parts = (stored_hash or "").strip().split("$")
    if len(parts) != 4 or parts[0] != "pbkdf2_sha256":
        return False
    try:
        iterations = int(parts[1])
        salt = bytes.fromhex(parts[2])
        expected = bytes.fromhex(parts[3])
    except ValueError:
        return False
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(dk, expected)


def _b64u_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64u_decode(text: str) -> bytes:
    pad = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode((text + pad).encode("ascii"))


def _get_session_secret() -> bytes:
    env_sec = (os.environ.get("SOA_SESSION_SECRET") or "").strip()
    if env_sec:
        return env_sec.encode("utf-8")
    if SESSION_SECRET_PATH.exists():
        raw = SESSION_SECRET_PATH.read_text(encoding="utf-8").strip()
        if raw:
            return raw.encode("utf-8")
    SESSION_SECRET_PATH.parent.mkdir(parents=True, exist_ok=True)
    generated = secrets.token_hex(32)
    SESSION_SECRET_PATH.write_text(generated + "\n", encoding="utf-8")
    try:
        os.chmod(SESSION_SECRET_PATH, 0o600)
    except OSError:
        pass
    return generated.encode("utf-8")


def create_session_token(username: str, role: str, ttl_seconds: int = SESSION_TTL_SECONDS) -> str:
    payload = {
        "u": username,
        "r": role,
        "exp": int(time.time()) + int(ttl_seconds),
    }
    body = _b64u_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = _b64u_encode(hmac.new(_get_session_secret(), body.encode("ascii"), hashlib.sha256).digest())
    return f"{body}.{sig}"


def verify_session_token(token: str | None) -> dict[str, Any] | None:
    if not token or "." not in token:
        return None
    body, sig = token.split(".", 1)
    expected = _b64u_encode(hmac.new(_get_session_secret(), body.encode("ascii"), hashlib.sha256).digest())
    if not hmac.compare_digest(sig, expected):
        return None
    try:
        payload = json.loads(_b64u_decode(body).decode("utf-8"))
    except Exception:
        return None
    if not isinstance(payload, dict) or int(payload.get("exp") or 0) < int(time.time()):
        return None
    role = str(payload.get("r") or "").strip().lower()
    user = str(payload.get("u") or "").strip()
    if not user or role not in VALID_ROLES:
        return None
    return {"username": user, "role": role, "exp": int(payload["exp"])}


def parse_cookie_header(cookie_header: str | None) -> dict[str, str]:
    cookies: dict[str, str] = {}
    for chunk in (cookie_header or "").split(";"):
        if "=" not in chunk:
            continue
        k, v = chunk.split("=", 1)
        cookies[k.strip()] = v.strip()
    return cookies


def _strip_scalar(raw: str) -> str:
    val = raw.split("#", 1)[0].strip()
    if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
        return val[1:-1]
    return val


def _yaml_quote(value: str) -> str:
    return (value or "").replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ").strip()


def _load_file_users(path: Path | None = None) -> dict[str, dict[str, str]]:
    target = path or USERS_CONFIG_PATH
    users: dict[str, dict[str, str]] = {}
    if not target.exists():
        return users
    current_user: str | None = None
    for raw_line in target.read_text(encoding="utf-8").splitlines():
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        line = raw_line.strip()
        if indent == 0:
            current_user = None
            continue
        if indent == 2 and line.endswith(":"):
            current_user = line[:-1].strip()
            users[current_user] = {
                "username": current_user,
                "role": "operator",
                "password_hash": "",
                "display_name": current_user,
            }
        elif current_user and indent >= 4 and ":" in line:
            k, v = line.split(":", 1)
            key = k.strip()
            if key in ("role", "password_hash", "display_name"):
                users[current_user][key] = _strip_scalar(v)
    return users


def _write_file_users(users: dict[str, dict[str, str]], path: Path | None = None) -> None:
    target = path or USERS_CONFIG_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# Managed by social-ops-agent RBAC user manager (gitignored)", "users:"]
    for uname in sorted(users.keys()):
        u = users[uname]
        role = u.get("role") if u.get("role") in VALID_ROLES else "operator"
        dname = _yaml_quote(u.get("display_name") or uname)
        phash = _yaml_quote(u.get("password_hash") or "")
        lines.append(f"  {uname}:")
        lines.append(f"    role: {role}")
        lines.append(f'    display_name: "{dname}"')
        lines.append(f'    password_hash: "{phash}"')
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    try:
        os.chmod(target, 0o600)
    except OSError:
        pass


def load_users(path: Path | None = None) -> dict[str, dict[str, str]]:
    """Load users from config/users.local.yaml + optional SOA_ADMIN_PASSWORD env bootstrap."""
    users = _load_file_users(path)

    env_admin_pw = (os.environ.get("SOA_ADMIN_PASSWORD") or "").strip()
    if env_admin_pw:
        admin_user = (os.environ.get("SOA_ADMIN_USER") or "admin").strip() or "admin"
        users[admin_user] = {
            "username": admin_user,
            "role": "admin",
            "password_hash": hash_password(env_admin_pw, salt_hex=hashlib.sha256(admin_user.encode()).hexdigest()[:32]),
            "display_name": "管理员",
        }
    return users


def list_users(path: Path | None = None) -> list[dict[str, str]]:
    """Return sanitized user records (never exposing password hashes)."""
    file_users = _load_file_users(path)
    merged = load_users(path)
    env_admin_pw = (os.environ.get("SOA_ADMIN_PASSWORD") or "").strip()
    env_admin_user = ((os.environ.get("SOA_ADMIN_USER") or "admin").strip() or "admin") if env_admin_pw else ""
    out: list[dict[str, str]] = []
    for uname in sorted(merged.keys()):
        u = merged[uname]
        src = "env" if uname == env_admin_user else ("file" if uname in file_users else "env")
        out.append(
            {
                "username": uname,
                "role": u.get("role") if u.get("role") in VALID_ROLES else "operator",
                "display_name": u.get("display_name") or uname,
                "source": src,
            }
        )
    return out


def upsert_user(
    *,
    username: str,
    role: str = "operator",
    display_name: str = "",
    password: str = "",
    path: Path | None = None,
) -> dict[str, str]:
    """Create or update a local RBAC user in config/users.local.yaml."""
    clean_user = (username or "").strip()
    if not USERNAME_RE.match(clean_user):
        raise ValueError("用户名需为 2-32 位字母/数字，可含 . _ - 且须以字母或数字开头")
    clean_role = (role or "operator").strip().lower()
    if clean_role not in VALID_ROLES:
        raise ValueError(f"不支持的角色：{role}（可选：admin / operator / viewer）")

    file_users = _load_file_users(path)
    existing = file_users.get(clean_user)
    clean_pw = password or ""

    if existing is None and len(clean_pw) < 8:
        raise ValueError("新账号密码至少需要 8 位字符")
    if existing is not None and clean_pw and len(clean_pw) < 8:
        raise ValueError("重置密码至少需要 8 位字符")

    # Prevent demoting the last remaining admin
    if existing is not None and existing.get("role") == "admin" and clean_role != "admin":
        all_users = load_users(path)
        other_admins = [u for k, u in all_users.items() if k != clean_user and u.get("role") == "admin"]
        if not other_admins:
            raise ValueError("不能降级最后一个管理员账号，请先创建其他管理员")

    pw_hash = hash_password(clean_pw) if clean_pw else str((existing or {}).get("password_hash") or "")
    if not pw_hash:
        raise ValueError("账号缺少密码哈希，请设置至少 8 位密码")

    file_users[clean_user] = {
        "username": clean_user,
        "role": clean_role,
        "display_name": (display_name or "").strip() or (existing or {}).get("display_name") or clean_user,
        "password_hash": pw_hash,
    }
    _write_file_users(file_users, path)
    return {
        "username": clean_user,
        "role": clean_role,
        "display_name": file_users[clean_user]["display_name"],
        "source": "file",
    }


def delete_user(username: str, *, actor: str = "", path: Path | None = None) -> dict[str, Any]:
    """Delete a file-managed user from config/users.local.yaml safely."""
    clean_user = (username or "").strip()
    if not clean_user:
        raise ValueError("username is required")
    if actor and clean_user == actor.strip():
        raise ValueError("不能删除当前正在登录的管理员账号")

    file_users = _load_file_users(path)
    if clean_user not in file_users:
        env_admin_pw = (os.environ.get("SOA_ADMIN_PASSWORD") or "").strip()
        env_admin_user = ((os.environ.get("SOA_ADMIN_USER") or "admin").strip() or "admin") if env_admin_pw else ""
        if clean_user == env_admin_user:
            raise ValueError("环境变量 SOA_ADMIN_PASSWORD 引导账号不能在页面删除，请修改环境变量")
        raise ValueError(f"账号不存在：{clean_user}")

    if file_users[clean_user].get("role") == "admin":
        all_users = load_users(path)
        other_admins = [u for k, u in all_users.items() if k != clean_user and u.get("role") == "admin"]
        if not other_admins:
            raise ValueError("不能删除最后一个管理员账号")

    del file_users[clean_user]
    _write_file_users(file_users, path)
    return {"deleted": clean_user, "remaining": len(file_users)}


def is_auth_enabled(path: Path | None = None) -> bool:
    flag = (os.environ.get("SOA_AUTH_ENABLED") or "").strip().lower()
    if flag in ("0", "false", "no", "off"):
        return False
    if flag in ("1", "true", "yes", "on"):
        return True
    return bool(load_users(path))


def authenticate(username: str, password: str, path: Path | None = None) -> dict[str, str] | None:
    users = load_users(path)
    user = users.get((username or "").strip())
    if not user:
        return None
    if not verify_password(password or "", user.get("password_hash", "")):
        return None
    role = user.get("role", "operator")
    if role not in VALID_ROLES:
        role = "operator"
    return {
        "username": user["username"],
        "role": role,
        "display_name": user.get("display_name") or user["username"],
    }


def check_permission(role: str, method: str, path: str) -> bool:
    """Enforce 3-role RBAC rules for API paths."""
    m = method.upper()
    if is_public_request(m, path):
        return True
    if role == "admin":
        return True
    if role == "viewer":
        if path in ADMIN_ONLY_READ_PATHS:
            return False
        return m in ("GET", "HEAD", "OPTIONS")
    if role == "operator":
        if m in ("GET", "HEAD", "OPTIONS"):
            return path not in ADMIN_ONLY_READ_PATHS
        if path in ADMIN_ONLY_PATHS:
            return False
        return True
    return False
