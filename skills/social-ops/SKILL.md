---
name: social-ops
description: Unified multi-platform social media operations skill for X (Read-Only Radar + Drafts), Xiaohongshu (5-format lifestyle rotation via local real browser), and Douyin (v3.0 hot-topic short-video production + official CLI), backed by offline SQLite attribution, compliance guardrails, and mobile webhook notifications.
---

# `social-ops` Agent Skill

> Architecture principle (inspired by `ZJU-REAL/Easel`, `dreammis/social-auto-upload`, and `sansan0/TrendRadar`):
> **Separate the 100% offline Agent Brain from platform-facing execution.** Never replace persistent local browser profiles (`ego-browser`) or official CLIs (`douyin-open-cli`) with risky headless third-party posting MCPs.

---

## Hard Anti-Ban Execution Policy

1. **X (Twitter) — Strictly Zero-Write Radar + Draft Mode**:
   - Read-only observation via local `ego-browser` (`Profile 2`) only.
   - Trigger Circuit Breaker immediately if `/account/access`, Cloudflare, login wall, or CAPTCHA appears.
   - Stage copy-paste English drafts + `1200x675@2x` card PNG into `runtime/x/daily_drafts.md` and push to mobile.
2. **Xiaohongshu (小红书) — Local Persistent Browser Only**:
   - Use local `ego-browser` (`Profile 2`), max 1 post/day, obey 2-post `format_id` cooldown, `1/5` `light_infographic` cap, and hard dev-jargon ban (`Skill`, `Agent`, `Workflow`, `MCP`, etc.).
   - Abort browsing immediately if any slider or CAPTCHA appears.
3. **Douyin (抖音) — Official CLI + Remotion Video Engine**:
   - Use `douyin-open-cli` for analytics/auth and publish only when official `video publish` is enabled; otherwise output a complete local `publish_receipt.json` + MP4 bundle and notify mobile.

---

## 5-Stage Agent Operating Loop (`Discover → Plan → Produce → Guard → Publish/Stage`)

### Stage 1: Sync State & Attribution Memory (`ingest` + `attribution`)
```bash
python3 core/agent_cli.py ingest --json
python3 core/agent_cli.py attribution --json
```
Check `active_cooldowns` (`last_2_formats`, `light_infographic_blocked`, `ba_pattern_used_last_7d`) and highest `avg_views` formats before planning.

### Stage 2: Discover Hot Topics & Route Multi-Platform (`fetch_hot_topics.py` + `route`)
```bash
python3 platforms/douyin/scripts/fetch_hot_topics.py
python3 core/agent_cli.py route --topic "<selected topic>" --mode brief --json
```
Reads Douyin / Toutiao / Baidu hot lists into `runtime/douyin/ops_state/today_hot_topics.json` with AI & social relevance scores, and packages live attribution + cooldown constraints into `runtime/tasks/<task_id>.md` (`$0` API cost for Subscription Agents).

### Stage 3: Produce Assets
- **X**: Update `runtime/x/x_card.html` from `platforms/x/templates/x_card.html`, render `runtime/x/x_card.png` (`1200x675@2x`), write `runtime/x/daily_drafts.md`.
- **Xiaohongshu**: Render `1–4` PNGs (`900x1200@2x`) matching an eligible `format_id` in `platforms/xiaohongshu/playbooks/style_playbook.md`.
- **Douyin**: Write `runtime/douyin/drafts/<epXX>/episode.json`, then run:
  ```bash
  runtime/douyin/.venv/bin/python platforms/douyin/scripts/generate_audio.py --episode-dir runtime/douyin/drafts/<epXX> --rate +28%
  python3 platforms/douyin/scripts/render_vibemotion.py --episode-dir runtime/douyin/drafts/<epXX>
  ```

### Stage 4: Pre-Flight Compliance Guardrails (`check-compliance`)
**ALWAYS run before saving final drafts or publishing:**
```bash
# X draft check
python3 core/agent_cli.py check-compliance --platform x --body "<english copy>" --target-handle "@peer" --target-url "https://x.com/..."

# Xiaohongshu check
python3 core/agent_cli.py check-compliance --platform xiaohongshu --title "<title>" --body "<body>" --format-id life_comic

# Douyin episode JSON check
python3 core/agent_cli.py check-compliance --platform douyin --file runtime/douyin/drafts/<epXX>/episode.json
```
Fix all reported `errors` (exit code `1`) before proceeding.

### Stage 5: Publish / Stage Draft & Notify Mobile
- Execute X read-only staging, Xiaohongshu local `ego-browser` publish, or Douyin `douyin-open-cli` check.
- Push draft summaries or ready bundles to configured mobile webhooks (`FEISHU_WEBHOOK_URL`, `TELEGRAM_BOT_TOKEN`, `WEWORK_WEBHOOK_URL`, `DINGTALK_WEBHOOK_URL`):
  ```bash
  python3 core/agent_cli.py notify --title "[X Drafts Ready]" --file runtime/x/daily_drafts.md
  ```
- Finally re-run `python3 core/agent_cli.py ingest` after logging fresh metrics.

---

## Hygiene, MCP & Maintenance Diagnostics
```bash
python3 core/agent_cli.py status
python3 core/agent_cli.py doctor
python3 core/agent_cli.py check-secrets
python3 core/agent_cli.py maintain     # py_compile + unittest + check-secrets + tsc + HTTP probe
python3 core/agent_cli.py mcp          # Safe offline stdio MCP server (attribution, guardrails, route, calendar)
```
