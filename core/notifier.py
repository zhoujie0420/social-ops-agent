#!/usr/bin/env python3
"""Multi-channel webhook notifier modeled after sansan0/TrendRadar (stdlib only)."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ALLOWED_CHANNELS = ("feishu", "wework", "telegram", "dingtalk")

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


def _yaml_quote(value: str) -> str:
    return (value or "").replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ").strip()


def save_notification_config(
    *,
    enabled: bool | None = None,
    feishu_webhook: str | None = None,
    wework_webhook: str | None = None,
    wework_msg_type: str | None = None,
    telegram_bot_token: str | None = None,
    telegram_chat_id: str | None = None,
    dingtalk_webhook: str | None = None,
    clear_channels: list[str] | tuple[str, ...] | None = None,
) -> dict[str, Any]:
    """Persist notification config into gitignored config/accounts.local.yaml.

    Blank secret fields preserve existing saved values so partial updates never wipe tokens.
    Pass channel names in `clear_channels` to explicitly remove saved credentials for those channels.
    """
    example_path = REPO_ROOT / "config" / "accounts.example.yaml"
    if not LOCAL_CONFIG_PATH.exists():
        LOCAL_CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        if example_path.exists():
            LOCAL_CONFIG_PATH.write_text(example_path.read_text(encoding="utf-8"), encoding="utf-8")

    existing = _parse_notification_yaml(LOCAL_CONFIG_PATH)
    ch = existing["channels"]
    clears = {str(c).strip().lower() for c in (clear_channels or []) if str(c).strip()}

    final_enabled = existing["enabled"] if enabled is None else bool(enabled)
    final_feishu = "" if "feishu" in clears else (ch["feishu"].get("webhook_url", "") if (feishu_webhook is None or not feishu_webhook.strip()) else feishu_webhook.strip())
    final_wework = "" if "wework" in clears else (ch["wework"].get("webhook_url", "") if (wework_webhook is None or not wework_webhook.strip()) else wework_webhook.strip())
    final_wework_type = (
        ch["wework"].get("msg_type", "markdown")
        if (wework_msg_type is None or wework_msg_type not in ("markdown", "text"))
        else wework_msg_type
    )
    final_tg_tok = "" if "telegram" in clears else (ch["telegram"].get("bot_token", "") if (telegram_bot_token is None or not telegram_bot_token.strip()) else telegram_bot_token.strip())
    final_tg_chat = "" if "telegram" in clears else (ch["telegram"].get("chat_id", "") if (telegram_chat_id is None or not telegram_chat_id.strip()) else telegram_chat_id.strip())
    final_ding = "" if "dingtalk" in clears else (ch["dingtalk"].get("webhook_url", "") if (dingtalk_webhook is None or not dingtalk_webhook.strip()) else dingtalk_webhook.strip())

    block = (
        "notification:\n"
        f"  enabled: {'true' if final_enabled else 'false'}\n"
        "  channels:\n"
        "    feishu:\n"
        f'      webhook_url: "{_yaml_quote(final_feishu)}"\n'
        "    wework:\n"
        f'      webhook_url: "{_yaml_quote(final_wework)}"\n'
        f'      msg_type: "{_yaml_quote(final_wework_type)}"\n'
        "    telegram:\n"
        f'      bot_token: "{_yaml_quote(final_tg_tok)}"\n'
        f'      chat_id: "{_yaml_quote(final_tg_chat)}"\n'
        "    dingtalk:\n"
        f'      webhook_url: "{_yaml_quote(final_ding)}"\n'
    )

    if LOCAL_CONFIG_PATH.exists():
        lines = LOCAL_CONFIG_PATH.read_text(encoding="utf-8").splitlines(keepends=True)
        out: list[str] = []
        skip_block = False
        replaced = False
        for ln in lines:
            stripped = ln.strip()
            indent = len(ln) - len(ln.lstrip(" ")) if stripped else 999
            if indent == 0 and stripped.startswith("notification:"):
                out.append(block)
                skip_block = True
                replaced = True
                continue
            if skip_block:
                if stripped and not stripped.startswith("#") and indent == 0:
                    skip_block = False
                    out.append(ln)
                continue
            out.append(ln)
        if not replaced:
            if out and not out[-1].endswith("\n"):
                out.append("\n")
            out.append("\n" + block)
        LOCAL_CONFIG_PATH.write_text("".join(out), encoding="utf-8")
    else:
        LOCAL_CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        LOCAL_CONFIG_PATH.write_text(block, encoding="utf-8")

    return load_notification_config()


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


def _post_json(url: str, payload: dict[str, Any], timeout: int = 10) -> tuple[bool, int, str, int]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            text = resp.read().decode("utf-8", errors="replace")[:300]
            ms = int((time.monotonic() - t0) * 1000)
            return 200 <= resp.status < 300, resp.status, text, ms
    except urllib.error.HTTPError as exc:
        ms = int((time.monotonic() - t0) * 1000)
        return False, exc.code, exc.read().decode("utf-8", errors="replace")[:300], ms
    except Exception as exc:
        ms = int((time.monotonic() - t0) * 1000)
        return False, 0, str(exc), ms


def send_notification(
    title: str,
    body: str,
    dry_run: bool = False,
    channel: str | None = None,
) -> dict[str, Any]:
    """Build or dispatch notifications across all or a specific configured channel.

    When `notification.enabled` is false in config and `dry_run` is false, live HTTP delivery
    is safely suppressed so the Settings toggle is strictly honored.
    """
    cfg = load_notification_config()
    channels = cfg["channels"]
    target_ch = (channel or "").strip().lower() or None
    if target_ch and target_ch not in ALLOWED_CHANNELS:
        raise ValueError(f"Unsupported notification channel: {channel}")
    results: list[dict[str, Any]] = []
    configured: list[str] = []

    text_msg = f"{title}\n\n{body}".strip() if body else title

    # Check if any channel is configured via env vars even when local YAML enabled=false.
    env_channel_active = any(
        bool(os.environ.get(k))
        for k in ("FEISHU_WEBHOOK_URL", "WEWORK_WEBHOOK_URL", "TELEGRAM_BOT_TOKEN", "DINGTALK_WEBHOOK_URL")
    )
    if not dry_run and not cfg["enabled"] and not env_channel_active:
        try:
            from core import state_db  # noqa: WPS433

            state_db.log_notification_delivery(
                channel=target_ch or "system",
                title=title,
                status="skipped",
                http_status=None,
                dry_run=False,
                detail="通知开关已关闭 (notification.enabled=false)",
            )
        except Exception:
            pass
        return {
            "dry_run": False,
            "channel_filter": target_ch,
            "notification_enabled_in_config": False,
            "skipped_disabled": True,
            "configured_channels": [],
            "results": [
                {
                    "channel": target_ch or "system",
                    "ok": False,
                    "skipped": True,
                    "error": "推送开关已关闭：请先在「配置与风控」中开启 Webhook 通知开关再发送。",
                }
            ],
        }

    # 1. Feishu
    if target_ch in (None, "feishu"):
        for idx, url in enumerate(_split_multi(channels["feishu"].get("webhook_url", "")), 1):
            configured.append(f"feishu#{idx}")
            payload = {"msg_type": "text", "content": {"text": text_msg}}
            if dry_run:
                results.append({"channel": f"feishu#{idx}", "status": "dry_run", "latency_ms": 0, "payload": payload})
            else:
                ok, code, resp, ms = _post_json(url, payload)
                results.append({"channel": f"feishu#{idx}", "ok": ok, "http_status": code, "latency_ms": ms, "response": resp})

    # 2. WeWork
    if target_ch in (None, "wework"):
        wework_type = channels["wework"].get("msg_type", "markdown") or "markdown"
        for idx, url in enumerate(_split_multi(channels["wework"].get("webhook_url", "")), 1):
            configured.append(f"wework#{idx}")
            if wework_type == "text":
                payload = {"msgtype": "text", "text": {"content": text_msg}}
            else:
                payload = {"msgtype": "markdown", "markdown": {"content": f"### {title}\n{body}"}}
            if dry_run:
                results.append({"channel": f"wework#{idx}", "status": "dry_run", "latency_ms": 0, "payload": payload})
            else:
                ok, code, resp, ms = _post_json(url, payload)
                results.append({"channel": f"wework#{idx}", "ok": ok, "http_status": code, "latency_ms": ms, "response": resp})

    # 3. Telegram (paired bot_token + chat_id)
    if target_ch in (None, "telegram"):
        tg_tokens = _split_multi(channels["telegram"].get("bot_token", ""))
        tg_chats = _split_multi(channels["telegram"].get("chat_id", ""))
        if tg_tokens or tg_chats:
            if len(tg_tokens) != len(tg_chats):
                results.append(
                    {
                        "channel": "telegram",
                        "ok": False,
                        "latency_ms": 0,
                        "error": f"Mismatched telegram token/chat_id counts ({len(tg_tokens)} vs {len(tg_chats)}).",
                    }
                )
            else:
                for idx, (tok, chat_id) in enumerate(zip(tg_tokens, tg_chats), 1):
                    configured.append(f"telegram#{idx}")
                    url = f"https://api.telegram.org/bot{tok}/sendMessage"
                    payload = {"chat_id": chat_id, "text": text_msg}
                    if dry_run:
                        results.append({"channel": f"telegram#{idx}", "status": "dry_run", "latency_ms": 0, "chat_id": chat_id, "payload": payload})
                    else:
                        ok, code, resp, ms = _post_json(url, payload)
                        results.append({"channel": f"telegram#{idx}", "ok": ok, "http_status": code, "latency_ms": ms, "response": resp})

    # 4. DingTalk
    if target_ch in (None, "dingtalk"):
        for idx, url in enumerate(_split_multi(channels["dingtalk"].get("webhook_url", "")), 1):
            configured.append(f"dingtalk#{idx}")
            payload = {"msgtype": "markdown", "markdown": {"title": title, "text": f"## {title}\n\n{body}"}}
            if dry_run:
                results.append({"channel": f"dingtalk#{idx}", "status": "dry_run", "latency_ms": 0, "payload": payload})
            else:
                ok, code, resp, ms = _post_json(url, payload)
                results.append({"channel": f"dingtalk#{idx}", "ok": ok, "http_status": code, "latency_ms": ms, "response": resp})

    # Record sanitized delivery audit rows without storing secrets or URLs.
    try:
        from core import state_db  # noqa: WPS433

        for r in results:
            if dry_run:
                row_status = "dry_run"
                detail = "dry-run preview"
            elif r.get("ok"):
                row_status = "ok"
                ms_str = f" · {r['latency_ms']}ms" if r.get("latency_ms") is not None else ""
                detail = f"HTTP {r.get('http_status', 200)}{ms_str}"
            else:
                row_status = "error"
                detail = str(r.get("error") or r.get("response") or f"HTTP {r.get('http_status', 0)}")[:160]
            state_db.log_notification_delivery(
                channel=str(r.get("channel") or "unknown"),
                title=title,
                status=row_status,
                http_status=r.get("http_status"),
                dry_run=dry_run,
                detail=detail,
            )
    except Exception:
        pass

    return {
        "dry_run": dry_run,
        "channel_filter": target_ch,
        "notification_enabled_in_config": cfg["enabled"],
        "configured_channels": configured,
        "results": results,
    }
