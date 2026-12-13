# social-ops-agent

> Unified, guardrail-first multi-platform social media operations workspace & Agent scaffold for **X (Twitter)**, **Xiaohongshu (小红书)**, and **Douyin (抖音)**.

一个面向多平台（**X / 小红书 / 抖音**）的自媒体运营工作流与商业化 **Social Ops Agent** 开源脚手架：内置 **Web 运营工作台**、**一鱼三吃双引擎创作台（`$0` 订阅制 Agent 任务单 / BYOK API）**、**防风控离线质检门控**、**Chrome / Remotion 视觉渲染引擎（含报刊编辑风皮肤）**，以及完全隔离本地隐私数据的运行时架构。

---

## Web Operations Workbench

| 总览看板 (Overview & Attribution) | 一鱼三吃创作台 (Dual-Engine Router) |
|---|---|
| ![Overview](docs/screenshots/workbench-overview.png) | ![Creator Studio](docs/screenshots/workbench-creator.png) |

| 三端审阅工坊 (5-Step Studio & Editorial Theme) | 排期日历与报表导出 (Calendar & Export) |
|---|---|
| ![Studio](docs/screenshots/workbench-studio.png) | ![Calendar](docs/screenshots/workbench-calendar.png) |

| 开箱体检、账号绑定与多渠道推送 (Setup & Notify) | |
|---|---|
| ![Settings](docs/screenshots/workbench-settings.png) | |

