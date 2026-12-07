# social-ops-agent

> Unified, guardrail-first multi-platform social media operations workspace & Agent scaffold for **X (Twitter)**, **Xiaohongshu (小红书)**, and **Douyin (抖音)**.

一个面向多平台（**X / 小红书 / 抖音**）的自媒体运营工作流与未来自主 **Social Ops Agent** 开源脚手架：沉淀了实战验证过的内容策略库、防风控安全熔断机制、HTML/Remotion 视觉渲染引擎，以及完全隔离本地隐私数据的运行时架构。

---

## Architecture

```mermaid
flowchart LR
    T[Hot Topics & Feeds] --> A[Perceive & Analytics Audit]
    A --> R[Reflection & Format Selector]
    R --> G{Compliance & Safety Guard}
    G -->|X: Read-Only Radar| XOut[x_card.png + daily_drafts.md]
    G -->|XHS: 5-Format Rotation| XHSOut[900x1200 Cards + Browser Publish]
    G -->|Douyin: v3.0 Engine| DYOut[Edge-TTS + 1080x1920 Remotion MP4]
    XOut --> L[(runtime/ Logs & History)]
    XHSOut --> L
    DYOut --> L
    L --> A
```

---

## Platform Matrix

| Platform | Primary Mode | Render Engine | Anti-Risk & Anti-Slop Guardrails | Schedule Example |
|---|---|---|---|---|
| **X (Twitter)** | Zero-write **Read-Only Radar + Draft Mode** | HTML/CSS (`1200x675@2x`) | Immediate `/account/access` & CAPTCHA circuit breaker; zero automated writes; bans mega-bot news accounts; targets `3K–80K` real peers | `10:00` & `22:00` |
| **Xiaohongshu** | **Lifestyle-First 5-Format Rotation** | HTML/CSS (`900x1200@2x`) | 2-post format cooldown; `light_infographic` capped at 1/5; everyday relatability filter; hard dev-jargon ban | `19:30` daily |
| **Douyin** | **v3.0 Hot-Topic Short-Video Pipeline** | Edge-TTS + **Remotion** (`1080x1920`) | Pre-script Douyin/Toutiao/Baidu hot-topic pull; 30–45s pacing; controversy/stance hook; zero banned words; post-18h reflection | `09:00` daily |

---

## Repository Structure

```text
social-ops-agent/
├── config/
│   ├── accounts.example.yaml          # Public template (copy -> accounts.local.yaml)
│   └── accounts.local.yaml            # Gitignored private account IDs & handles
├── core/
│   ├── agent_cli.py                   # Unified CLI: status | doctor | ingest | attribution | route | check-compliance | notify | serve | check-secrets
│   ├── router.py                      # Dual-engine 1-topic -> 3-platform router (Subscription Brief $0 + BYOK API)
│   ├── state_db.py                    # Offline SQLite attribution & cooldown memory (runtime/state.db)
│   ├── guardrails.py                  # Compliance, jargon ban & deduplication validator
│   ├── notifier.py                    # Feishu / WeWork / Telegram / DingTalk push (TrendRadar-style)
│   ├── schemas/                       # JSON Schema contracts (analytics, drafts, policy)
│   └── README.md                      # Unified 7-stage Agent lifecycle spec
├── platforms/
│   ├── x/                             # Read-only radar playbook, policy.json, 1200x675 card template, sidecar example
│   ├── xiaohongshu/                   # Lifestyle 5-format playbook, policy.json, 900x1200 card template, sidecar example
│   └── douyin/                        # v3.0 strategy, policy.json, portable Python scripts, Remotion engine
├── skills/
│   └── social-ops/SKILL.md            # Standard Agent Skill (local browser + official CLI first)
├── web/
│   ├── server.py                      # Zero-dependency local Web Operations Workbench & REST API
│   └── static/                        # Dark/Light SaaS UI (Overview, Studio, Radar, Guardrails Lab, Settings)
└── runtime/                           # 100% gitignored live analytics, state.db, drafts, TTS venv, rendered assets
```

---

## Quickstart

### 1. Configure Local Accounts (Private & Gitignored)
```bash
cp config/accounts.example.yaml config/accounts.local.yaml
```

### 2. Set Up Douyin Python & Remotion Toolchains
```bash
python3 -m venv runtime/douyin/.venv
runtime/douyin/.venv/bin/pip install -r platforms/douyin/requirements.txt

cd platforms/douyin/video-engine
npm ci
npx tsc --noEmit
```

### 3. Launch Web Operations Workbench (No-Code UI)
```bash
python3 core/agent_cli.py serve --host 127.0.0.1 --port 8787
# Open http://127.0.0.1:8787 in your browser
```

### 4. Verify Environment & Privacy Hygiene
```bash
python3 core/agent_cli.py ingest
python3 core/agent_cli.py attribution
python3 core/agent_cli.py doctor
python3 core/agent_cli.py status
python3 core/agent_cli.py check-secrets
```

---

## Safety & Privacy Design

1. **Strict Separation of Code & State**: Real account IDs, handles, reply deduplication logs, analytics history, backup dumps, `.mp4`/`.mp3` assets, and `.venv`/`node_modules` live strictly under gitignored paths (`runtime/`, `config/*.local.yaml`).
2. **Built-In Secret Scanner**: `python3 core/agent_cli.py check-secrets` runs locally and in GitHub Actions CI to prevent accidental leaks of tokens, paths, or private identifiers.
3. **Human-Respecting Automation**: Browser/API pipelines stop immediately on platform security locks or CAPTCHAs (`circuit_breaker`) rather than attempting bypasses.

---

## Agent Roadmap

- [x] **Phase 1**: Unified monorepo, sanitized playbooks, portable Douyin scripts, shared schemas, `agent_cli.py`, and CI checks.
- [x] **Phase 2 (Offline Brain)**: Added `state_db.py`, `guardrails.py`, `notifier.py`, `platforms/*/policy.json`, and `skills/social-ops/SKILL.md` — keeping execution strictly on safe local browser profiles + official CLIs rather than risky headless posting MCPs.
- [x] **Phase 3 (Dual-Engine Creator Workbench)**: Added `core/router.py`, `agent_cli.py route`, and the `一鱼三吃创作台` Web UI supporting BOTH `$0` Subscription Agent task briefs (Antigravity / Claude Code / OpenClaw) and optional BYOK OpenAI-compatible API generation (DeepSeek / Qwen / Gemini / OpenAI).
- [ ] **Next (Optional Product Polish)**: One-click asset rendering triggers directly from Creator Studio + optional thin MCP wrapper for remote/non-CLI clients.

## License

[MIT](LICENSE)
