#!/usr/bin/env python3
"""Multi-channel webhook notifier modeled after sansan0/TrendRadar (stdlib only)."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
LOCAL_CONFIG_PATH = REPO_ROOT / "config" / "accounts.local.yaml"


def _strip_yaml_scalar(raw: str) -> str:
    val = raw.split("#", 1)[0].strip()
    if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
        return val[1:-1]
    return val


def _parse_notification_yaml(path: Path) -> dict[str, Any]:
    """Minimal parser for the `notification:` block in accounts.local.yaml."""
    cfg: dict[str, Any] = {
        "enabled": False,
        "channels": {
            "feishu": {"webhook_url": ""},
            "wework": {"webhook_url": "", "msg_type": "markdown"},
            "telegram": {"bot_token": "", "chat_id": ""},
            "dingtalk": {"webhook_url": ""},
        },
    }
    if not path.exists():
        return cfg

    in_notification = False
    in_channels = False
    current_channel: str | None = None

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        line = raw_line.strip()

        if indent == 0:
            in_notification = line.startswith("notification:")
            in_channels = False
            current_channel = None
            continue
        if not in_notification:
            continue

        if indent == 2:
            current_channel = None
            if line.startswith("enabled:"):
                cfg["enabled"] = _strip_yaml_scalar(line.split(":", 1)[1]).lower() == "true"
            elif line.startswith("channels:"):
                in_channels = True
        elif in_channels and indent == 4 and line.endswith(":"):
            ch = line[:-1].strip()
            current_channel = ch if ch in cfg["channels"] else None
        elif in_channels and current_channel and indent >= 6 and ":" in line:
            key, val = line.split(":", 1)
            cfg["channels"][current_channel][key.strip()] = _strip_yaml_scalar(val)

    return cfg


def load_notification_config() -> dict[str, Any]:
    """Load notification config with environment variables taking strict precedence."""
    cfg = _parse_notification_yaml(LOCAL_CONFIG_PATH)
    channels = cfg["channels"]

    if os.environ.get("FEISHU_WEBHOOK_URL"):
        channels["feishu"]["webhook_url"] = os.environ["FEISHU_WEBHOOK_URL"]
    if os.environ.get("WEWORK_WEBHOOK_URL"):
        channels["wework"]["webhook_url"] = os.environ["WEWORK_WEBHOOK_URL"]
    if os.environ.get("WEWORK_MSG_TYPE"):
        channels["wework"]["msg_type"] = os.environ["WEWORK_MSG_TYPE"]
    if os.environ.get("TELEGRAM_BOT_TOKEN"):
        channels["telegram"]["bot_token"] = os.environ["TELEGRAM_BOT_TOKEN"]
    if os.environ.get("TELEGRAM_CHAT_ID"):
        channels["telegram"]["chat_id"] = os.environ["TELEGRAM_CHAT_ID"]
    if os.environ.get("DINGTALK_WEBHOOK_URL"):
        channels["dingtalk"]["webhook_url"] = os.environ["DINGTALK_WEBHOOK_URL"]

    return cfg


def _split_multi(raw: str) -> list[str]:
    return [item.strip() for item in (raw or "").split(";") if item.strip()]


def _post_json(url: str, payload: dict[str, Any], timeout: int = 10) -> tuple[bool, int, str]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            text = resp.read().decode("utf-8", errors="replace")[:300]
            return 200 <= resp.status < 300, resp.status, text
    except urllib.error.HTTPError as exc:
        return False, exc.code, exc.read().decode("utf-8", errors="replace")[:300]
    except Exception as exc:
        return False, 0, str(exc)


def send_notification(title: str, body: str, dry_run: bool = False) -> dict[str, Any]:
    """Build or dispatch notifications across configured channels."""
    cfg = load_notification_config()
    channels = cfg["channels"]
    results: list[dict[str, Any]] = []
    configured: list[str] = []

    text_msg = f"{title}\n\n{body}".strip() if body else title

    # 1. Feishu
    for idx, url in enumerate(_split_multi(channels["feishu"].get("webhook_url", "")), 1):
        configured.append(f"feishu#{idx}")
        payload = {"msg_type": "text", "content": {"text": text_msg}}
        if dry_run:
            results.append({"channel": f"feishu#{idx}", "status": "dry_run", "payload": payload})
        else:
            ok, code, resp = _post_json(url, payload)
            results.append({"channel": f"feishu#{idx}", "ok": ok, "http_status": code, "response": resp})

    # 2. WeWork
    wework_type = channels["wework"].get("msg_type", "markdown") or "markdown"
    for idx, url in enumerate(_split_multi(channels["wework"].get("webhook_url", "")), 1):
        configured.append(f"wework#{idx}")
        if wework_type == "text":
            payload = {"msgtype": "text", "text": {"content": text_msg}}
        else:
            payload = {"msgtype": "markdown", "markdown": {"content": f"### {title}\n{body}"}}
        if dry_run:
            results.append({"channel": f"wework#{idx}", "status": "dry_run", "payload": payload})
        else:
            ok, code, resp = _post_json(url, payload)
            results.append({"channel": f"wework#{idx}", "ok": ok, "http_status": code, "response": resp})

    # 3. Telegram (paired bot_token + chat_id)
    tg_tokens = _split_multi(channels["telegram"].get("bot_token", ""))
    tg_chats = _split_multi(channels["telegram"].get("chat_id", ""))
    if tg_tokens or tg_chats:
        if len(tg_tokens) != len(tg_chats):
            results.append(
                {
                    "channel": "telegram",
                    "ok": False,
                    "error": f"Mismatched telegram token/chat_id counts ({len(tg_tokens)} vs {len(tg_chats)}).",
                }
            )
        else:
            for idx, (tok, chat_id) in enumerate(zip(tg_tokens, tg_chats), 1):
                configured.append(f"telegram#{idx}")
                url = f"https://api.telegram.org/bot{tok}/sendMessage"
                payload = {"chat_id": chat_id, "text": text_msg}
                if dry_run:
                    results.append({"channel": f"telegram#{idx}", "status": "dry_run", "chat_id": chat_id, "payload": payload})
                else:
                    ok, code, resp = _post_json(url, payload)
                    results.append({"channel": f"telegram#{idx}", "ok": ok, "http_status": code, "response": resp})

    # 4. DingTalk
    for idx, url in enumerate(_split_multi(channels["dingtalk"].get("webhook_url", "")), 1):
        configured.append(f"dingtalk#{idx}")
        payload = {"msgtype": "markdown", "markdown": {"title": title, "text": f"## {title}\n\n{body}"}}
        if dry_run:
            results.append({"channel": f"dingtalk#{idx}", "status": "dry_run", "payload": payload})
        else:
            ok, code, resp = _post_json(url, payload)
            results.append({"channel": f"dingtalk#{idx}", "ok": ok, "http_status": code, "response": resp})

    return {
        "dry_run": dry_run,
        "notification_enabled_in_config": cfg["enabled"],
        "configured_channels": configured,
        "results": results,
    }