- **完全对称的 5 步发布闭环**：X / 小红书 / 抖音三端统一支持 `① 在线编辑 → ② 渲染图/视频 → ③ 合规质检 → ④ 复制/推飞书 → ⑤ 标记已发布入库`，并支持在创作台 **「一键导入并自动出图/出片」**。
- **多品牌独立工作区 (Multi-Brand Workspaces)**：侧边栏一键切换不同客户/品牌矩阵，自动隔离各自 `runtime/` 数据、账号配置、排期库与素材资产，面向代运营团队与多号创作者。
- **13 套跨端可视化模板皮肤**：X 英文卡片支持 `3` 套皮肤（暗黑终端 / 财经报刊 / 极简白底 SaaS）、小红书支持 `8` 套版式皮肤（含红蓝对比测评 / 深夜备忘录 / 极简杂志风）、抖音支持 `dark` + `editorial` 双皮肤。
- **排期日历与复盘报表导出**：内置跨平台月历排期管理（支持新增排期、状态流转、平台筛选）以及一键导出 **Markdown 执行周报** 与 **UTF-8 BOM CSV 数据表**。
- **双模式创作路由（`$0` 零额外成本 vs BYOK API）**：支持直接生成含上下文的 **订阅制 Agent 任务单** 喂给 Antigravity / Claude Code / OpenClaw，也支持配置 DeepSeek / 通义千问 / Gemini / OpenAI 兼容 Key 一键直出并自动合规修复。
- **开箱即用零污染渲染**：Remotion 视频与卡片渲染统一通过临时 `--props` 与 `calculateMetadata` 动态注入数据，**绝不污染 Git 追踪的模板源码**；支持 **科技暗黑风 (`dark`)** 与 **报刊编辑风 (`editorial`)** 一键切换。
- **开箱体检 & `--demo` 客户演示模式**：在 Web UI 内直接完成本地配置检查、账号标识绑定与飞书/企微/Telegram/钉钉 Webhook 脱敏配置；启动时加 `--demo` 即进入纯只读商业演示态，不触碰任何本地隐私文件。
- **服务器发布闭环与本地边缘节点 (`v1.13` / `v1.17` / `v1.18`)**：统一 `publish_jobs` 发布队列支持 **X 官方 API v2 直发**（纯标准库 OAuth 1.0a + 媒体上传 + 强制合规门控）、**服务器浏览器交接**（只读素材挂载至 `/home/seluser/handoff` + noVNC 人工确认）以及 **独立家宽边缘发布节点**（[scripts/edge_worker.py](scripts/edge_worker.py)），配合后台排期调度器（`agent_cli.py tick` / `SOA_SCHEDULER_ENABLED=true`）与逾期预警。
- **商业化交付与生产底座 (`v1.14` – `v1.26`)**：内置零依赖 **登录鉴权与 3 角色 RBAC**（管理员 / 运营 / 只读客户）、工坊审稿审批流、**白标品牌定制**（含导出周报抬头/页脚）、工作区级 **Brand Kit**（自动注入创作台提示词）、只读多工作区健康度总览、排期 **周视图/议程视图 + 确认式批量顺延**、工作区素材库、海外平台插件包与 **TikTok / Instagram Reels / YouTube Shorts 官方 OAuth 2.0 直发台**、有界并发 **异步渲染工作池（X / 小红书 / 抖音）与存储诊断**、离线签名 **License Key 校验**、团队操作审计台账 CSV 导出、**X / 小红书 / 抖音 CSV 战报一键回流**，以及生产 Docker Compose Overlay（[docker-compose.prod.yml](docker-compose.prod.yml)）与自动多工作区备份清理 CLI（[scripts/backup_workspaces.py](scripts/backup_workspaces.py)）。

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
│   ├── agent_cli.py                   # Unified CLI: status | doctor | ingest | attribution | route | tick | serve | mcp | maintain | check-secrets
│   ├── publisher.py & overseas_publishers.py # Server publishing pipeline (X API v2, browser_handoff, edge_worker, TikTok/IG/YT OAuth 2.0)
│   ├── render_queue.py                # Bounded-concurrency async render pool (X/XHS/Douyin) & runtime/ storage diagnostics
│   ├── scheduler.py                   # Background / cron schedule runner & overdue calendar alert dispatcher
│   ├── auth.py & branding.py          # Zero-dependency PBKDF2 Auth, 3-role RBAC & White-Label branding
│   ├── licensing.py                   # Offline HMAC-SHA256 commercial License Key issuance & verification
│   ├── assets.py & plugins.py         # Per-workspace Media Asset Library & Overseas Platform Plugin Catalog
│   ├── metrics_import.py              # Multi-platform CSV analytics backfill importer (X / XHS / Douyin)
│   ├── mcp_server.py                  # Safe offline stdio MCP server (no headless platform posting)
│   ├── renderer.py                    # Headless Chrome HTML->PNG studio renderer (1200x675 X & 900x1200 XHS)
│   ├── router.py                      # Dual-engine 1-topic -> 3-platform router (Subscription Brief $0 + BYOK API)
│   ├── state_db.py                    # Offline SQLite attribution, calendar, approvals, publish_jobs & audit_logs
│   ├── workspaces.py                  # Multi-brand isolation, Brand Kit, portfolio health & sanitized ZIP backup
│   ├── guardrails.py                  # Compliance, jargon ban & deduplication validator
│   ├── notifier.py                    # Feishu / WeWork / Telegram / DingTalk push (TrendRadar-style)
│   ├── schemas/                       # JSON Schema contracts (analytics, drafts, policy)
│   └── README.md                      # Unified 7-stage Agent lifecycle spec
├── docs/
│   ├── ARCHITECTURE.md                # Open-source reference mapping & design spec
│   ├── SERVER_PUBLISHING.md           # X API v2, Browser Handoff, Edge Worker & Scheduler guide
│   ├── COMMERCIAL_DEPLOYMENT.md       # Auth, 3-role RBAC, White-Label, Offline License & Audit Logs guide
│   ├── CLIENT_DEMO_PLAYBOOK.md        # B2B client demo script & licensing tiers
│   ├── REMOTE_BROWSER.md              # Optional headed Chromium + noVNC server browser prototype
│   ├── MCP.md                         # Safe stdio MCP setup for Claude Desktop / Cursor / Antigravity
│   └── screenshots/                   # Sanitized Demo-Mode workbench screenshots
├── scripts/
│   ├── edge_worker.py                 # Standalone zero-dependency residential-IP Edge Publisher Worker CLI
│   ├── backup_workspaces.py           # Automated multi-workspace sanitized ZIP backup & retention pruning CLI
│   └── smoke_stack.py                 # 19-point E2E HTTP smoke verifier for local / Docker / VPS / PostgreSQL stacks
├── platforms/
│   ├── x/                             # Read-only radar playbook, policy.json, 1200x675 card template, sidecar example
│   ├── xiaohongshu/                   # Lifestyle 5-format playbook, policy.json, 900x1200 card template, sidecar example
│   └── douyin/                        # v3.0 strategy, policy.json, portable Python scripts, Remotion engine (dark + editorial themes)
├── skills/
│   └── social-ops/SKILL.md            # Standard Agent Skill (local browser + official CLI first)
├── tests/
│   └── test_core.py                   # Zero-dependency unittest suite (guardrails, calendar/export, notifier, router, demo API)
├── web/
│   ├── server.py                      # Zero-dependency local Web Operations Workbench & REST API (+ --demo mode)
│   └── static/                        # Dark/Light SaaS UI (Overview, Creator, Studio, Calendar, Radar, Guardrails, Settings)
├── start.sh                           # One-command local launcher (auto-initializes accounts.local.yaml)
├── Dockerfile & docker-compose.yml    # Containerized Web Workbench deployment
└── runtime/                           # 100% gitignored live analytics, state.db, drafts, TTS venv, rendered assets
```

---

## Quickstart

### Option A: One-Command Local Launch (Recommended)
```bash
# Live editable workbench (auto-copies config/accounts.example.yaml -> config/accounts.local.yaml)
./start.sh

