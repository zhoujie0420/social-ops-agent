# `social-ops-agent` v1.0 Architecture Blueprint

> **Design Goal**: Evolve from multi-platform scheduled prompts into a modular, guardrail-first **Autonomous Social Ops Agent** across **X (Twitter)**, **Xiaohongshu (小红书)**, and **Douyin (抖音)** — pairing a **100% offline Agent Brain** (`state_db`, `guardrails`, `notifier`, `SKILL.md`) with **persistent local browser profiles (`ego-browser`) and official CLIs (`douyin-open-cli`)**, intentionally avoiding high-ban-risk headless third-party posting MCPs.

---

## 1. High-Level 6-Layer Architecture

```mermaid
flowchart TB
    subgraph L1["L1 · Perception & Hot-Topic Radar"]
        R1["Douyin / Toutiao / Baidu Hot Boards"]
        R2["X Mid-Tier Peer Feed (Read-Only)"]
        R3["Xiaohongshu Creator & Search Pulse"]
    end

    subgraph L2["L2 · Unified State & Attribution Memory (SQLite)"]
        S1["runtime/ Logs & History"]
        S2["format_id / hook_type Win-Rate Weights"]
        S3["Cooldown & Reply Dedupe Index"]
    end

    subgraph L3["L3 · Agent Brain & Cross-Platform Router"]
        C1["X Persona (English Desk / Macro-Crypto-AI)"]
        C2["Xiaohongshu Persona (Everyday Lifestyle 5-Format)"]
        C3["Douyin Persona (30-45s Mass Controversy Hook)"]
    end

    subgraph L4["L4 · Deterministic Render Engine"]
        V1["X Cards (3 Skins · 1200x675@2x)"]
        V2["Xiaohongshu Cards (8 Skins · 900x1200@2x)"]
        V3["Douyin Edge-TTS + Remotion (--props, dark + editorial)"]
    end

    subgraph L5["L5 · Safety Guardrails & Human-in-the-Loop"]
        G1["/account/access & CAPTCHA Circuit Breaker"]
        G2["Banned Words, Jargon & Secret Scanner"]
        G3["Mobile Draft Push (Feishu / Telegram / WeCom)"]
    end

    subgraph L6["L6 · Execution Layer (SKILL.md + Local Browser / Official CLI)"]
        M1["skills/social-ops/SKILL.md + agent_cli.py + mcp_server.py"]
        M2["X Read-Only Draft Queue | XHS Local Browser | Douyin Open CLI"]
        M3["Web Workbench (+ Multi-Brand Workspaces + Calendar + --demo)"]
    end

    L1 --> L2 --> L3 --> L4 --> L5 --> L6
    L6 -->|"24h / 72h Analytics + Reflection"| L2
```

---

## 2. Core Design Principles (Learned from High-Star Open-Source Ecosystems)

| Reference Project | Approx. Stars | What We Adopt | What We Explicitly Avoid |
|---|---|---|---|
| `gitroomhq/postiz-app` | ~43k | Expose core capabilities via **MCP Server + CLI + API** so any LLM client can orchestrate scheduling and drafting. | Heavy PostgreSQL + Temporal + Next.js enterprise stack when single-machine SQLite suffices. |
| `harry0703/MoneyPrinterTurbo` | ~148k | Decoupled **"Script → TTS → Visual Render → Verification"** video pipeline. | Generic stock-clip montages; we use structured React/Remotion data-driven motion components. |
| `sansan0/TrendRadar` | ~62k | Multi-platform hot-topic aggregation + keyword relevance scoring + **mobile webhook notifications**. | Stopping at "news alerts" without transforming hot topics into platform-native drafts. |
| `dreammis/social-auto-upload` | ~12k | Persistent browser profiles (`ego-browser` / `Patchright`) + CLI/Skill packaging instead of brittle signature reverse engineering. | Unthrottled multi-platform blind cross-posting without platform adaptation. |
| `xpzouying/xiaohongshu-mcp` | ~17.5k | Thin, deterministic JSON-returning MCP tools (`search`, `publish`, `analytics`, `reply`). | Repetitive AI template output; enforced via 5-format visual rotation and jargon filtering. |
| `elizaOS/eliza` | ~20k | Explicit **Character Persona Spec** (tone, constraints, banned clichés) + persistent memory. | Autonomous unguarded posting on strict anti-bot networks like X. |
| `ZJU-REAL/Easel` & `x-use` | Emerging | Closed-loop **metrics → persona weighting** (`Easel`) + X `drafts` queue separation (`x-use`). | Bypassing CAPTCHAs or ignoring early reply-deboost warning signals. |
| `NanmiCoder/MediaCrawler` | ~72k *(Archived)* | Browser-context execution insights. | **Warning**: Archived Dec 5, 2026 — proves heavy scraping/signature-reversal battles are unsustainable; prefer official CLI + low-frequency read-only checks. |

