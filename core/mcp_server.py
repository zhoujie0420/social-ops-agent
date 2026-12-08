#!/usr/bin/env python3
"""Zero-dependency safe offline MCP server (JSON-RPC 2.0 over stdio).

Exposes only offline Agent Brain tools (attribution, guardrails, topic routing,
content calendar, template catalog, and mobile webhook dispatch) — intentionally
NEVER exposing risky headless platform write/post tools.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core import __version__, guardrails, notifier, renderer, router, state_db  # noqa: E402

PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "social-ops-agent", "version": __version__}

TOOLS_SPEC: list[dict[str, Any]] = [
    {
        "name": "social_ops_attribution",
        "description": "Query SQLite format win-rate attribution and Xiaohongshu active cooldown state.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "platform": {"type": "string", "enum": ["x", "xiaohongshu", "douyin"]},
            },
        },
    },
    {
        "name": "social_ops_check_compliance",
        "description": "Run offline compliance guardrails (banned jargon, AI clichés, cooldowns, reply targets) on draft content.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "platform": {"type": "string", "enum": ["x", "xiaohongshu", "douyin"]},
                "title": {"type": "string"},
                "body": {"type": "string"},
                "format_id": {"type": "string"},
                "target_handle": {"type": "string"},
                "target_url": {"type": "string"},
                "is_reply": {"type": "boolean"},
            },
            "required": ["platform"],
        },
    },
    {
        "name": "social_ops_route_topic",
        "description": "Route 1 topic into 3 native platform specs via $0 Subscription Brief or optional BYOK API.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "topic": {"type": "string"},
                "angle": {"type": "string"},
                "platforms": {
                    "type": "array",
                    "items": {"type": "string", "enum": ["x", "xiaohongshu", "douyin"]},
                },
                "mode": {"type": "string", "enum": ["brief", "api"]},
            },
            "required": ["topic"],
        },
    },
    {
        "name": "social_ops_list_calendar",
        "description": "List cross-platform scheduled, draft, and published content calendar items.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "month": {"type": "string", "description": "Optional YYYY-MM filter"},
                "platform": {"type": "string", "enum": ["x", "xiaohongshu", "douyin"]},
            },
        },
    },
    {
        "name": "social_ops_schedule_item",
        "description": "Schedule a new planned content item into the local SQLite calendar.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "platform": {"type": "string", "enum": ["x", "xiaohongshu", "douyin"]},
                "title": {"type": "string"},
                "scheduled_date": {"type": "string", "description": "YYYY-MM-DD"},
                "format_id": {"type": "string"},
                "notes": {"type": "string"},
            },
            "required": ["platform", "title", "scheduled_date"],
        },
    },
    {
        "name": "social_ops_list_templates",
        "description": "List all 13 visual template skins across X, Xiaohongshu, and Douyin.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "social_ops_notify",
        "description": "Send or dry-run preview a draft bundle notification via configured Feishu/WeWork/Telegram/DingTalk webhooks.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "body": {"type": "string"},
                "dry_run": {"type": "boolean"},
            },
            "required": ["title"],
        },
    },
]

RESOURCES_SPEC: list[tuple[str, str, str, str, Path]] = [
    ("social-ops://policy/x", "X (Twitter) Policy", "Read-only radar & draft guardrail policy", "application/json", REPO_ROOT / "platforms" / "x" / "policy.json"),
    ("social-ops://policy/xiaohongshu", "Xiaohongshu Policy", "5-format rotation, cooldown & jargon ban policy", "application/json", REPO_ROOT / "platforms" / "xiaohongshu" / "policy.json"),
    ("social-ops://policy/douyin", "Douyin Policy", "v3.0 video strategy, banned terms & required tags", "application/json", REPO_ROOT / "platforms" / "douyin" / "policy.json"),
    ("social-ops://schema/analytics", "Analytics Schema", "Normalized cross-platform analytics JSON Schema", "application/json", REPO_ROOT / "core" / "schemas" / "analytics.schema.json"),
    ("social-ops://schema/draft", "Content Draft Schema", "Unified platform draft JSON Schema", "application/json", REPO_ROOT / "core" / "schemas" / "content_draft.schema.json"),
    ("social-ops://schema/policy", "Platform Policy Schema", "Guardrail policy configuration JSON Schema", "application/json", REPO_ROOT / "core" / "schemas" / "platform_policy.schema.json"),
    ("social-ops://skill/social-ops", "Social Ops Skill", "Agent Skill workflow specification (SKILL.md)", "text/markdown", REPO_ROOT / "skills" / "social-ops" / "SKILL.md"),
]


def list_resources() -> list[dict[str, str]]:
    return [
        {"uri": uri, "name": name, "description": desc, "mimeType": mime}
        for uri, name, desc, mime, _path in RESOURCES_SPEC
    ]


def read_resource(uri: str) -> dict[str, Any]:
    for r_uri, _name, _desc, mime, path in RESOURCES_SPEC:
        if r_uri == uri:
            return {
                "contents": [
                    {
                        "uri": r_uri,
                        "mimeType": mime,
                        "text": path.read_text(encoding="utf-8"),
                    }
                ]
            }
    raise KeyError(f"Unknown MCP resource URI: {uri}")


def call_tool(name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
    """Execute a safe offline MCP tool by name."""
    args = arguments or {}
    if name == "social_ops_attribution":
        plat = str(args.get("platform") or "").strip().lower() or None
        return state_db.get_attribution(platform=plat)

    if name == "social_ops_check_compliance":
        return guardrails.check_content(
            platform=str(args.get("platform") or "").strip().lower(),
            title=str(args.get("title") or ""),
            body=str(args.get("body") or ""),
            format_id=str(args.get("format_id") or ""),
            target_handle=str(args.get("target_handle") or ""),
            target_url=str(args.get("target_url") or ""),
            is_reply=bool(args.get("is_reply")),
        )

    if name == "social_ops_route_topic":
        topic = str(args.get("topic") or "").strip()
        angle = str(args.get("angle") or "")
        plats = args.get("platforms") or ["x", "xiaohongshu", "douyin"]
        mode = str(args.get("mode") or "brief").strip().lower()
        if mode == "api":
            return router.generate_via_api(topic=topic, angle=angle, platforms=plats)
        return router.build_multiplatform_brief(topic=topic, angle=angle, platforms=plats)

    if name == "social_ops_list_calendar":
        month = str(args.get("month") or "").strip() or None
        plat = str(args.get("platform") or "").strip().lower() or None
        return {"items": state_db.list_calendar_items(month=month, platform=plat)}

    if name == "social_ops_schedule_item":
        return state_db.schedule_content_item(
            platform=str(args.get("platform") or ""),
            title=str(args.get("title") or ""),
            scheduled_date=str(args.get("scheduled_date") or ""),
            format_id=str(args.get("format_id") or ""),
            notes=str(args.get("notes") or ""),
        )

    if name == "social_ops_list_templates":
        return renderer.get_template_catalog()

    if name == "social_ops_notify":
        title = str(args.get("title") or "").strip()
        body = str(args.get("body") or "")
        dry_run = True if args.get("dry_run") is None else bool(args.get("dry_run"))
        return notifier.send_notification(title=title, body=body, dry_run=dry_run)

    raise KeyError(f"Unknown MCP tool: {name}")


def handle_request(req: dict[str, Any]) -> dict[str, Any] | None:
    """Process a single JSON-RPC 2.0 request and return a response dict (or None for notifications)."""
    req_id = req.get("id")
    method = req.get("method")
    params = req.get("params") if isinstance(req.get("params"), dict) else {}

    if method == "notifications/initialized" or (method and str(method).startswith("notifications/")):
        return None

    if req_id is None and method != "initialize":
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}, "resources": {}},
                "serverInfo": SERVER_INFO,
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS_SPEC}}

    if method == "resources/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"resources": list_resources()}}

    if method == "resources/read":
        uri = str(params.get("uri") or "")
        try:
            return {"jsonrpc": "2.0", "id": req_id, "result": read_resource(uri)}
        except KeyError as exc:
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": str(exc)}}

    if method == "tools/call":
        tool_name = str(params.get("name") or "")
        arguments = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
        try:
            payload = call_tool(tool_name, arguments)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(payload, ensure_ascii=False, indent=2),
                        }
                    ],
                    "isError": False,
                },
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": f"Error: {exc}"}],
                    "isError": True,
                },
            }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def _write_message(msg: dict[str, Any], framed: bool) -> None:
    encoded = json.dumps(msg, ensure_ascii=False).encode("utf-8")
    out = sys.stdout.buffer
    if framed:
        header = f"Content-Length: {len(encoded)}\r\n\r\n".encode("ascii")
        out.write(header + encoded)
    else:
        out.write(encoded + b"\n")
    out.flush()


def serve_stdio() -> int:
    """Run JSON-RPC 2.0 MCP server over stdin/stdout (supports LSP Content-Length and NDJSON)."""
    buf_in = sys.stdin.buffer
    while True:
        first_line = buf_in.readline()
        if not first_line:
            break
        stripped = first_line.strip()
        if not stripped:
            continue

        framed = False
        if stripped.lower().startswith(b"content-length:"):
            framed = True
            headers = {b"content-length": stripped.split(b":", 1)[1].strip()}
            while True:
                hdr_line = buf_in.readline()
                if not hdr_line or hdr_line in (b"\r\n", b"\n"):
                    break
                if b":" in hdr_line:
                    k, v = hdr_line.split(b":", 1)
                    headers[k.strip().lower()] = v.strip()
            length = int(headers.get(b"content-length", b"0"))
            raw_body = buf_in.read(length)
        else:
            raw_body = stripped

        try:
            req = json.loads(raw_body.decode("utf-8"))
        except Exception as exc:
            _write_message(
                {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}},
                framed=framed,
            )
            continue

        if isinstance(req, dict):
            resp = handle_request(req)
            if resp is not None:
                _write_message(resp, framed=framed)

    return 0


if __name__ == "__main__":
    raise SystemExit(serve_stdio())
