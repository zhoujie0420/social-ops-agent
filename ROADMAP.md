# Continuous Maintenance & Evolution Roadmap

This backlog guides ongoing scheduled maintenance and iterative product hardening of `social-ops-agent`.

## Completed
- [x] **v0.1 – v0.4**: Monorepo architecture, offline Agent Brain (`state_db`, `guardrails`, `notifier`), Web Operations Workbench, Dual-Engine `一鱼三吃` Creator, and symmetric 5-step Studio workflow.
- [x] **v0.5**: Clean-git Remotion `--props` rendering, Douyin `editorial` theme, Web Setup/Notify UI, `--demo` read-only showcase, `start.sh` + Docker packaging.
- [x] **v0.6**: Cross-platform Content Calendar, Markdown/CSV Report Export, One-Click Auto-Render Dispatch, `unittest` + CI pipeline.
- [x] **v0.7**: `AGPL-3.0` + `COMMERCIAL_LICENSE.md` Open-Core licensing, Multi-Brand Workspace isolation, 13 visual template skins.
- [x] **v0.8**: Safe offline stdio MCP server (`core/mcp_server.py`), workspace backup ZIP/delete, Douyin beat editor + live duration gauge, `agent_cli.py maintain`, full OSS docs sync.
- [x] **v0.9**: Instant live HTML card preview inside X & Xiaohongshu Studios (`POST /api/studio/preview-html`), Douyin TTS speed preset (`+15%`–`+35%`) & cover comparison toggle (`cover.compare`), plus multi-workspace Edge-TTS `.venv` fallback fix.
- [x] **v1.0**: Docker `HEALTHCHECK` & `GET /health`, `core.__version__` + `agent_cli.py version`, deterministic Guardrails Auto-Fix (`guardrails.auto_fix_content` + `POST /api/compliance/autofix`), and workspace custom style presets (`workspace_templates.json`, `/api/presets`).
- [x] **v1.1**: Router test isolation fix, MCP `resources/list` & `resources/read` for policies/schemas/`SKILL.md`, subprocess stdio framing verification, and Studio Brand Presets UI.
- [x] **v1.2**: 14-day engagement trend sparkline (`get_trend_series`), date-range filtering on `/api/export/report` + Calendar `仅导出本月` toggle, and Creator Studio one-click 3-platform compliance autofix (`router.autofix_task_bundle` + `POST /api/router/autofix-task`).
- [x] **v1.2.1**: Commercial industry demo profiles (`default`, `crossborder`, `mcn`) via `--demo-profile` & live UI switcher (`POST /api/demo/profile`), plus B2B [docs/CLIENT_DEMO_PLAYBOOK.md](docs/CLIENT_DEMO_PLAYBOOK.md).
- [x] **v1.3**: Creator Studio inline Brand Preset binding (`router.apply_presets_to_task`, `POST /api/router/apply-presets`), `card_style` dispatch preservation, and batch Creator-to-Calendar scheduling (`router.schedule_task_to_calendar`, `POST /api/router/schedule-task`).
- [x] **v1.4 (UX Streamlining)**: Consolidated navigation from 7 to 5 pillars, embedded Hot-Topic Inspiration chips into Creator Studio's 3-step pipeline (`① 定选题与模式` → `② 三端内容与合规` → `③ 出图分发与排期`), and folded Guardrails Sandbox into **配置与风控**.
- [x] **v1.5**: Pre-publish account & CLI readiness diagnostics in `/api/setup/status` + Setup pills, and sanitized Notification Delivery Audit Log (`notification_logs` + `/api/notify/history` + timeline in Settings).
- [x] **v1.6**: MCP Zero-Copy Task Completion (`social_ops_complete_task`, `social_ops_list_tasks`, `social_ops_autofix_content` + active workspace binding), Studio Draft Version History / Rollback (X & Xiaohongshu), in-Studio one-click compliance Auto-Fix, Brand Preset deletion UI, and core product defect hardening (attribution/cooldown exclusion of scheduled items, Douyin beat/X headline autofix, webhook enabled-toggle enforcement, workspace hot-topics isolation & safe deletion confirmation).
- [x] **v1.7**: Visual Side-by-Side Draft Diff Preview before rollback (`router.diff_draft_version`, `POST /api/studio/{x,xiaohongshu}/diff` + inline diff panels), Safe Workspace Backup ZIP Restore/Import (`workspaces.import_workspace_zip`, `POST /api/workspaces/import` + sidebar restore drawer, including draft history snapshots), dynamic Xiaohongshu brand account footer tag in card renderer, Creator task deletion (`POST /api/tasks/delete`), and Douyin beat reordering (`↑` / `↓`).
- [x] **v1.8**: Calendar Click-to-Schedule & Quick-Edit/Reschedule + Manual Metrics Logging (`state_db.update_content_item`, `POST /api/calendar/update`), Per-Channel Webhook Health Probe with latency ms (`POST /api/notify/test-channel`, `notifier.send_notification(..., channel=)`), Webhook & BYOK API Key clearing (`clear_channels` / `clear_key`), and Douyin auto-render voice/rate preservation on Creator dispatch.
- [x] **v1.9**: Cmd/Ctrl+S for active Studio, dirty indicators and navigation guards, plus a read-only multi-workspace content/schedule/published count summary.
- [x] **v1.10**: Delegated dirty tracking for dynamic Douyin beats, preservation of unsaved edits across data refreshes, guards on episode/workspace replacement, and accurate sample counts in Demo workspace summaries.
- [x] **v1.11**: Optional single-user server browser prototype using an isolated Selenium Chromium sidecar, persistent per-workspace profile directories, password-gated noVNC viewer behind the same-origin gateway, and start/status/stop APIs; Demo mode remains read-only.
- [x] **v1.12**: Local autosave & draft recovery (`web/static/draft_recovery.js`) debouncing in-progress X, Xiaohongshu, and Douyin editor fields to `localStorage` keyed by workspace/platform/episode, with diff-gated restore/discard banners, automatic cleanup on save/render/rollback/workspace delete, strict secret exclusion, and Demo mode bypass.
- [x] **v1.13**: Unified server publishing pipeline (`core/publisher.py` + `publish_jobs` queue) with guardrail-gated X Official API v2 publishing (OAuth 1.0a + media upload + dry-run), Server Browser Handoff (`/home/seluser/handoff` read-only mount + `awaiting_confirm` flow), and token-gated Edge Worker pull/report APIs for residential-IP Xiaohongshu/Douyin execution.
- [x] **v1.14**: Commercial Auth, 3-Role RBAC (`admin` / `operator` / `viewer` via PBKDF2-SHA256 + signed `HttpOnly` cookies), Studio Draft Approval Workflow (`draft → in_review → approved/rejected`), and White-Label Branding (`core/branding.py` + branded Markdown report export).
- [x] **v1.15**: Read-only Workspace Health Overview (`workspaces.get_portfolio_health` with drafts, upcoming/overdue schedules, pending approvals/publishes, last activity, and clickable jump warnings) and per-workspace Brand Kit (`brand_kit.json` + automatic Creator/BYOK prompt injection + ZIP backup support).
- [x] **v1.16**: Calendar Week & Agenda views (`月视图` / `周视图` / `议程视图`), overdue item highlighting, and two-step confirmed batch date shifts (`state_db.batch_shift_calendar_dates` + `POST /api/calendar/batch-shift` with mandatory `dry_run` before/after preview).
- [x] **v1.17**: Standalone zero-dependency Residential-IP Edge Publisher Worker CLI (`scripts/edge_worker.py`) for polling cloud `edge_worker` jobs, safely downloading staged media + `copy_text.txt`, opening local creator upload pages, and reporting publish outcomes back to the server.
- [x] **v1.18**: Background Schedule Runner & Overdue Alerts (`core/scheduler.py`, `agent_cli.py tick`, `/api/scheduler/*`, optional `SOA_SCHEDULER_ENABLED=true` daemon, and Calendar dry-run/live trigger controls).
- [x] **v1.19**: Per-workspace Media Asset Library (`core/assets.py` with magic-byte validated PNG/JPG/WebP/GIF/MP4/WebM uploads) and Overseas Platform Plugin Catalog (`core/plugins.py` for TikTok, Instagram Reels/Carousel, and YouTube Shorts).

## Upcoming Maintenance Backlog
- [ ] **v1.20 — Commercial License Key Verification & Audit Log Export**: Offline signed commercial License Key validation (`core/licensing.py`) for private agency deployments (workspace quota & expiry) plus exportable team activity audit logs.
- [ ] **v1.21 — Automated Metrics Backfill Importers**: One-click CSV/JSON analytics importers for Xiaohongshu Creator Center exports and X Analytics CSVs to automate attribution win-rate updates.

### Release ordering
1. Draft recovery comes first because it protects content when the browser closes or reloads unexpectedly.
2. Workspace health follows for operators who oversee several brands and need to spot stalled work quickly.
3. Calendar execution views build on the existing scheduling and reschedule APIs once the portfolio health signals are visible.