---

## 3. Capabilities Overview

### Already Implemented (Phase 1 + Phase 2 Offline Brain)
1. **Cross-Platform Hot-Topic Radar**: Fetches Douyin, Toutiao, and Baidu top lists (`platforms/douyin/scripts/fetch_hot_topics.py`) with AI/social relevance scoring.
2. **X Zero-Write Read-Only Radar + Draft Mode**: Monitors `/account/access` circuit breakers, unread mentions, and reply-view recovery; scouts `3K–80K` real-human English peers (`3–45` replies, banning mega-bot news accounts); renders `1200x675@2x` macro cards and writes mobile copy-paste drafts to `runtime/x/daily_drafts.md`.
3. **Xiaohongshu Lifestyle 5-Format Engine**: Rotates across `life_comic`, `community_chat`, `honest_review`, `opinion_note`, and capped `light_infographic` (`<= 1/5`) with a 2-post cooldown, everyday relatability filter, dev-jargon ban, and `900x1200@2x` rendering.
4. **Douyin v3.0 Video Production Pipeline**: Synthesizes Edge-TTS voiceovers (`generate_audio.py`) and renders `1080x1920` 30fps kinetic MP4s + covers (`render_vibemotion.py` / `render_cinematic.py`), backed by `douyin-open-cli` analytics & `18h` low-engagement reflection.
5. **SQLite Attribution Database (`core/state_db.py`)**: Normalizes engagement across all 3 platforms into `runtime/state.db` (`ingest` & `attribution`), computing win rates per `format_id` and active Xiaohongshu cooldown state.
6. **Offline Compliance Guardrails (`core/guardrails.py` + `platforms/*/policy.json`)**: Hard-validates banned phrases, dev-jargon bans, CJK/hashtag/URL rules, and reply deduplication (`check-compliance`) before drafting or publishing.
7. **Mobile Draft Push (`core/notifier.py`)**: TrendRadar-compatible Feishu, WeWork, Telegram, and DingTalk webhook dispatcher (`notify`) with strict environment-variable secret precedence.
8. **Agent Skill & Privacy Hygiene (`skills/social-ops/SKILL.md` + `core/agent_cli.py`)**: Installable `SKILL.md` driving local `ego-browser` + official `douyin-open-cli`, plus `status`, `doctor`, and `check-secrets`.

### Implemented Product Workbench & Offline Ecosystem
- [x] **Dual-Engine "1 Topic → 3 Formats" Router (`core/router.py`)**: Implemented for both `$0` Subscription Agent briefs + JSON import validation and optional BYOK OpenAI-compatible API generation with automatic compliance repair.
- [x] **Local Approval & Creator Workbench (`web/`)**: Zero-dependency Web UI (`Overview`, `一鱼三吃创作台`, `Studio & Drafts`, `Calendar & Export`, `Radar`, `Guardrails Lab`, `Setup & Notifications`, `--demo`).
- [x] **Multi-Brand Workspaces & 13 Visual Skins (`core/workspaces.py`, `core/renderer.py`)**: Isolated per-brand runtimes + sanitized ZIP backups + selectable Chrome/Remotion templates.
- [x] **Safe Offline MCP Server (`core/mcp_server.py`)**: Stdio JSON-RPC 2.0 server exposing offline brain tools strictly without headless platform posting.

