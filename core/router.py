#!/usr/bin/env python3
"""Dual-engine multi-platform content router (Subscription Agent Mode + BYOK OpenAI-compatible API)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

from core import guardrails, state_db

REPO_ROOT = Path(__file__).resolve().parent.parent
RUNTIME_DIR = REPO_ROOT / "runtime"
TASKS_DIR = RUNTIME_DIR / "tasks"
LOCAL_CONFIG_PATH = REPO_ROOT / "config" / "accounts.local.yaml"

PROVIDER_PRESETS: dict[str, dict[str, str]] = {
    "deepseek": {
        "label": "DeepSeek (¥0.01/次起)",
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
    },
    "qwen": {
        "label": "通义千问 Qwen (DashScope)",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-plus",
    },
    "gemini": {
        "label": "Google Gemini (OpenAI 兼容端点)",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "model": "gemini-2.5-flash",
    },
    "openai": {
        "label": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
    },
    "openrouter": {
        "label": "OpenRouter",
        "base_url": "https://openrouter.ai/api/v1",
        "model": "google/gemini-2.5-flash",
    },
    "custom": {
        "label": "自定义 OpenAI 兼容端点",
        "base_url": "",
        "model": "",
    },
}

XHS_ALL_FORMATS = [
    "life_comic",
    "community_chat",
    "honest_review",
    "opinion_note",
    "light_infographic",
]


def _strip_yaml_scalar(raw: str) -> str:
    val = raw.split("#", 1)[0].strip()
    if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
        return val[1:-1]
    return val


def _mask_key(key: str) -> str:
    clean = (key or "").strip()
    if not clean:
        return ""
    tail = clean[-4:] if len(clean) >= 4 else clean
    return f"••••{tail}"


def _parse_llm_yaml(path: Path) -> dict[str, str]:
    cfg = {
        "provider_preset": "deepseek",
        "base_url": PROVIDER_PRESETS["deepseek"]["base_url"],
        "model": PROVIDER_PRESETS["deepseek"]["model"],
        "api_key": "",
    }
    if not path.exists():
        return cfg

    in_llm = False
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        if not raw_line.strip() or raw_line.lstrip().startswith("#"):
            continue
        indent = len(raw_line) - len(raw_line.lstrip(" "))
        line = raw_line.strip()
        if indent == 0:
            in_llm = line.startswith("llm:")
            continue
        if in_llm and indent >= 2 and ":" in line:
            k, v = line.split(":", 1)
            key = k.strip()
            if key in cfg:
                cfg[key] = _strip_yaml_scalar(v)
    return cfg


def load_llm_config() -> dict[str, Any]:
    cfg = _parse_llm_yaml(LOCAL_CONFIG_PATH)
    env_override = False
    if os.environ.get("LLM_BASE_URL"):
        cfg["base_url"] = os.environ["LLM_BASE_URL"].strip()
        env_override = True
    if os.environ.get("LLM_MODEL"):
        cfg["model"] = os.environ["LLM_MODEL"].strip()
        env_override = True
    if os.environ.get("LLM_API_KEY"):
        cfg["api_key"] = os.environ["LLM_API_KEY"].strip()
        env_override = True
    cfg["env_override"] = env_override
    return cfg


def save_llm_config(
    *,
    provider_preset: str = "deepseek",
    base_url: str = "",
    model: str = "",
    api_key: str | None = None,
    clear_key: bool = False,
) -> dict[str, Any]:
    """Persist BYOK LLM config into gitignored config/accounts.local.yaml."""
    existing = _parse_llm_yaml(LOCAL_CONFIG_PATH)
    if clear_key:
        final_key = ""
    else:
        final_key = existing["api_key"] if (api_key is None or not api_key.strip()) else api_key.strip()
    preset = provider_preset if provider_preset in PROVIDER_PRESETS else "custom"
    final_base = (base_url or PROVIDER_PRESETS[preset]["base_url"]).strip()
    final_model = (model or PROVIDER_PRESETS[preset]["model"]).strip()

    block = (
        "llm:\n"
        f'  provider_preset: "{preset}"\n'
        f'  base_url: "{final_base}"\n'
        f'  model: "{final_model}"\n'
        f'  api_key: "{final_key}"\n'
    )

    if LOCAL_CONFIG_PATH.exists():
        lines = LOCAL_CONFIG_PATH.read_text(encoding="utf-8").splitlines(keepends=True)
        out: list[str] = []
        skip_llm = False
        replaced = False
        for ln in lines:
            stripped = ln.strip()
            indent = len(ln) - len(ln.lstrip(" ")) if stripped else 999
            if indent == 0 and stripped.startswith("llm:"):
                out.append(block)
                skip_llm = True
                replaced = True
                continue
            if skip_llm:
                if stripped and not stripped.startswith("#") and indent == 0:
                    skip_llm = False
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

    return get_llm_status()


def get_llm_status() -> dict[str, Any]:
    cfg = load_llm_config()
    return {
        "configured": bool(cfg.get("api_key")),
        "provider_preset": cfg.get("provider_preset", "deepseek"),
        "base_url": cfg.get("base_url", ""),
        "model": cfg.get("model", ""),
        "masked_key": _mask_key(cfg.get("api_key", "")),
        "env_override": bool(cfg.get("env_override")),
        "presets": PROVIDER_PRESETS,
    }


def _eligible_xhs_formats(cooldowns: dict[str, Any]) -> list[str]:
    last_2 = set(cooldowns.get("last_2_formats") or [])
    blocked_info = bool(cooldowns.get("light_infographic_blocked"))
    eligible = []
    for fid in XHS_ALL_FORMATS:
        if fid in last_2:
            continue
        if fid == "light_infographic" and blocked_info:
            continue
        eligible.append(fid)
    return eligible or ["life_comic", "honest_review"]


def build_multiplatform_brief(
    *,
    topic: str,
    angle: str = "",
    platforms: list[str] | tuple[str, ...] = ("x", "xiaohongshu", "douyin"),
) -> dict[str, Any]:
    """Generate a structured, context-aware prompt & task package ($0 API cost)."""
    clean_topic = (topic or "").strip()
    if not clean_topic:
        raise ValueError("Topic is required.")

    clean_platforms = [p for p in platforms if p in ("x", "xiaohongshu", "douyin")]
    if not clean_platforms:
        clean_platforms = ["x", "xiaohongshu", "douyin"]

    attr = state_db.get_attribution()
    cooldowns = attr.get("active_cooldowns", {}).get("xiaohongshu", {})
    eligible_xhs = _eligible_xhs_formats(cooldowns)

    policies = {p: guardrails.load_policy(p) for p in clean_platforms}
    top_formats_lines = []
    for row in (attr.get("formats") or [])[:9]:
        top_formats_lines.append(
            f"- [{row['platform']}] {row['format_id']}: avg_views={row['avg_views']}, max={row['max_views']}, n={row['item_count']}"
        )

    schema_sections = []
    rules_sections = []

    if "x" in clean_platforms:
        xp = policies["x"]
        schema_sections.append(
            '  "x": {\n'
            '    "main_post": "Pure English Hong Kong / Wall-Street trading-desk peer commentary (120-220 words or crisp 3-line observation; ZERO Chinese, ZERO hashtags, ZERO URLs)",\n'
            '    "card_headline": "Short 4-6 word macro desk headline",\n'
            '    "card_metrics": [{"label": "METRIC", "value": "VALUE", "sub": "context"}],\n'
            '    "reply_angle": "1-2 sentence peer conversation starter for 3K-80K accounts (no generic praise)"\n'
            "  }"
        )
        rules_sections.append(
            "### X (Twitter) Hard Rules\n"
            "- 100% pure English only; zero hashtags; zero external URLs in main post.\n"
            f"- Banned clichés: {', '.join(xp.get('banned_phrases') or [])}.\n"
            f"- Banned mega-bot targets: {', '.join(xp.get('banned_reply_accounts') or [])}."
        )

    if "xiaohongshu" in clean_platforms:
        xhsp = policies["xiaohongshu"]
        schema_sections.append(
            '  "xiaohongshu": {\n'
            f'    "format_id": "{eligible_xhs[0]} (must be one of: {", ".join(eligible_xhs)})",\n'
            '    "title": "<=20字生活化标题，禁止Skill/Agent/Workflow/MCP黑话，最多1个感叹号",\n'
            '    "body": "口语化真人分享正文（含具体时间/金额细节，混合短句，无AI套话）",\n'
            '    "hashtags": ["#AI夜校", "#普通人用AI", "#生活碎片"],\n'
            '    "slide_outline": ["图1封面文案", "图2核心生活切片", "图3收尾互动问题"]\n'
            "  }"
        )
        rules_sections.append(
            "### 小红书 (Xiaohongshu) Hard Rules\n"
            f"- Eligible `format_id`s right now (cooldown-filtered): `{', '.join(eligible_xhs)}`.\n"
            f"- Title <= {xhsp.get('max_title_chars', 20)} chars; max {xhsp.get('max_exclamations', 1)} exclamation mark total.\n"
            f"- 7-day '把XX发给/丢给ai' syntax used recently: {cooldowns.get('ba_pattern_used_last_7d', False)}.\n"
            f"- Banned dev jargon: {', '.join(xhsp.get('banned_jargon') or [])}.\n"
            f"- Banned AI clichés: {', '.join(xhsp.get('banned_phrases') or [])}.\n"
            f"- Domestic compliance ban: {', '.join(xhsp.get('banned_compliance_terms') or [])}."
        )

    if "douyin" in clean_platforms:
        dyp = policies["douyin"]
        schema_sections.append(
            '  "douyin": {\n'
            '    "title": "抖音发布标题（必须包含 #AI #AIGC #AI新星计划 #抖音前沿科技首发计划，严禁跨平台词/报价/扣1）",\n'
            '    "hook_2s": "前2秒反常识或热搜冲突开场白",\n'
            '    "debate_cta": "结尾锋利二选一站队提问（禁用你觉得呢/评论区聊聊）",\n'
            '    "voice": "zh-CN-XiaoxiaoNeural 或 zh-CN-YunxiNeural 或 zh-CN-YunjianNeural",\n'
            '    "beats": [\n'
            '      {"id": "01", "headline": "大字标题", "narration": "口播文案(30-45秒总时长共6幕)", "subtitle": "字幕"}\n'
            "    ]\n"
            "  }"
        )
        rules_sections.append(
            "### 抖音 (Douyin) Hard Rules\n"
            "- 30-45s pacing (6-7 beats), mass-relatable language (no technical parameters or library jargon).\n"
            "- Must include a sharp two-sided debate CTA; ban '你觉得呢' / '评论区聊聊'.\n"
            f"- Banned throttling terms: {', '.join(dyp.get('banned_phrases') or [])}.\n"
            f"- Required hashtags in title: {' '.join(dyp.get('required_hashtags') or [])}."
        )

    from core import workspaces as _workspaces

    brand_kit_block = _workspaces.format_brand_kit_prompt_context()
    brand_kit_section = f"\n\n{brand_kit_block}\n" if brand_kit_block else "\n"

    prompt_md = (
        "# Multi-Platform Social Ops Routing Task (1 Topic -> 3 Native Formats)\n\n"
        f"- **Topic**: {clean_topic}\n"
        f"- **Angle / User Note**: {angle.strip() or 'Pick the sharpest native angle per platform'}\n"
        f"- **Target Platforms**: {', '.join(clean_platforms)}"
        + brand_kit_section
        + "\n## Live Historical Attribution (From `runtime/state.db`)\n"
        + ("\n".join(top_formats_lines) if top_formats_lines else "- No historical data yet; follow baseline playbooks.")
        + "\n\n## Hard Compliance & Cooldown Constraints\n"
        + "\n\n".join(rules_sections)
        + "\n\n## Required Output (Return ONLY Valid JSON Matching This Schema)\n"
        "```json\n{\n"
        + ",\n".join(schema_sections)
        + "\n}\n```\n"
    )

    now = datetime.now().astimezone()
    task_id = f"task_{now.strftime('%Y%m%d_%H%M%S')}"
    TASKS_DIR.mkdir(parents=True, exist_ok=True)
    # Disambiguate if two tasks generated within the same second.
    suffix = 1
    while (TASKS_DIR / f"{task_id}.json").exists():
        suffix += 1
        task_id = f"task_{now.strftime('%Y%m%d_%H%M%S')}_{suffix}"

    task = {
        "task_id": task_id,
        "created_at": now.isoformat(timespec="seconds"),
        "topic": clean_topic,
        "angle": angle.strip(),
        "platforms": clean_platforms,
        "mode": "subscription_brief",
        "eligible_xhs_formats": eligible_xhs,
        "prompt_md": prompt_md,
        "bundle": None,
        "compliance": None,
    }
    (TASKS_DIR / f"{task_id}.json").write_text(json.dumps(task, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (TASKS_DIR / f"{task_id}.md").write_text(prompt_md, encoding="utf-8")
    return task


def _extract_json_object(raw: str | dict[str, Any]) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    text = (raw or "").strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", text, re.IGNORECASE)
    if fence:
        text = fence.group(1).strip()
    try:
        obj = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end <= start:
            raise ValueError("Could not find valid JSON object in output.")
        obj = json.loads(text[start : end + 1])
    if not isinstance(obj, dict):
        raise ValueError("Parsed output must be a JSON object.")
    return obj


def validate_bundle(bundle: dict[str, Any]) -> dict[str, Any]:
    """Run offline guardrails across each platform section in a generated bundle."""
    results: dict[str, Any] = {}
    all_passed = True

    if isinstance(bundle.get("x"), dict):
        x_item = bundle["x"]
        r = guardrails.check_content(
            platform="x",
            title=str(x_item.get("card_headline") or ""),
            body=str(x_item.get("main_post") or ""),
        )
        results["x"] = r
        all_passed = all_passed and r["passed"]

    if isinstance(bundle.get("xiaohongshu"), dict):
        xhs = bundle["xiaohongshu"]
        r = guardrails.check_content(
            platform="xiaohongshu",
            title=str(xhs.get("title") or ""),
            body=str(xhs.get("body") or ""),
            format_id=str(xhs.get("format_id") or ""),
        )
        results["xiaohongshu"] = r
        all_passed = all_passed and r["passed"]

    if isinstance(bundle.get("douyin"), dict):
        dy = bundle["douyin"]
        ep_shape = {
            "publish": {"title": str(dy.get("title") or "")},
            "cover": {
                "title_line1": str(dy.get("hook_2s") or ""),
                "sub": str(dy.get("debate_cta") or ""),
            },
            "beats": dy.get("beats") if isinstance(dy.get("beats"), list) else [],
        }
        r = guardrails.check_content(
            platform="douyin",
            title=str(dy.get("title") or ""),
            body=f"{dy.get('hook_2s') or ''}\n{dy.get('debate_cta') or ''}",
            episode_data=ep_shape,
        )
        results["douyin"] = r
        all_passed = all_passed and r["passed"]

    return {"all_passed": all_passed, "platforms": results}


def import_agent_result(task_id: str, raw_json: str | dict[str, Any]) -> dict[str, Any]:
    """Attach & validate JSON output returned by a Subscription Agent (Antigravity/Claude)."""
    task_file = TASKS_DIR / f"{task_id}.json"
    if not task_file.exists():
        raise FileNotFoundError(f"Task not found: {task_id}")
    task = json.loads(task_file.read_text(encoding="utf-8"))
    bundle = _extract_json_object(raw_json)
    compliance = validate_bundle(bundle)
    task["bundle"] = bundle
    task["compliance"] = compliance
    task["updated_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    task_file.write_text(json.dumps(task, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return task


def autofix_task_bundle(task_id: str) -> dict[str, Any]:
    """Run deterministic guardrails.auto_fix_content across every platform inside a Creator task bundle."""
    task_file = TASKS_DIR / f"{task_id}.json"
    if not task_file.exists():
        raise FileNotFoundError(f"Task not found: {task_id}")
    task = json.loads(task_file.read_text(encoding="utf-8"))
    bundle = task.get("bundle")
    if not isinstance(bundle, dict):
        raise ValueError("Task has no generated bundle to fix.")

    all_changes: dict[str, list[str]] = {}

    if isinstance(bundle.get("x"), dict):
        xd = bundle["x"]
        res_x = guardrails.auto_fix_content(
            platform="x",
            title=str(xd.get("card_headline") or ""),
            body=str(xd.get("main_post") or ""),
            is_reply=False,
        )
        if "card_headline" in xd:
            xd["card_headline"] = res_x["title"]
        xd["main_post"] = res_x["body"]
        if res_x["changes"]:
            all_changes["x"] = res_x["changes"]

    if isinstance(bundle.get("xiaohongshu"), dict):
        xh = bundle["xiaohongshu"]
        res_xhs = guardrails.auto_fix_content(
            platform="xiaohongshu",
            title=str(xh.get("title") or ""),
            body=str(xh.get("body") or ""),
            format_id=str(xh.get("format_id") or ""),
        )
        xh["title"] = res_xhs["title"]
        xh["body"] = res_xhs["body"]
        if res_xhs["changes"]:
            all_changes["xiaohongshu"] = res_xhs["changes"]

    if isinstance(bundle.get("douyin"), dict):
        dy = bundle["douyin"]
        dy_changes: list[str] = []
        pub_title = str(dy.get("title") or (dy.get("publish") or {}).get("title") or "")
        res_dy_title = guardrails.auto_fix_content(platform="douyin", title=pub_title, body="")
        dy["title"] = res_dy_title["title"]
        if isinstance(dy.get("publish"), dict):
            dy["publish"]["title"] = res_dy_title["title"]
        dy_changes.extend(res_dy_title["changes"])

        for field in ("hook_2s", "debate_cta"):
            val = str(dy.get(field) or "")
            if val:
                res_f = guardrails.auto_fix_content(platform="douyin", title=dy["title"], body=val)
                if res_f["body"] != val:
                    dy[field] = res_f["body"]
                    for ch in res_f["changes"]:
                        if not ch.startswith("Appended required hashtags") and ch not in dy_changes:
                            dy_changes.append(ch)

        beats = dy.get("beats") if isinstance(dy.get("beats"), list) else []
        for beat in beats:
            if not isinstance(beat, dict):
                continue
            for bkey in ("headline", "narration", "subtitle"):
                bval = str(beat.get(bkey) or "")
                if bval:
                    res_b = guardrails.auto_fix_content(platform="douyin", title=dy["title"], body=bval)
                    if res_b["body"] != bval:
                        beat[bkey] = res_b["body"]
                        for ch in res_b["changes"]:
                            if not ch.startswith("Appended required hashtags") and ch not in dy_changes:
                                dy_changes.append(ch)
        if dy_changes:
            all_changes["douyin"] = dy_changes

    task["bundle"] = bundle
    task["compliance"] = validate_bundle(bundle)
    task["autofix_changes"] = all_changes
    task["updated_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    task_file.write_text(json.dumps(task, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return task


def apply_presets_to_task(task_id: str, x_preset: str = "", xhs_preset: str = "") -> dict[str, Any]:
    """Bind saved workspace Brand Style Presets onto a Creator task bundle."""
    from core import workspaces  # noqa: WPS433

    task_file = TASKS_DIR / f"{task_id}.json"
    if not task_file.exists():
        raise FileNotFoundError(f"Task not found: {task_id}")
    task = json.loads(task_file.read_text(encoding="utf-8"))
    bundle = task.get("bundle")
    if not isinstance(bundle, dict):
        raise ValueError("Task has no generated bundle yet. Generate or import JSON first.")

    presets = workspaces.list_presets()
    applied: dict[str, str] = {}

    if (x_preset or "").strip() and isinstance(bundle.get("x"), dict):
        hit = next((p for p in presets if p.get("platform") == "x" and p.get("name") == x_preset.strip()), None)
        if not hit:
            raise ValueError(f"X preset not found: {x_preset}")
        cfg = hit.get("config") or {}
        if cfg.get("card_style"):
            bundle["x"]["card_style"] = str(cfg["card_style"]).strip()
        if cfg.get("desk_note"):
            bundle["x"]["desk_note"] = str(cfg["desk_note"]).strip()
        applied["x"] = str(hit["name"])

    if (xhs_preset or "").strip() and isinstance(bundle.get("xiaohongshu"), dict):
        hit = next(
            (p for p in presets if p.get("platform") == "xiaohongshu" and p.get("name") == xhs_preset.strip()), None
        )
        if not hit:
            raise ValueError(f"Xiaohongshu preset not found: {xhs_preset}")
        cfg = hit.get("config") or {}
        if cfg.get("format_id"):
            bundle["xiaohongshu"]["format_id"] = str(cfg["format_id"]).strip()
        if cfg.get("hashtags"):
            raw_tags = cfg["hashtags"]
            if isinstance(raw_tags, list):
                bundle["xiaohongshu"]["hashtags"] = [str(t).strip() for t in raw_tags if str(t).strip()]
            elif isinstance(raw_tags, str):
                bundle["xiaohongshu"]["hashtags"] = [t.strip() for t in re.split(r"[\s,;]+", raw_tags) if t.strip()]
        applied["xiaohongshu"] = str(hit["name"])

    task["bundle"] = bundle
    task["applied_presets"] = {**(task.get("applied_presets") or {}), **applied}
    task["compliance"] = validate_bundle(bundle)
    task["updated_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    task_file.write_text(json.dumps(task, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return task


def _call_chat_completions(cfg: dict[str, Any], messages: list[dict[str, str]]) -> str:
    base = cfg["base_url"].rstrip("/")
    url = f"{base}/chat/completions"
    payload = {
        "model": cfg["model"],
        "messages": messages,
        "temperature": 0.7,
    }
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {cfg['api_key']}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err_text = exc.read().decode("utf-8", errors="replace")[:400]
        raise RuntimeError(f"LLM API HTTP {exc.code}: {err_text}") from exc
    except Exception as exc:
        raise RuntimeError(f"LLM API request failed: {exc}") from exc

    try:
        return str(data["choices"][0]["message"]["content"])
    except Exception as exc:
        raise RuntimeError(f"Unexpected LLM response shape: {data}") from exc


def generate_via_api(
    *,
    topic: str,
    angle: str = "",
    platforms: list[str] | tuple[str, ...] = ("x", "xiaohongshu", "douyin"),
    auto_repair: bool = True,
) -> dict[str, Any]:
    """Mode B: Call user-supplied OpenAI-compatible API, validate, and optionally auto-repair once."""
    cfg = load_llm_config()
    if not cfg.get("api_key"):
        raise ValueError("未配置 BYOK API Key；可在设置中填写 DeepSeek/Qwen/OpenAI Key，或直接使用零成本「订阅制任务单」模式。")
    if not cfg.get("base_url") or not cfg.get("model"):
        raise ValueError("LLM base_url 和 model 不能为空。")

    task = build_multiplatform_brief(topic=topic, angle=angle, platforms=platforms)
    messages = [
        {
            "role": "system",
            "content": "You are a senior multi-platform social media editor. Strictly return valid JSON only, matching every platform guardrail.",
        },
        {"role": "user", "content": task["prompt_md"]},
    ]
    raw_reply = _call_chat_completions(cfg, messages)
    bundle = _extract_json_object(raw_reply)
    compliance = validate_bundle(bundle)

    repaired = False
    if auto_repair and not compliance["all_passed"]:
        errs = []
        for plat, res in compliance["platforms"].items():
            for err in res.get("errors") or []:
                errs.append(f"[{plat}] {err}")
        repair_prompt = (
            "Your previous JSON failed offline compliance guardrails with these exact errors:\n"
            + "\n".join(f"- {e}" for e in errs)
            + "\n\nFix ONLY the offending fields and return the complete corrected valid JSON object."
        )
        messages.append({"role": "assistant", "content": json.dumps(bundle, ensure_ascii=False)})
        messages.append({"role": "user", "content": repair_prompt})
        raw_retry = _call_chat_completions(cfg, messages)
        bundle = _extract_json_object(raw_retry)
        compliance = validate_bundle(bundle)
        repaired = True

    task["mode"] = "byok_api"
    task["model_used"] = cfg["model"]
    task["auto_repaired"] = repaired
    task["bundle"] = bundle
    task["compliance"] = compliance
    task["updated_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    (TASKS_DIR / f"{task['task_id']}.json").write_text(
        json.dumps(task, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return task


def delete_task(task_id: str) -> dict[str, Any]:
    """Delete a saved Creator task (.json and .md) from runtime/tasks/."""
    tid = (task_id or "").strip()
    if not re.fullmatch(r"task_[A-Za-z0-9_-]+", tid):
        raise ValueError(f"Invalid task_id: {task_id}")
    tasks_root = TASKS_DIR.resolve()
    json_path = (tasks_root / f"{tid}.json").resolve()
    md_path = (tasks_root / f"{tid}.md").resolve()
    if not json_path.is_relative_to(tasks_root) or not json_path.is_file():
        raise FileNotFoundError(f"Task not found: {tid}")
    json_path.unlink(missing_ok=True)
    if md_path.is_relative_to(tasks_root):
        md_path.unlink(missing_ok=True)
    return {"ok": True, "deleted": tid}


def list_tasks(limit: int = 15) -> list[dict[str, Any]]:
    if not TASKS_DIR.exists():
        return []
    files = sorted(TASKS_DIR.glob("task_*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    out: list[dict[str, Any]] = []
    for f in files[:limit]:
        try:
            obj = json.loads(f.read_text(encoding="utf-8"))
            out.append(obj)
        except Exception:
            continue
    return out


def apply_x_draft(task_id: str) -> dict[str, Any]:
    """Write the generated X section of a task to runtime/x/daily_drafts.md."""
    task_file = TASKS_DIR / f"{task_id}.json"
    if not task_file.exists():
        raise FileNotFoundError(f"Task not found: {task_id}")
    task = json.loads(task_file.read_text(encoding="utf-8"))
    x_data = (task.get("bundle") or {}).get("x")
    if not isinstance(x_data, dict):
        raise ValueError("Task does not contain generated X draft content.")

    now = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z")
    metrics_lines = []
    for m in x_data.get("card_metrics") or []:
        if isinstance(m, dict):
            metrics_lines.append(f"- **{m.get('label', '')}**: `{m.get('value', '')}` ({m.get('sub', '')})")

    md = (
        f"# Daily X Drafts — {now}\n\n"
        f"- **Source Task**: `{task_id}` (`{task.get('topic', '')}`)\n\n"
        "## 1. Original Main Post Draft (Pure English)\n\n"
        f"```text\n{x_data.get('main_post', '').strip()}\n```\n\n"
        "## 2. Suggested Data Card Outline\n\n"
        f"- **Headline**: {x_data.get('card_headline', '')}\n"
        + ("\n".join(metrics_lines) + "\n\n" if metrics_lines else "\n")
        + "## 3. Mid-Tier Peer Reply Angle\n\n"
        f"```text\n{x_data.get('reply_angle', '').strip()}\n```\n"
    )

    out_path = RUNTIME_DIR / "x" / "daily_drafts.md"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(md, encoding="utf-8")
    return {"ok": True, "path": str(out_path), "drafts_md": md}


def _canonical_draft_payload(draft: dict[str, Any]) -> str:
    stripped = {k: v for k, v in draft.items() if k != "updated_at"}
    return json.dumps(stripped, ensure_ascii=False, sort_keys=True)


def _draft_label(platform: str, draft: dict[str, Any]) -> str:
    if platform == "x":
        raw = str(draft.get("card_headline") or draft.get("main_post") or "X Draft")
    else:
        raw = str(draft.get("title") or draft.get("body") or "Xiaohongshu Draft")
    return raw.strip().splitlines()[0][:48] if raw.strip() else f"{platform} draft"


def _snapshot_draft_if_changed(platform: str, new_draft: dict[str, Any], max_revisions: int = 15) -> str | None:
    """Snapshot existing current_draft.json into runtime/{platform}/history/ before overwriting."""
    if platform not in ("x", "xiaohongshu"):
        return None
    cur_path = RUNTIME_DIR / platform / "current_draft.json"
    if not cur_path.is_file():
        return None
    try:
        prev = json.loads(cur_path.read_text(encoding="utf-8"))
        if not isinstance(prev, dict):
            return None
    except Exception:
        return None

    prev_canon = _canonical_draft_payload(prev)
    if prev_canon == _canonical_draft_payload(new_draft):
        return None

    hist_dir = RUNTIME_DIR / platform / "history"
    hist_dir.mkdir(parents=True, exist_ok=True)
    now = datetime.now().astimezone()
    digest = hashlib.sha1(prev_canon.encode("utf-8")).hexdigest()[:6]
    ver_id = f"rev_{now.strftime('%Y%m%d_%H%M%S')}_{digest}"
    suffix = 1
    while (hist_dir / f"{ver_id}.json").exists():
        suffix += 1
        ver_id = f"rev_{now.strftime('%Y%m%d_%H%M%S')}_{digest}_{suffix}"

    record = {
        "version_id": ver_id,
        "saved_at": now.isoformat(timespec="seconds"),
        "label": _draft_label(platform, prev),
        "platform": platform,
        "draft": prev,
    }
    (hist_dir / f"{ver_id}.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    files = sorted(hist_dir.glob("rev_*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    for stale in files[max_revisions:]:
        try:
            stale.unlink()
        except OSError:
            pass
    return ver_id


def list_draft_history(platform: str, limit: int = 15) -> list[dict[str, Any]]:
    """Return recent saved draft revision metadata for X or Xiaohongshu (newest first)."""
    plat = (platform or "").strip().lower()
    if plat not in ("x", "xiaohongshu"):
        raise ValueError(f"Draft history unsupported for platform: {platform}")
    hist_dir = RUNTIME_DIR / plat / "history"
    if not hist_dir.is_dir():
        return []
    files = sorted(hist_dir.glob("rev_*.json"), key=lambda p: (p.stat().st_mtime, p.name), reverse=True)
    items: list[dict[str, Any]] = []
    for f in files[: max(1, min(limit, 30))]:
        try:
            rec = json.loads(f.read_text(encoding="utf-8"))
            if not isinstance(rec, dict) or not isinstance(rec.get("draft"), dict):
                continue
            d = rec["draft"]
            items.append(
                {
                    "version_id": str(rec.get("version_id") or f.stem),
                    "saved_at": str(rec.get("saved_at") or ""),
                    "label": str(rec.get("label") or _draft_label(plat, d)),
                    "style": str(d.get("card_style") if plat == "x" else d.get("format_id") or ""),
                    "status": str(d.get("status") or "draft"),
                }
            )
        except Exception:
            continue
    return items


def save_x_draft_files(draft: dict[str, Any]) -> dict[str, Any]:
    """Persist structured X draft JSON (snapshotting previous revision) and regenerated daily_drafts.md."""
    x_dir = RUNTIME_DIR / "x"
    x_dir.mkdir(parents=True, exist_ok=True)
    now = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z")

    clean = {
        "main_post": str(draft.get("main_post") or "").strip(),
        "cn_note": str(draft.get("cn_note") or "").strip(),
        "card_headline": str(draft.get("card_headline") or "").strip(),
        "card_style": str(draft.get("card_style") or "terminal_dark").strip(),
        "eyebrow": str(draft.get("eyebrow") or "").strip(),
        "badge": str(draft.get("badge") or "").strip(),
        "desk_note": str(draft.get("desk_note") or "").strip(),
        "card_metrics": draft.get("card_metrics") if isinstance(draft.get("card_metrics"), list) else [],
        "reply_targets": draft.get("reply_targets") if isinstance(draft.get("reply_targets"), list) else [],
        "status": str(draft.get("status") or "draft"),
        "updated_at": now,
    }
    snap_id = _snapshot_draft_if_changed("x", clean)
    (x_dir / "current_draft.json").write_text(json.dumps(clean, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    replies_md = []
    for idx, r in enumerate(clean["reply_targets"], 1):
        if not isinstance(r, dict):
            continue
        replies_md.append(
            f"### Target #{idx}: `{r.get('handle', '@peer')}`\n"
            f"- **URL**: {r.get('url', '')}\n"
            f"- **Note**: {r.get('note', '')}\n\n"
            f"```text\n{str(r.get('reply', '')).strip()}\n```"
        )

    md = (
        f"# Daily X Drafts — {now}\n\n"
        f"- **Status**: `{clean['status']}`\n"
        + (f"- **中文备忘**: {clean['cn_note']}\n" if clean["cn_note"] else "")
        + "\n## 1. Original Main Post Draft (Pure English)\n\n"
        f"```text\n{clean['main_post']}\n```\n\n"
        + ("## 2. Mid-Tier Peer Reply Drafts\n\n" + "\n\n".join(replies_md) + "\n" if replies_md else "")
    )
    (x_dir / "daily_drafts.md").write_text(md, encoding="utf-8")
    return {"ok": True, "draft": clean, "drafts_md": md, "snapshot_id": snap_id}


def save_xhs_draft_files(draft: dict[str, Any]) -> dict[str, Any]:
    """Persist structured Xiaohongshu draft JSON and snapshot previous revision."""
    xhs_dir = RUNTIME_DIR / "xiaohongshu"
    xhs_dir.mkdir(parents=True, exist_ok=True)
    raw_tags = draft.get("hashtags")
    if isinstance(raw_tags, list):
        hashtags = [str(t).strip() for t in raw_tags if str(t).strip()]
    elif isinstance(raw_tags, str):
        hashtags = [t.strip() for t in re.split(r"[\s,;]+", raw_tags) if t.strip()]
    else:
        hashtags = []

    raw_slides = draft.get("slides")
    if isinstance(raw_slides, list):
        slides = [str(s).strip() for s in raw_slides if str(s).strip()]
    else:
        slides = []

    clean: dict[str, Any] = {
        "format_id": str(draft.get("format_id") or "life_comic").strip(),
        "title": str(draft.get("title") or "").strip(),
        "body": str(draft.get("body") or "").strip(),
        "hashtags": hashtags,
        "slides": slides,
        "status": str(draft.get("status") or "draft"),
        "updated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    if draft.get("source_task"):
        clean["source_task"] = str(draft["source_task"])

    snap_id = _snapshot_draft_if_changed("xiaohongshu", clean)
    (xhs_dir / "current_draft.json").write_text(json.dumps(clean, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"ok": True, "draft": clean, "snapshot_id": snap_id}


def rollback_draft(platform: str, version_id: str) -> dict[str, Any]:
    """Restore a previously snapshotted revision for X or Xiaohongshu (snapshotting current state first)."""
    plat = (platform or "").strip().lower()
    if plat not in ("x", "xiaohongshu"):
        raise ValueError(f"Draft rollback unsupported for platform: {platform}")
    vid = (version_id or "").strip()
    if not re.fullmatch(r"rev_[A-Za-z0-9_-]+", vid):
        raise ValueError(f"Invalid version_id: {version_id}")

    hist_dir = (RUNTIME_DIR / plat / "history").resolve()
    rev_file = (hist_dir / f"{vid}.json").resolve()
    if not rev_file.is_relative_to(hist_dir) or not rev_file.is_file():
        raise FileNotFoundError(f"Draft revision not found: {vid}")

    rec = json.loads(rev_file.read_text(encoding="utf-8"))
    old_draft = rec.get("draft")
    if not isinstance(old_draft, dict):
        raise ValueError(f"Corrupted draft revision: {vid}")

    res = save_x_draft_files(old_draft) if plat == "x" else save_xhs_draft_files(old_draft)
    return {
        "ok": True,
        "platform": plat,
        "restored_version": vid,
        "draft": res["draft"],
        "history": list_draft_history(plat),
    }


def _fmt_diff_val(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, list):
        if all(isinstance(x, str) for x in val):
            return "\n".join(val)
        return json.dumps(val, ensure_ascii=False, indent=2)
    if isinstance(val, dict):
        return json.dumps(val, ensure_ascii=False, indent=2)
    return str(val)


def diff_draft_version(
    platform: str,
    version_id: str,
    current_draft: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a structured field-by-field comparison between a saved revision and current draft."""
    plat = (platform or "").strip().lower()
    if plat not in ("x", "xiaohongshu"):
        raise ValueError(f"Draft diff unsupported for platform: {platform}")
    vid = (version_id or "").strip()
    if not re.fullmatch(r"rev_[A-Za-z0-9_-]+", vid):
        raise ValueError(f"Invalid version_id: {version_id}")

    hist_dir = (RUNTIME_DIR / plat / "history").resolve()
    rev_file = (hist_dir / f"{vid}.json").resolve()
    if not rev_file.is_relative_to(hist_dir) or not rev_file.is_file():
        raise FileNotFoundError(f"Draft revision not found: {vid}")

    rec = json.loads(rev_file.read_text(encoding="utf-8"))
    old_draft = rec.get("draft")
    if not isinstance(old_draft, dict):
        raise ValueError(f"Corrupted draft revision: {vid}")

    if isinstance(current_draft, dict):
        cur = current_draft
    else:
        cur_path = RUNTIME_DIR / plat / "current_draft.json"
        cur = json.loads(cur_path.read_text(encoding="utf-8")) if cur_path.is_file() else {}

    field_specs = (
        [
            ("card_style", "卡片皮肤 (card_style)"),
            ("card_headline", "卡片标题 (Headline)"),
            ("main_post", "纯英文主贴 (main_post)"),
            ("desk_note", "底部备注 (desk_note)"),
            ("card_metrics", "卡片指标 (card_metrics)"),
        ]
        if plat == "x"
        else [
            ("format_id", "视觉版式 (format_id)"),
            ("title", "笔记标题 (title)"),
            ("body", "笔记正文 (body)"),
            ("hashtags", "话题标签 (hashtags)"),
            ("slides", "分卡文案 (slides)"),
        ]
    )

    fields: list[dict[str, Any]] = []
    changed_count = 0
    for key, label in field_specs:
        old_txt = _fmt_diff_val(old_draft.get(key))
        new_txt = _fmt_diff_val(cur.get(key))
        changed = old_txt.strip() != new_txt.strip()
        if changed:
            changed_count += 1
        fields.append(
            {
                "key": key,
                "label": label,
                "old": old_txt,
                "current": new_txt,
                "changed": changed,
            }
        )

    return {
        "ok": True,
        "platform": plat,
        "version_id": vid,
        "saved_at": str(rec.get("saved_at") or ""),
        "label": str(rec.get("label") or ""),
        "changed_count": changed_count,
        "fields": fields,
    }


