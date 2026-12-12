"""Single-user Selenium/Chromium session used by the server-side browser viewer."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from threading import Lock
from typing import Any

from core import workspaces

REPO_ROOT = Path(__file__).resolve().parent.parent
STATE_PATH = REPO_ROOT / "runtime" / "browser" / "session.json"
SELENIUM_URL = os.environ.get("SOA_SELENIUM_URL", "http://remote-browser:4444").rstrip("/")
_LOCK = Lock()


def _request(method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        f"{SELENIUM_URL}{path}", data=data, method=method,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=4) as response:
        raw = response.read(1_000_000)
        return json.loads(raw.decode("utf-8")) if raw else {}


def _read_state() -> dict[str, Any] | None:
    try:
        data = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def _write_state(data: dict[str, Any] | None) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    if data is None:
        STATE_PATH.unlink(missing_ok=True)
    else:
        tmp = STATE_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp.replace(STATE_PATH)


def status() -> dict[str, Any]:
    with _LOCK:
        try:
            service = _request("GET", "/status")
            ready = bool((service.get("value") or {}).get("ready", service.get("ready", False)))
        except (OSError, urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError):
            return {"available": False, "active": False, "workspace": None}

        state = _read_state()
        if not ready:
            return {"available": False, "active": False, "workspace": None}
        if not state:
            return {"available": True, "active": False, "workspace": None}
        try:
            _request("GET", f"/session/{state['session_id']}")
        except (OSError, urllib.error.URLError, urllib.error.HTTPError, TimeoutError, KeyError, ValueError):
            _write_state(None)
            return {"available": True, "active": False, "workspace": None}
        return {"available": True, "active": True, "workspace": state.get("workspace")}


def start() -> dict[str, Any]:
    with _LOCK:
        current = _read_state()
        if current:
            try:
                _request("GET", f"/session/{current['session_id']}")
                active_slug = workspaces.list_workspaces().get("active", "default")
                if current.get("workspace") == active_slug:
                    return {"available": True, "active": True, "workspace": active_slug, "reused": True}
                _request("DELETE", f"/session/{current['session_id']}")
            except (OSError, urllib.error.URLError, urllib.error.HTTPError, TimeoutError, KeyError, ValueError):
                pass
            _write_state(None)

        slug = str(workspaces.list_workspaces().get("active") or "default")
        if not slug.replace("-", "").replace("_", "").isalnum():
            raise ValueError("Invalid active workspace slug")
        profile_dir = f"/home/seluser/browser-profiles/{slug}"
        result = _request("POST", "/session", {"capabilities": {"alwaysMatch": {
            "browserName": "chrome",
            "goog:chromeOptions": {"args": [f"--user-data-dir={profile_dir}", "--start-maximized"]},
        }}})
        value = result.get("value") if isinstance(result.get("value"), dict) else {}
        session_id = result.get("sessionId") or value.get("sessionId")
        if not session_id:
            raise RuntimeError(str(value.get("message") or "Selenium did not return a session id"))
        _write_state({"session_id": str(session_id), "workspace": slug})
        return {"available": True, "active": True, "workspace": slug, "reused": False}


def stop() -> dict[str, Any]:
    with _LOCK:
        try:
            service = _request("GET", "/status")
            if not bool((service.get("value") or {}).get("ready", service.get("ready", False))):
                return {"available": False, "active": False, "workspace": None}
        except (OSError, urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError):
            return {"available": False, "active": False, "workspace": None}
        state = _read_state()
        if state and state.get("session_id"):
            try:
                _request("DELETE", f"/session/{state['session_id']}")
            except (OSError, urllib.error.URLError, urllib.error.HTTPError, TimeoutError):
                pass
        _write_state(None)
        return {"available": True, "active": False, "workspace": None}