---

## 4. Target Directory Layout (v1.0 Complete)

```text
social-ops-agent/
├── README.md
├── LICENSE
├── .gitignore
├── .github/workflows/ci.yml
├── docs/
│   └── ARCHITECTURE.md                # Full architecture specification
├── config/
│   ├── accounts.example.yaml          # Public account template
│   └── accounts.local.yaml            # GITIGNORED private account mapping
├── core/
│   ├── README.md
│   ├── agent_cli.py                   # Implemented CLI (status|doctor|ingest|attribution|route|serve|mcp|maintain|check-secrets)
│   ├── state_db.py                    # [Implemented] SQLite memory, calendar, report export & attribution weights
│   ├── workspaces.py                  # [Implemented] Multi-brand workspace isolation & sanitized ZIP backup
│   ├── renderer.py                    # [Implemented] Headless Chrome PNG renderer (3 X + 8 XHS skins)
│   ├── guardrails.py                  # [Implemented] Compliance, jargon & dedupe checks
│   ├── notifier.py                    # [Implemented] Feishu / Telegram / WeCom / DingTalk push
│   ├── router.py                      # [Implemented] Dual-engine 1-topic -> 3-platform persona router
│   ├── mcp_server.py                  # [Implemented] Safe offline stdio MCP server (no headless posting writes)
│   └── schemas/
│       ├── analytics.schema.json
│       ├── content_draft.schema.json
│       └── platform_policy.schema.json
├── platforms/
│   ├── x/                             # Read-only radar playbook, policy.json, x_card.html, sidecar.example
│   ├── xiaohongshu/                   # Lifestyle 5-format playbook, policy.json, cards.html, sidecar.example
│   └── douyin/                        # v3.0 strategy, policy.json, scripts, Remotion video-engine
├── skills/
│   └── social-ops/SKILL.md            # [Implemented] Installable Agent Skill bundle
└── runtime/                           # 100% GITIGNORED live state, state.db, drafts, media, .venv
```

---

## 5. CLI & Optional MCP Tool Mapping

| Command / Tool Name | Layer | Purpose | Status & Safety Mode |
|---|---|---|---|
| `agent_cli.py status` | L1 / L6 | Inspect live metrics, health status, and pending drafts across all 3 platforms | Implemented · Read-Only |
| `platforms/douyin/scripts/fetch_hot_topics.py` | L1 | Fetch Douyin / Toutiao / Baidu hot lists with AI & social topic scoring | Implemented · Read-Only |
| `agent_cli.py attribution` | L2 | Query historical win-rates per `format_id` and active Xiaohongshu cooldowns | Implemented · Read-Only |
| `agent_cli.py ingest` | L2 | Sync runtime JSON/JSONL logs into `runtime/state.db` | Implemented · Local State |
| `agent_cli.py check-compliance` | L5 | Validate banned phrases, dev-jargon bans, hashtag/URL rules, and dedupe | Implemented · Local Check |
| `agent_cli.py notify` | L5 | Dispatch X drafts / Douyin bundles to Feishu, WeWork, Telegram, or DingTalk | Implemented · Webhook Push |
| `ego-browser` + `douyin-open-cli` | L6 | Safe local browser operations (`Profile 2`) and official Douyin CLI checks | Implemented · Local Browser / Official CLI |
| `agent_cli.py route` | L3 | Transform one seed topic into 3 native formats (`--mode brief` $0 or `--mode api` BYOK) | Implemented · Local / Optional BYOK |
| `core/mcp_server.py` (`agent_cli.py mcp`) | L6 | Safe offline stdio MCP server for Claude Desktop / Cursor / Antigravity | Implemented · Offline Brain Only |
| `agent_cli.py maintain` | L6 | Automated repo hygiene: `py_compile`, `unittest`, `check-secrets`, `tsc`, HTTP check | Implemented · CI & Local Ops |

---

## 6. Continuous Roadmap

See [ROADMAP.md](ROADMAP.md) and [CHANGELOG.md](CHANGELOG.md) for delivered versions (`v0.1`–`v0.8`) and active maintenance milestones.
