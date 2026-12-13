#!/usr/bin/env python3
"""Modular compliance, notification, account, LLM, and policy configuration routes (stdlib only)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

from core import guardrails, notifier, router


def _safe_json_load(path: Path) -> Any:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def handle_post(
    handler: Any,
    path: str,
    *,
    demo_mode: bool,
    runtime_root: Path,
    allowed_platforms: tuple[str, ...],
    demo_notify_status_fn: Callable[[], dict[str, Any]],
) -> bool:
    """Handle compliance check/autofix and notification test/send POST routes."""
    if path == "/api/compliance/check":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        platform = str(body.get("platform") or "").strip().lower()
        if platform not in allowed_platforms:
            handler._send_json(400, {"error": "Invalid platform"})
            return True
        episode_data = None
        ep_ref = str(body.get("episode_path") or "").strip()
        if platform == "douyin" and ep_ref:
            drafts_root = (runtime_root / "douyin" / "drafts").resolve()
            ep_file = (drafts_root / ep_ref / "episode.json").resolve()
            if ep_file.is_relative_to(drafts_root) and ep_file.is_file():
                episode_data = _safe_json_load(ep_file)
        res = guardrails.check_content(
            platform=platform,
            title=str(body.get("title") or ""),
            body=str(body.get("body") or ""),
            format_id=str(body.get("format_id") or ""),
            target_handle=str(body.get("target_handle") or ""),
            target_url=str(body.get("target_url") or ""),
            is_reply=bool(body.get("is_reply")),
            episode_data=episode_data,
        )
        handler._send_json(200, res)
        return True

    if path == "/api/compliance/autofix":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        platform = str(body.get("platform") or "").strip().lower()
        if platform not in allowed_platforms:
            handler._send_json(400, {"error": "Invalid platform"})
            return True
        res = guardrails.auto_fix_content(
            platform=platform,
            title=str(body.get("title") or ""),
            body=str(body.get("body") or ""),
            format_id=str(body.get("format_id") or ""),
            target_handle=str(body.get("target_handle") or ""),
            target_url=str(body.get("target_url") or ""),
            is_reply=bool(body.get("is_reply")),
        )
        handler._send_json(200, res)
        return True

    if path == "/api/notify/test-channel":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        ch = str(body.get("channel") or "").strip().lower()
        if ch not in notifier.ALLOWED_CHANNELS:
            handler._send_json(400, {"error": f"Unsupported channel: {ch}"})
            return True
        dry_run = bool(body.get("dry_run"))
        if demo_mode:
            demo_ch = demo_notify_status_fn()["channels"].get(ch, {})
            if not demo_ch.get("configured"):
                handler._send_json(
                    200,
                    {
                        "ok": False,
                        "channel": ch,
                        "dry_run": True,
                        "results": [{"channel": ch, "ok": False, "latency_ms": 0, "error": "Demo 场景下该渠道未配置"}],
                    },
                )
            else:
                handler._send_json(
                    200,
                    {
                        "ok": True,
                        "channel": ch,
                        "dry_run": True,
                        "results": [{"channel": f"{ch}#1", "ok": True, "http_status": 200, "latency_ms": 42, "status": "demo_ok"}],
                    },
                )
            return True
        try:
            res = notifier.send_notification(
                title=f"[social-ops-agent] {ch.upper()} 通道连通性检测",
                body="这是一条单渠道健康探针消息，用于验证 Webhook 延迟与鉴权状态。",
                dry_run=dry_run,
                channel=ch,
            )
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
            return True
        safe_results = []
        for item in res.get("results", []):
            clean_item = {k: v for k, v in item.items() if k != "payload"}
            if "payload" in item:
                clean_item["payload_preview"] = item["payload"]
            safe_results.append(clean_item)
        handler._send_json(
            200,
            {
                "ok": bool(safe_results) and all(r.get("ok") or r.get("status") == "dry_run" for r in safe_results),
                "channel": ch,
                "dry_run": res["dry_run"],
                "skipped_disabled": bool(res.get("skipped_disabled")),
                "configured_channels": res["configured_channels"],
                "results": safe_results,
            },
        )
        return True

    if path == "/api/notify/send":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON body"})
            return True
        title = str(body.get("title") or "[social-ops-agent] Workbench Notice").strip()
        text = str(body.get("body") or "").strip()
        dry_run = bool(body.get("dry_run"))
        channel = str(body.get("channel") or "").strip().lower() or None
        try:
            res = notifier.send_notification(title, text, dry_run=dry_run, channel=channel)
        except ValueError as exc:
            handler._send_json(400, {"error": str(exc)})
            return True
        safe_results = []
        for item in res.get("results", []):
            clean_item = {k: v for k, v in item.items() if k != "payload"}
            if "payload" in item:
                clean_item["payload_preview"] = item["payload"]
            safe_results.append(clean_item)
        handler._send_json(
            200,
            {
                "dry_run": res["dry_run"],
                "skipped_disabled": bool(res.get("skipped_disabled")),
                "configured_channels": res["configured_channels"],
                "results": safe_results,
            },
        )
        return True

    return False


def handle_put(
    handler: Any,
    path: str,
    *,
    repo_root: Path,
    allowed_platforms: tuple[str, ...],
    save_accounts_fn: Callable[..., dict[str, Any]],
    get_setup_status_fn: Callable[[], dict[str, Any]],
    get_notify_status_fn: Callable[[], dict[str, Any]],
) -> bool:
    """Handle accounts, notification webhooks, BYOK LLM, and platform policy PUT routes."""
    if path == "/api/accounts/config":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON payload"})
            return True
        accounts = save_accounts_fn(
            browser_profile=body.get("browser_profile"),
            x_handle=body.get("x_handle"),
            xhs_name=body.get("xhs_name"),
            douyin_name=body.get("douyin_name"),
        )
        handler._send_json(200, {"ok": True, "accounts": accounts, "setup": get_setup_status_fn()})
        return True

    if path == "/api/notify/config":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON payload"})
            return True
        notifier.save_notification_config(
            enabled=body.get("enabled"),
            feishu_webhook=body.get("feishu_webhook"),
            wework_webhook=body.get("wework_webhook"),
            wework_msg_type=body.get("wework_msg_type"),
            telegram_bot_token=body.get("telegram_bot_token"),
            telegram_chat_id=body.get("telegram_chat_id"),
            dingtalk_webhook=body.get("dingtalk_webhook"),
            clear_channels=body.get("clear_channels") if isinstance(body.get("clear_channels"), list) else None,
        )
        handler._send_json(200, {"ok": True, "status": get_notify_status_fn()})
        return True

    if path == "/api/llm/config":
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON payload"})
            return True
        status = router.save_llm_config(
            provider_preset=str(body.get("provider_preset") or "deepseek"),
            base_url=str(body.get("base_url") or ""),
            model=str(body.get("model") or ""),
            api_key=body.get("api_key"),
            clear_key=bool(body.get("clear_key")),
        )
        handler._send_json(200, {"ok": True, "status": status})
        return True

    if path.startswith("/api/policies/"):
        platform = path[len("/api/policies/"):].strip().lower()
        if platform not in allowed_platforms:
            handler._send_json(400, {"error": f"Invalid platform: {platform}"})
            return True
        body = handler._read_json_body()
        if body is None:
            handler._send_json(400, {"error": "Invalid JSON payload"})
            return True
        required = ("platform", "write_mode", "circuit_breaker_triggers", "banned_phrases")
        missing = [k for k in required if k not in body]
        if missing:
            handler._send_json(400, {"error": f"Missing required keys: {', '.join(missing)}"})
            return True
        if body.get("platform") != platform:
            handler._send_json(400, {"error": "Policy platform field mismatch"})
            return True
        pol_path = repo_root / "platforms" / platform / "policy.json"
        pol_path.write_text(json.dumps(body, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        handler._send_json(200, {"ok": True, "policy": body})
        return True

    return False