# Or launch sanitized read-only Client Showcase Demo (zero setup required)
./start.sh --demo
./start.sh --demo --demo-profile crossborder   # 跨境电商出海场景
./start.sh --demo --demo-profile mcn           # MCN 矩阵代运营场景
```
> B2B 客户演示脚本与商业授权交付话术详见 [docs/CLIENT_DEMO_PLAYBOOK.md](docs/CLIENT_DEMO_PLAYBOOK.md)。
Open `http://127.0.0.1:8787` and finish onboarding in **「策略与通知中心 → 开箱体检与账号向导」**.

### Option B: Docker Compose
```bash
docker compose up -d
# Set SOCIAL_OPS_DEMO=1 in docker-compose.yml when exposing a read-only demo to clients.
```

Optional server-side browser prototype (headed Chromium + password-protected noVNC viewer, accessed inside the workbench): see [docs/REMOTE_BROWSER.md](docs/REMOTE_BROWSER.md). It requires a strong `SOA_BROWSER_VNC_PASSWORD` and is started with the optional browser Compose overlay.

### Option C: Optional Douyin Video Toolchain Setup (Edge-TTS + Remotion)
```bash
python3 -m venv runtime/douyin/.venv
runtime/douyin/.venv/bin/pip install -r platforms/douyin/requirements.txt

cd platforms/douyin/video-engine
npm ci
npx tsc --noEmit
```

### Verify Environment, Tests & Continuous Maintenance
```bash
python3 core/agent_cli.py maintain     # One-command py_compile + unittest + check-secrets + tsc + HTTP check
python3 core/agent_cli.py mcp          # Launch safe offline stdio MCP server (see docs/MCP.md)
python3 core/agent_cli.py doctor
python3 core/agent_cli.py status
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
- [x] **Phase 4 (Product & Delivery Workbench)**: Added symmetric 5-step Studio rendering (`core/renderer.py` + Remotion `--props` + Douyin `editorial` theme), `一鱼三吃` one-click auto-render dispatch, Content Calendar & Markdown/CSV report export, `--demo` client showcase mode, Setup/Notify Web UI, `start.sh` / Docker packaging, and CI-verified `unittest` coverage.
- [x] **Phase 5 (Open-Core Commercialization & Agency Multi-Brand)**: Dual-licensed under `AGPL-3.0` + `COMMERCIAL_LICENSE.md`, added isolated Multi-Brand Workspace switcher, and expanded X/XHS/Douyin to 13 selectable visual skins.
- [x] **Phase 6 (Safe Offline MCP & Continuous Maintenance)**: Added `core/mcp_server.py` ([docs/MCP.md](docs/MCP.md)), sanitized workspace backup ZIP/delete, Douyin beat add/delete + speech duration gauge, `agent_cli.py maintain`, [CHANGELOG.md](CHANGELOG.md), [CONTRIBUTING.md](CONTRIBUTING.md), [SECURITY.md](SECURITY.md), and [ROADMAP.md](ROADMAP.md).
- [x] **Phase 7 (Server Publishing, Overseas OAuth 2.0 & Production Readiness · v1.11 – v1.26)**: Added optional server browser prototype ([docs/REMOTE_BROWSER.md](docs/REMOTE_BROWSER.md)), local draft autosave & recovery, unified server publishing pipeline (`x_api_v2` / `browser_handoff` / `edge_worker` + [scripts/edge_worker.py](scripts/edge_worker.py)), background schedule runner (`agent_cli.py tick`), commercial Auth & 3-role RBAC, Studio approval workflow, White-Label branding ([docs/COMMERCIAL_DEPLOYMENT.md](docs/COMMERCIAL_DEPLOYMENT.md)), per-workspace Brand Kit & portfolio health overview, Calendar Week/Agenda views & confirmed batch shifts, Media Asset Library, Overseas Platform Plugins & OAuth 2.0 adapters (TikTok / Instagram Reels status polling / YouTube Shorts resumable upload), bounded async render worker pool (`x_card` / `xhs_cards` / `douyin_video`) & storage diagnostics, offline License Key verification, team audit log CSV export, multi-platform CSV analytics backfill, production Docker overlay ([docker-compose.prod.yml](docker-compose.prod.yml)), and automated workspace backup CLI ([scripts/backup_workspaces.py](scripts/backup_workspaces.py)).

## License

Dual-licensed (Open-Core):
- **Community Edition**: [GNU Affero General Public License v3.0 (AGPL-3.0)](LICENSE)
- **Commercial / White-Label Edition**: See [COMMERCIAL_LICENSE.md](COMMERCIAL_LICENSE.md)