def dispatch_task_to_studios(task_id: str, x_preset: str = "", xhs_preset: str = "") -> dict[str, Any]:
    """Dispatch all 3 generated platform sections of a Creator task into live Studio draft stores."""
    if (x_preset or "").strip() or (xhs_preset or "").strip():
        task = apply_presets_to_task(task_id, x_preset=x_preset, xhs_preset=xhs_preset)
    else:
        task_file = TASKS_DIR / f"{task_id}.json"
        if not task_file.exists():
            raise FileNotFoundError(f"Task not found: {task_id}")
        task = json.loads(task_file.read_text(encoding="utf-8"))
    bundle = task.get("bundle")
    if not isinstance(bundle, dict):
        raise ValueError("Task has no generated bundle yet. Generate or import JSON first.")

    dispatched: dict[str, Any] = {}

    if isinstance(bundle.get("x"), dict):
        xd = bundle["x"]
        save_x_draft_files(
            {
                "main_post": xd.get("main_post", ""),
                "cn_note": f"来源选题：{task.get('topic', '')}",
                "card_headline": xd.get("card_headline", task.get("topic", "")),
                "card_style": xd.get("card_style") or "terminal_dark",
                "desk_note": xd.get("desk_note") or xd.get("reply_angle", ""),
                "card_metrics": xd.get("card_metrics") or [],
                "reply_targets": [
                    {"handle": "@peer", "url": "", "note": "同行切入角度", "reply": xd.get("reply_angle", "")}
                ]
                if xd.get("reply_angle")
                else [],
                "status": "draft",
            }
        )
        dispatched["x"] = True

    if isinstance(bundle.get("xiaohongshu"), dict):
        r = bundle["xiaohongshu"]
        save_xhs_draft_files(
            {
                "format_id": str(r.get("format_id") or "life_comic"),
                "title": str(r.get("title") or ""),
                "body": str(r.get("body") or ""),
                "hashtags": r.get("hashtags") if isinstance(r.get("hashtags"), list) else ["#AI夜校", "#普通人用AI"],
                "slides": r.get("slide_outline") if isinstance(r.get("slide_outline"), list) else [str(r.get("body") or "")],
                "status": "draft",
                "source_task": task_id,
            }
        )
        dispatched["xiaohongshu"] = True

    if isinstance(bundle.get("douyin"), dict):
        dy = bundle["douyin"]
        dy_root = RUNTIME_DIR / "douyin" / "drafts"
        dy_root.mkdir(parents=True, exist_ok=True)
        existing_nums = []
        for p in dy_root.iterdir():
            m = re.fullmatch(r"ep(\d+)", p.name)
            if p.is_dir() and m:
                existing_nums.append(int(m.group(1)))
        next_num = max(existing_nums, default=0) + 1
        ep_id = f"ep{next_num:02d}"
        ep_dir = dy_root / ep_id
        ep_dir.mkdir(parents=True, exist_ok=True)

        beats = []
        raw_beats = dy.get("beats") if isinstance(dy.get("beats"), list) else []
        for i, b in enumerate(raw_beats, 1):
            if not isinstance(b, dict):
                continue
            beats.append(
                {
                    "id": str(b.get("id") or f"{i:02d}"),
                    "section": f"幕 {i:02d}",
                    "accent": ["cyan", "amber", "violet"][(i - 1) % 3],
                    "headline": str(b.get("headline") or f"第 {i} 幕"),
                    "layout": "hero_cta" if i == len(raw_beats) else "cards",
                    "narration": str(b.get("narration") or ""),
                    "subtitle": str(b.get("subtitle") or b.get("narration") or ""),
                }
            )

        ep_obj = {
            "episode": ep_id,
            "account": "creator",
            "voice": str(dy.get("voice") or "zh-CN-XiaoxiaoNeural"),
            "cover": {
                "tag": f"AI 热点实测 · {ep_id.upper()}",
                "title_line1": str(dy.get("hook_2s") or task.get("topic", ""))[:18],
                "title_line2": str(dy.get("debate_cta") or "你怎么选？")[:20],
                "stat": "30-45s 热点拆解",
                "sub": str(dy.get("hook_2s") or ""),
                "badge": "AI 辅助生成",
            },
            "publish": {
                "title": str(dy.get("title") or f"{task.get('topic', '')} #AI #AIGC #AI新星计划 #抖音前沿科技首发计划"),
                "disclosure": "内容由 AI 辅助生成",
            },
            "beats": beats,
        }
        (ep_dir / "episode.json").write_text(json.dumps(ep_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        dispatched["douyin_episode"] = ep_id

    return {"ok": True, "task_id": task_id, "dispatched": dispatched}


def schedule_task_to_calendar(
    task_id: str,
    scheduled_date: str,
    platforms: list[str] | None = None,
) -> dict[str, Any]:
    """Batch-create scheduled content calendar entries from a Creator task bundle."""
    task_file = TASKS_DIR / f"{task_id}.json"
    if not task_file.exists():
        raise FileNotFoundError(f"Task not found: {task_id}")
    task = json.loads(task_file.read_text(encoding="utf-8"))
    bundle = task.get("bundle")
    if not isinstance(bundle, dict):
        raise ValueError("Task has no generated bundle yet. Generate or import JSON first.")

    target_plats = [p.strip().lower() for p in (platforms or ["x", "xiaohongshu", "douyin"]) if p.strip().lower() in ("x", "xiaohongshu", "douyin")]
    if not target_plats:
        raise ValueError("Select at least one valid platform.")

    created: list[dict[str, Any]] = []
    topic_fallback = str(task.get("topic") or task_id)
    for plat in target_plats:
        section = bundle.get(plat)
        if not isinstance(section, dict):
            continue
        if plat == "x":
            title = str(section.get("card_headline") or section.get("main_post") or topic_fallback).splitlines()[0][:80]
            fmt = str(section.get("card_style") or "main_post")
        elif plat == "xiaohongshu":
            title = str(section.get("title") or topic_fallback)[:80]
            fmt = str(section.get("format_id") or "life_comic")
        else:
            title = str(section.get("title") or (section.get("publish") or {}).get("title") or topic_fallback)[:80]
            fmt = "v3_short_video"
        item = state_db.schedule_content_item(
            platform=plat,
            title=title,
            scheduled_date=scheduled_date,
            format_id=fmt,
            notes=f"source:{task_id}",
        )
        created.append(item)

    if not created:
        raise ValueError("None of the selected platforms have generated content in this task.")
    return {"ok": True, "task_id": task_id, "scheduled_date": scheduled_date, "created": created}
