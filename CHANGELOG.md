# Changelog

All notable milestones for `social-ops-agent` are documented here.

## [1.33.0] - 2026-12-14
- **Apple HIG + Liquid Glass Web Workbench Redesign (`web/static/styles.css`, `web/static/index.html`, `web/static/app.js`)**:
  - Rebuilt the entire design token system around Apple's two-layer material architecture (`materials.md › Liquid Glass`): translucent Liquid Glass (`backdrop-filter: blur(24–28px) saturate(180%)` + hairline specular highlights) strictly on the floating functional layer (sidebar, sticky toolbar, mobile tab bar, popover menus, toast, auth sheet) and crisp opaque grouped surfaces (`#f2f2f7` / `#ffffff` Light, `#000000` / `#1c1c1e` Dark) in the content layer.
  - Verified **23/23 Light & Dark text/surface contrast pairs ≥ 4.5:1 WCAG AA** (`4.51:1` to `21.00:1`), added keyboard `:focus-visible` rings, and implemented `@media (prefers-reduced-motion)`, `(prefers-reduced-transparency)`, and `(prefers-contrast: more)`.
  - Replaced sidebar dots with uniform `1.75px` inline vector SVG icons, added a collapsible macOS sidebar toggle (`#btn-sidebar-toggle` + `⌘\` / `Ctrl+\`), added a responsive `< 900px` floating Liquid Glass bottom tab bar (`#mobile-tabbar` with `44×44 px` hit targets & `aria-current="page"` sync), upgraded `.pill-group` / `.subtabs` to Apple Segmented Controls, and defaulted theme appearance to system `prefers-color-scheme`.

## [1.32.0] - 2026-12-13
- **Completed Backend Route Modularization (`web/routes/studio.py`, `web/routes/settings.py`)**: Extracted all remaining Studio preview/diff/rollback/render/draft routes and Settings compliance/notify/account/LLM/policy POST/PUT routes out of `web/server.py` (-369 more lines; `web/server.py` slimmed from 2,529 to **1,105 lines**, `-56%`, across 7 domain modules under `web/routes/`).
- **Frontend Workspaces & Auth Module Extraction (`web/static/workspaces_ui.js`)**: Extracted 737 lines of Multi-Brand Workspaces, Portfolio Health, Visual Skin Swatches, Brand Presets, Auth/Login, White-Label Branding, Brand Kit, and Studio Approvals UI out of `web/static/app.js` (reduced from 4,724 to **2,698 lines**, `-43%`, across 5 focused JS modules).
- **GitHub Actions CI Upgrade (`.github/workflows/ci.yml`)**: Updated CI to compile `web/routes/*.py` & `scripts/*.py`, run `node --check` on every `web/static/*.js` module, and execute the 20-point `scripts/smoke_stack.py --self-test` E2E verification on every push/PR.

## [1.31.0] - 2026-12-13
- **Creator & Workspace Backend Route Extraction (`web/routes/creator.py`, `web/routes/workspaces_api.py`)**: Extracted 20 Dual-Engine Creator Router, Task, Workspace, Brand Kit, and Preset GET/POST routes out of `web/server.py` (-303 more lines; total reduction from 2,529 to **1,474 lines**, `-42%`), and extended `X-SOA-Workspace` request-scoped context isolation to `do_PUT`.
- **Frontend Calendar Module Extraction (`web/static/calendar_ui.js`)**: Extracted 480 lines of Calendar Month/Week/Agenda, Batch Date Shift, Report Export, and CSV Metrics Backfill UI logic out of `web/static/app.js` (reduced from 4,724 to **3,431 lines** across v1.29–v1.31).
- **Zero-Dependency E2E Deployment Smoke CLI (`scripts/smoke_stack.py`)**: Added an 19-point HTTP smoke verification script validating `/health`, static modular JS assets, RBAC login, all modular read APIs, compliance check, and overseas `dry_run` dispatch — supporting live Docker/VPS URLs (`--url`, `--username`, `--password`, `--workspace`) as well as ephemeral CI `--self-test`.

## [1.30.0] - 2026-12-13
- **Pluggable SQLite / Optional PostgreSQL Storage Adapter (`core/db_adapter.py`, `core/state_db.py`)**: Added a zero-dependency database adapter keeping built-in SQLite as the default while enabling PostgreSQL via `SOA_DATABASE_URL=postgresql://...` (`psycopg` or `psycopg2`), with automatic SQLite-to-PostgreSQL dialect translation (`SERIAL PRIMARY KEY`, `GREATEST`, `ON CONFLICT DO NOTHING`, `RETURNING id` -> `lastrowid`) and per-workspace schema isolation (`soa_<slug>`).
- **Request-Scoped Workspace Context (`core/workspaces.py`, `web/server.py`)**: Added `contextvars`-backed `workspaces.workspace_context(slug)` and `X-SOA-Workspace` / `?workspace=` per-request routing so concurrent multi-user API requests can target isolated workspaces without mutating process-global paths; also fixed missing `state_db.get_db_path()` used by `RenderQueuePool` default DB resolution and surfaced `db_backend` + `workspace_context_supported` on `GET /health`.

## [1.29.0] - 2026-12-13
- **Publishing & Calendar Backend Route Extraction (`web/routes/publishing.py`, `web/routes/calendar.py`)**: Extracted 16 publishing pipeline, Edge Worker, calendar CRUD, batch-shift, and Markdown/CSV export routes out of `web/server.py` (-320 more lines; `web/server.py` reduced from 2,529 to ~1,743 lines across v1.28–v1.29).
- **Frontend Modularization (`web/static/commercial_ui.js`)**: Extracted 819 lines of Commercial, Publishing Queue, Scheduler, Media Library, Render Pool, Overseas OAuth 2.0, License/Audit, and Team RBAC UI logic out of `web/static/app.js` into a dedicated zero-bundler script loaded cleanly before `bootstrapApp()`, plus automated DOM-ID integrity assertions across both JS modules in `tests/test_core.py`.
- **Upgraded `agent_cli.py maintain`**: Switched Python compilation to recursive `rglob("*.py")` (automatically checking `web/routes/*.py`) and added automatic `node --check` syntax validation across all `web/static/*.js` modules.

## [1.28.0] - 2026-12-13
- **Backend Route Modularization (`web/routes/commercial.py`)**: Extracted 24 commercial, Team RBAC, Overseas OAuth 2.0, Render Queue, Media Assets, Plugins, Metrics Import, License, Audit Log, Scheduler, Brand Kit, Branding, and Approval GET/POST routes out of monolithic `web/server.py` (-402 lines) into a clean dedicated route module.
- **Douyin-to-Overseas One-Click Bridge & Workspace Media Picker (`core/overseas_publishers.py`, `/api/publish/overseas/adapt`, Studio & Settings UI)**:
  - Added `overseas_publishers.list_overseas_media_candidates()` (enriched into `/api/publish/overseas/status`) and `#ov-pub-media-picker` so operators can pick rendered Douyin MP4s or workspace Media Library files in 1 click without manually typing paths.
  - Added `overseas_publishers.adapt_douyin_episode_for_overseas()` + `POST /api/publish/overseas/adapt`, **「🌍 推送海外直发」** in Douyin Studio, and **「✨ 从当前抖音脚本一键适配海外文案与成片」** in Settings to auto-strip domestic tags, build compliant TikTok/Instagram Reels/YouTube Shorts copy (`#Shorts`), and auto-link rendered MP4s.

## [1.27.0] - 2026-12-13
- **Auth & RBAC Security Hardening (`core/auth.py`, `web/server.py`)**: Replaced blanket `PUBLIC_PATHS` matching with method-aware `is_public_request(method, path)` (`PUBLIC_GET_PATHS` vs `PUBLIC_POST_PATHS`) so `GET /api/branding` stays public for the login screen while `POST /api/branding` strictly requires an authenticated `admin` session (fixing an unauthenticated branding overwrite gap); also restricted `GET /api/auth/users` to `admin` via `ADMIN_ONLY_READ_PATHS`.
- **In-App Team Member & 3-Role RBAC Management (`core/auth.py`, `/api/auth/users*`, Settings UI)**: Added `list_users`, `upsert_user`, and `delete_user` (writing PBKDF2-SHA256 salted hashes to `config/users.local.yaml` with `0o600` permissions, preventing self-deletion or demoting/deleting the last `admin`, and logging `user.upsert` / `user.delete` audit events), plus a live **👥 团队成员与 3 角色权限管理** panel in Settings so commercial teams no longer need to hand-edit YAML.
- **Workspace Backup ZIP Completeness (`core/workspaces.py`)**: Added `plugins.json` to `export_workspace_zip()` and `_RESTORE_ALLOWED_RE` so enabled overseas platform plugins survive backup/restore round-trips.

## [1.26.0] - 2026-12-13
- **Critical Route Security & DOM Integrity Fixes**:
  - Removed 9 accidentally leaked `POST`-only write route handlers from `WorkbenchHandler.do_GET()` in `web/server.py` (which previously sat before `_require_auth("GET", path)` and `FORCE_DEMO_MODE` checks), restoring strict RBAC and Demo-mode read-only enforcement.
  - Removed duplicate `#publish-queue-card` and `#media-assets-card` DOM blocks from `#view-creator` in `web/static/index.html` so Studio's Publish Queue and Media Library elements have unique IDs and render/bind reliably.
- **Workbench UI Wiring for Async Render Pool & Overseas OAuth 2.0 Publishing**:
  - Added the **⚙️ 异步渲染池与存储诊断** card (`#render-queue-card`) in Studio showing live `SOA_RENDER_WORKERS` concurrency, `runtime/` disk breakdown (`state.db` / `assets/` / `browser_handoff/`), job status table with auto-polling, and one-click active-Studio async enqueue (`x_card` / `xhs_cards` / `douyin_video`).
  - Added the **🚀 海外官方 OAuth 2.0 直发台** (`#overseas-publish-box`) in Settings with live env-var readiness badges, `dry_run` preview (also enabled read-only in `--demo` mode while blocking live dispatch), and live publish with audit logging.
- **Render Pool & Overseas Adapter Completion**:
  - Added `douyin_video` (Edge-TTS + Remotion MP4) execution and per-job workspace `db_path` pinning to `core/render_queue.py`.
  - Upgraded `core/overseas_publishers.py` with Instagram Reels container readiness polling (`GET /{creation_id}?fields=status_code` until `FINISHED`, aborting on `ERROR`/`EXPIRED`), YouTube Shorts local workspace MP4 resumable binary `PUT` upload with path-containment validation, and structured `HTTPError` handling.

## [1.25.0] - 2026-12-13
- **Production Docker Overlay & Security Hardening**: Added [docker-compose.prod.yml](docker-compose.prod.yml) (log rotation, `.env` loading, auth/scheduler/render-worker defaults), [.env.example](.env.example), and hardened [infra/nginx.conf](infra/nginx.conf) with `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy: same-origin`, and `client_max_body_size 40m`.
- **Automated Multi-Workspace Backup CLI (`scripts/backup_workspaces.py`)**: Added a zero-dependency cron-ready backup script that exports sanitized ZIPs for every registered workspace into dated directories and automatically prunes expired backups (`--keep-days`).

## [1.24.0] - 2026-12-13
- **Overseas Official OAuth 2.0 Publishing Adapters (`core/overseas_publishers.py`, `/api/publish/overseas/*`)**: Added pure-stdlib OAuth 2.0 publishing adapters for **TikTok Content Posting API** (Inbox Draft `PULL_FROM_URL`), **Instagram Graph API** (2-step Container Create → Media Publish for Reels/Images), and **YouTube Data API v3** (`#Shorts` auto-tagging + `private` safe-default resumable upload init), complete with plugin compliance enforcement, `dry_run` previewing, masked env-var readiness status, audit logging, and docs in [docs/SERVER_PUBLISHING.md](docs/SERVER_PUBLISHING.md).

## [1.23.0] - 2026-12-13
- **Bounded-Concurrency Async Render Worker Pool (`core/render_queue.py`, `render_jobs` SQLite table)**: Added a zero-dependency bounded render queue (`SOA_RENDER_WORKERS`, default 1, max 4) to prevent OOM spikes from concurrent Chromium/Remotion renders on VPS/Docker hosts, backed by persistent `render_jobs` status tracking (`queued` / `running` / `done` / `error`), `GET /api/render/jobs`, `POST /api/render/enqueue`, and `runtime/` storage diagnostics (`db_bytes`, `assets_bytes`, `handoff_bytes`, `total_mb`).

## [1.22.0] - 2026-12-13
- **Commercial Packaging & Documentation Sync**: Updated [README.md](README.md) with the complete v1.11–v1.21 commercial & server-publishing capabilities, updated repository map (`publisher.py`, `scheduler.py`, `auth.py`, `branding.py`, `licensing.py`, `assets.py`, `plugins.py`, `metrics_import.py`, `scripts/edge_worker.py`), and cross-linked [docs/SERVER_PUBLISHING.md](docs/SERVER_PUBLISHING.md) and [docs/COMMERCIAL_DEPLOYMENT.md](docs/COMMERCIAL_DEPLOYMENT.md).

## [1.21.0] - 2026-12-13
- **Automated Metrics Backfill Importers (`core/metrics_import.py`, `POST /api/metrics/import`)**: Added a zero-dependency CSV analytics backfill engine supporting X Analytics (English), Xiaohongshu Creator Center (Chinese/UTF-8 BOM), and Douyin Creator Center CSV exports, with automatic platform/column detection, formatted number parsing (`1.5万` / `2.5k` / `1,234`), `dry_run` previewing, smart title/ID upsert into `state_db` without duplicating scheduled posts, audit logging, and an inline **📥 导入 CSV 战报** drawer in the Calendar view.

## [1.20.0] - 2026-12-12
- **Offline Signed Commercial License Verification (`core/licensing.py`, `/api/license/*`)**: Added zero-dependency HMAC-SHA256 signed offline license key issuance and verification (`SOA1.<payload>.<sig>`), supporting `pro` / `agency` / `enterprise` tiers with licensee, expiry, and workspace quota metadata while keeping Community (`AGPL-3.0`) mode unrestricted when unconfigured.
- **Team Activity Audit Log & CSV Export (`audit_logs` in `core/state_db.py`, `/api/audit/logs`, `/api/audit/export`)**: Automatically records approvals, publish confirmations, and license activations with actor/role/timestamp, surfaced in Settings with one-click CSV export.

## [1.19.0] - 2026-12-12
- **Per-Workspace Media Asset Library (`core/assets.py`, `/api/assets*`)**: Added isolated product photo, logo, and B-roll video storage under `runtime/assets/` with strict extension + magic-byte validation (`PNG/JPG/WebP/GIF/MP4/WebM`, 25 MB limit), tag filtering, 1-click `/media/assets/...` path copy, and an inline Media Library gallery in Studio.
- **Overseas Platform Plugin Catalog (`core/plugins.py`, `/api/plugins*`)**: Added declarative overseas DTC platform plugin registry (`TikTok Short Video`, `Instagram Reels & Carousel`, `YouTube Shorts`) with per-workspace activation (`runtime/plugins.json`), compliance metadata, official API specifications, and Settings toggle cards.

## [1.18.0] - 2026-12-12
- **Background Schedule Runner & Overdue Alerts (`core/scheduler.py`)**: Added idempotent scheduler tick engine that dispatches due `x_api_v2` publish jobs, stages due `browser_handoff` jobs with Feishu/WeCom/Telegram/DingTalk reminders, and sends overdue calendar digests.
- **CLI, API & Calendar UI Controls**: Added `python3 core/agent_cli.py tick [--dry-run] [--json]`, `GET /api/scheduler/status`, `POST /api/scheduler/tick`, optional in-process daemon (`SOA_SCHEDULER_ENABLED=true`, `SOA_SCHEDULER_INTERVAL=300`), and Calendar UI **🧪 调度演练 / ▶ 立即巡检触发** controls.

## [1.17.0] - 2026-12-12
- **Standalone Residential-IP Edge Publisher Worker (`scripts/edge_worker.py`)**: Added a zero-dependency Python stdlib CLI that runs on any home-broadband Mac, Mini PC, or AdsPower host to poll `POST /api/publish/edge/claim` (with Bearer `SOA_EDGE_WORKER_TOKEN`), download `handoff_manifest.json` and staged PNG/MP4 assets with strict filename sanitization, generate ready-to-paste `copy_text.txt`, optionally open the staged folder + creator upload URL locally (`--open-browser`), and report `awaiting_confirm` / `published` / `failed` back to the cloud server (`--interactive` or unattended mode).
- **Edge Claim Enrichment & Docs**: Included `creator_url` in `/api/publish/edge/claim` responses and documented Edge Worker deployment in [docs/SERVER_PUBLISHING.md](docs/SERVER_PUBLISHING.md).

## [1.16.0] - 2026-12-12
- **Calendar Week & Agenda Workflows**: Added `月视图` / `周视图` / `议程视图` view switcher in the Content Calendar while preserving the existing month grid and per-item inline editing. Highlighted overdue scheduled items (`status=scheduled` with date before today) across all three views and grouped the Agenda view into Overdue, Upcoming 7 Days, and Draft/Unassigned queues.
- **Confirmed Batch Date Shifts (`state_db.batch_shift_calendar_dates`, `POST /api/calendar/batch-shift`)**: Added multi-select checkboxes + one-click `🔴 选中逾期排期` + mandatory `dry_run` Before → After preview summary before applying atomic date shifts (automatically skipping already-published items).

## [1.15.0] - 2026-12-12
- **Read-Only Workspace Health Overview (`workspaces.get_portfolio_health`)**: Upgraded `/api/workspaces/summary` and the Overview portfolio table to report per-workspace `draft_count`, `upcoming_count`, `overdue_count`, `pending_approvals`, `pending_publish_jobs`, `last_activity`, `brand_kit_ready`, and clickable warning pills that switch workspaces and jump directly to the relevant tab (`calendar` / `studio` / `settings`) — querying each workspace strictly read-only (`mode=ro`) without switching active state.
- **Per-Workspace Brand Kit (`brand_kit.json`, `/api/brand-kit`)**: Added isolated brand knowledge storage (brand name, industry, audience, voice, product facts, forbidden claims, CTA) included in sanitized workspace ZIP backups/restores, with automatic prompt injection into Creator Studio (`router.build_multiplatform_brief` & BYOK API generation) and a dedicated Brand Kit editor in Settings.

## [1.14.0] - 2026-12-12
- **Commercial Auth & 3-Role RBAC (`core/auth.py`)**: Added zero-dependency PBKDF2-SHA256 password hashing, HMAC-SHA256 signed `HttpOnly` session cookies (`soa_session`), and declarative 3-role RBAC (`admin`, `operator`, `viewer`) across all Workbench GET/POST/PUT routes; stays disabled by default for frictionless local single-user and `--demo` usage until `SOA_ADMIN_PASSWORD` or `config/users.local.yaml` is configured.
- **Studio Draft Approval Workflow (`approval_records` in `core/state_db.py`)**: Added per-workspace draft approval state tracking (`draft` / `in_review` / `approved` / `rejected` with submitter, reviewer, and comment), `/api/approvals*` endpoints, and an inline Studio Approval Bar (`📨 提交审核` / `✅ 审核通过` / `↩ 驳回修改`).
- **White-Label Branding (`core/branding.py`)**: Added live customizable brand name, tagline, accent color, logo URL, and Markdown report footer via `config/branding.local.yaml` / `SOA_BRAND_*` env vars, `/api/branding`, Settings UI, and [docs/COMMERCIAL_DEPLOYMENT.md](docs/COMMERCIAL_DEPLOYMENT.md).

## [1.13.0] - 2026-12-12
- **Unified Server Publishing Pipeline (`core/publisher.py`, `publish_jobs` SQLite table)**: Added a guardrail-enforced server publishing queue supporting three production-safe delivery modes:
  - **X Official API v2 (`x_api_v2`)**: Pure-stdlib OAuth 1.0a HMAC-SHA1 signing, image upload (`media/upload.json`), `POST /2/tweets`, dry-run previewing, masked per-workspace credential storage/clearing in Settings, and automatic `state_db` attribution ingest on success.
  - **Server Browser Handoff (`browser_handoff`)**: Stages rendered PNG/MP4 assets and `handoff_manifest.json` into `runtime/browser_handoff/<workspace>/<job_id>/` (mounted read-only at `/home/seluser/handoff` in `docker-compose.browser.yml`), transitioning jobs to `awaiting_confirm` for human-in-the-loop confirmation in `/browser/` (noVNC).
  - **Edge Worker Pull Queue (`edge_worker`)**: Added atomic `POST /api/publish/edge/claim`, `POST /api/publish/edge/report`, and path-contained artifact downloads (`GET /api/publish/jobs/<id>/artifact/<filename>`) gated by `SOA_EDGE_WORKER_TOKEN` for home-broadband / AdsPower local publisher workers.
- **Studio Publish Queue & Settings UI**: Added `🚀 入发布队列` actions across X, Xiaohongshu, and Douyin Studios, an interactive Publish Queue table (`🧪 演练` / `▶ 执行` / `✅ 确认已发` / `✕`), and [docs/SERVER_PUBLISHING.md](docs/SERVER_PUBLISHING.md).

## [1.12.0] - 2026-12-12
- **Local Autosave & Draft Recovery (`web/static/draft_recovery.js`)**: Debounce-saves in-progress X, Xiaohongshu, and Douyin editor fields to browser `localStorage` keyed by workspace/platform/episode (with `pagehide`/`beforeunload` flush, strict field whitelisting so secrets/webhooks/API keys are never stored, and read-only Demo mode bypass).
- **Restore & Discard Recovery Banners**: On reload or episode switch, detects when a saved local snapshot differs from the server draft and surfaces one-click `🔄 恢复本地草稿` / `🗑 丢弃暂存` banners per Studio; automatically clears snapshots on save, render, rollback, explicit discard, or workspace deletion, and tracks Brand Preset application as dirty edits.

## [1.11.0] - 2026-12-12
- **Single-User Server Browser Prototype**: Added an optional Selenium Chromium sidecar with a persistent browser profile per active workspace, password-gated noVNC viewer embedded at `/browser/`, and workbench APIs to start, inspect, and stop one browser session. Demo mode disables browser controls; Selenium ports remain private to Docker networking.

## [1.10.0] - 2026-12-12
- **Studio Unsaved-Edit Reliability**: Switched dirty tracking to delegated input/change handlers so dynamically added Douyin beats are tracked, preserved edits in other platform studios across refreshes, and added unsaved guards for Douyin episode changes and workspace replacement actions.
- **Demo Workspace Count Clarity**: The active demo workspace summary now reflects its sample calendar counts and labels the rows as demo data instead of showing zero counts across the board.

## [1.9.0] - 2026-12-12
- **Studio Keyboard Save & Unsaved-Changes Guard**: Added Cmd/Ctrl+S for the active X, Xiaohongshu, or Douyin studio; dirty-state badges and prompts when switching studios, leaving the studio, changing workspaces, or closing the page.
- **Multi-Brand Workspace Summary**: Added `/api/workspaces/summary` and an overview table with per-workspace content, scheduled, and published item counts.

## [1.8.0] - 2026-12-12
- **Calendar Click-to-Schedule & Inline Quick-Edit / Reschedule**: Added `state_db.update_content_item()` and `POST /api/calendar/update` allowing operators to click any calendar cell to schedule on that date, or click any chip / `✏️` action to reschedule dates, edit titles/formats/statuses, and manually log `views`/`likes`/`comments`/`saves` metrics.
- **Per-Channel Webhook Health Probe & Latency Timing**: Added `channel` targeting and `latency_ms` timing to `notifier.send_notification()` + `POST /api/notify/test-channel` (including read-only Demo simulation), plus `⚡ 单测连通` buttons on each channel card in Settings.
- **Secret Clearing Lifecycle Fixes**: Added `clear_channels` to `notifier.save_notification_config()` (`🧹 清除` per channel card) and `clear_key` to `router.save_llm_config()` (`🧹 清除 Key` in BYOK LLM settings) so expired webhooks or API keys can be cleanly removed from the UI without editing YAML manually.
- **Douyin Dispatch Voice/Rate Fix**: Updated `POST /api/router/dispatch-all` (`auto_render: true`) to use the generated Douyin episode's actual `voice` and `rate` instead of hardcoding `zh-CN-XiaoxiaoNeural`.

## [1.7.0] - 2026-12-12
- **Visual Side-by-Side Draft Diff Preview**: Added `router.diff_draft_version()`, `POST /api/studio/{x,xiaohongshu}/diff` (also enabled read-only in `--demo` mode), and inline side-by-side comparison panels (`🔍 对比差异`) inside X and Xiaohongshu Studios so operators inspect exact field changes before confirming rollback.
- **Safe Workspace Backup ZIP Restore / Import**: Added `workspaces.import_workspace_zip()` and `POST /api/workspaces/import` with strict file-path whitelisting, symlink/path-traversal blocking, SQLite header verification, and secret exclusion (`accounts.local.yaml` never imported); also included `x/history/` & `xiaohongshu/history/` draft snapshots in backup ZIPs and added an `⬆ 恢复备份` drawer in the sidebar.
- **Xiaohongshu Brand Footer Fix**: Updated `renderer.build_xhs_slides_html()` to read the active workspace's configured `platforms.xiaohongshu.account_name` (and demo brand name in `--demo` mode) instead of hardcoding `"AI日常笔记"`.
- **Studio & Creator Daily Ergonomics**: Added Douyin beat reordering (`↑` / `↓`) with automatic scene renumbering, and Creator task history cleanup (`router.delete_task`, `POST /api/tasks/delete`, and per-task `🗑` button).

## [1.6.0] - 2026-12-12
- **MCP Zero-Copy Task Completion (`core/mcp_server.py`)**: Added `social_ops_complete_task` (write validated 3-platform JSON bundles directly into `runtime/tasks/`, with optional `auto_fix` and `dispatch_to_studios`), `social_ops_list_tasks`, `social_ops_autofix_content`, and active multi-brand workspace auto-binding on MCP stdio startup.
- **Studio Draft Version History & Rollback**: Automatically snapshots previous X and Xiaohongshu `current_draft.json` revisions into `runtime/{platform}/history/` on every save/dispatch/render (up to 15 revisions), backed by `GET /api/studio/{x,xiaohongshu}/history`, `POST /api/studio/{x,xiaohongshu}/rollback`, and one-click rollback controls in Studio UIs.
- **In-Studio One-Click Compliance Auto-Fix & Preset Management**: Added `✨ 一键净化` buttons directly inside X, Xiaohongshu, and Douyin Studios, plus Brand Preset delete buttons (`🗑`) wired to `POST /api/presets/delete` and `workspace_templates.json` inclusion in workspace backup ZIPs.
- **Product Defect Hardening**:
  - Excluded `scheduled` and `draft` calendar rows from `state_db.get_attribution()`, Xiaohongshu cooldown windows, and 14-day engagement trends so planned posts never distort win-rate metrics or trigger false format cooldowns.
  - Fixed `router.autofix_task_bundle()` to actually write cleaned Douyin `hook_2s`, `debate_cta`, and beat `headline`/`narration`/`subtitle` fields back to the bundle (and clean X `card_headline`).
  - Enforced the Settings `notification.enabled` switch inside `notifier.send_notification()` for live deliveries (while preserving `dry_run=True` previewing) and synced the audit timeline after Creator/Studio pushes.
  - Fixed `/api/hot-topics/refresh` to pass `--out` to the active multi-brand workspace, added workspace deletion confirmation, cleared stale Creator/Douyin state when switching to empty workspaces, and wrapped all unguarded Studio/Settings API & clipboard actions with user-facing toast error handling.

## [1.5.0] - 2026-12-10
- Added masked Notification Delivery Audit Log (`notification_logs` SQLite table, `state_db.log_notification_delivery`, `state_db.list_notification_logs`, `GET /api/notify/history`, plus demo audit receipts) and rendered the delivery timeline inside Settings (`#notify-history-list`).
- Added Pre-Publish Account & CLI Readiness Diagnostics (`ego_browser_ready`, `douyin_cli_ready`, and 3-platform `readiness` items) in `/api/setup/status` and Setup status pills.

## [1.4.0] - 2026-12-09
- Streamlined Workbench sidebar navigation from 7 tabs down to 5 clear pillars (`总览看板` / `内容创作台` / `视觉审阅工坊` / `排期与周报` / `配置与风控`).
- Merged Hot-Topic Radar into Creator Studio as a 1-click clickable topic inspiration bar (`#cr-radar-box`), added a visual 3-step pipeline (`① 定选题与模式` → `② 三端内容与合规` → `③ 出图分发与排期`), unified engine mode toggle (`$0` Subscription vs. BYOK API), collapsible task history drawer, and organized the delivery bar with a secondary `更多 ▾` menu.
- Consolidated the standalone Guardrails Lab page into a collapsible **Offline Policy Test Sandbox** inside **配置与风控**, while keeping all compliance checks & one-click sanitization built into Creator Studio and Studio draft saves.

## [1.3.0] - 2026-12-09
- Added Creator Studio inline Brand Style Preset binding (`router.apply_presets_to_task`, `POST /api/router/apply-presets`, and `#cr-x-preset` / `#cr-xhs-preset` toolbar), plus `dispatch_task_to_studios()` support for preserving `card_style` & applying selected presets on dispatch.
- Added batch Creator-to-Calendar scheduling (`router.schedule_task_to_calendar`, `POST /api/router/schedule-task`) and one-click **「📅 一键加入排期日历」** action in `一鱼三吃创作台`.

## [1.2.1] - 2026-12-09
- Added commercial industry demo profiles (`default`, `crossborder`, `mcn`) in `core/demo_profiles.py` with bespoke SVG cards, 14-day trends, multi-workspace lists, calendars, and `--demo-profile` CLI flag (`agent_cli.py serve`, `start.sh`).
- Added live in-UI demo profile switching (`POST /api/demo/profile` + topbar `#demo-profile-select` dropdown) so presenters can switch scenarios without restarting.
- Added B2B sales & onboarding guide [docs/CLIENT_DEMO_PLAYBOOK.md](docs/CLIENT_DEMO_PLAYBOOK.md) covering 10-minute client demo choreography, MCN vs. Cross-Border pitches, Q&A, and commercial licensing tiers.

## [1.2.0] - 2026-12-09
- Added 14-day engagement trend aggregation (`state_db.get_trend_series`) and an interactive SVG Trend Sparkline card in Overview with 7-day WoW delta badge.
- Added date-range filtering (`start` / `end`) to `state_db.list_calendar_items`, `state_db.export_report`, `GET /api/export/report`, plus a `仅导出本月` toggle in the Content Calendar view.
- Added Creator Studio one-click multi-platform compliance sanitization (`router.autofix_task_bundle`, `POST /api/router/autofix-task`, and **「✨ 一键合规净化三端」** button).

## [1.1.0] - 2026-12-08
- Fixed `TestRouterBriefAndImport` runtime isolation (`state_db.RUNTIME_DIR` monkeypatch) so unit tests never read live `runtime/` cooldown state.
- Added safe read-only MCP resources (`resources/list` & `resources/read`) for policies, schemas, and `SKILL.md` in `core/mcp_server.py` + `docs/MCP.md`, backed by an end-to-end `Content-Length:` stdio framing subprocess test.
- Surfaced Brand Style Presets (`POST /api/presets`, `GET /api/presets`) directly inside X and Xiaohongshu Studio UIs.

## [1.0.0] - 2026-12-08
- Added `core.__version__ = "1.0.0"`, `python3 core/agent_cli.py version [--json]`, `GET /health`, and pure-stdlib Docker `HEALTHCHECK` in `Dockerfile`.
- Added deterministic Guardrails Auto-Fix (`guardrails.auto_fix_content`, `POST /api/compliance/autofix`) + **「✨ 一键净化黑话/违规词」** button in Guardrails Lab.
- Added per-workspace custom style presets store (`workspace_templates.json` + `/api/presets*`).

## [0.9.0] - 2026-12-08
- Added zero-disk-write instant HTML card preview (`POST /api/studio/preview-html`, `renderer.build_x_card_html`, `renderer.build_xhs_slides_html`) inside X and Xiaohongshu Studios with live skin-swatch auto-refresh.
- Added Douyin Edge-TTS speaking rate preset selector (`+15%` / `+22%` / `+28%` / `+35%`) synced with live duration estimation, plus `cover.compare` side-by-side comparison card toggle in Douyin Studio UI.
- Fixed Douyin Edge-TTS `.venv` resolution inside custom Multi-Brand Workspaces (falling back to primary `runtime/douyin/.venv`).

## [0.8.0] - 2026-12-08
- Added zero-dependency safe offline stdio **MCP Server** (`core/mcp_server.py`, `agent_cli.py mcp`, `docs/MCP.md`).
- Added sanitized workspace backup ZIP export (`GET /api/workspaces/export`) and non-default workspace deletion (`POST /api/workspaces/delete`).
- Upgraded Douyin Studio with beat add/delete, per-beat Remotion layout selector, and real-time speech duration estimator (`25–48s` target indicator).
- Added automated `python3 core/agent_cli.py maintain` command (`py_compile`, `unittest`, `check-secrets`, `tsc --noEmit`, `git status`, local HTTP health probe).
- Synced `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`, `ROADMAP.md`, `SKILL.md`, and `docs/ARCHITECTURE.md`.

## [0.7.0] - 2026-12-08
- Switched community licensing to **AGPL-3.0** + [COMMERCIAL_LICENSE.md](COMMERCIAL_LICENSE.md) (Open-Core dual-license).
- Added **Multi-Brand Workspaces** (`core/workspaces.py`, `/api/workspaces*`) isolating per-brand `runtime/` databases, drafts, and accounts.
- Expanded visual template skins to **13 styles** across X (`3`), Xiaohongshu (`8`), and Douyin (`2`) with interactive swatch selectors.

## [0.6.0] - 2026-12-08
- Added cross-platform **Content Calendar & Markdown/CSV Report Export** (`core/state_db.py`, `/api/calendar`, `/api/export/report`).
- Added one-click **"Dispatch & Auto-Render All"** (`POST /api/router/dispatch-all` with `auto_render: true`).
- Added zero-dependency `tests/test_core.py` `unittest` suite and GitHub Actions CI integration.

## [0.5.0] - 2026-12-08
- Eliminated Remotion git-dirtying by switching `render_vibemotion.py`, `render_cinematic.py`, and `render_xhs_cards.py` to dynamic `--props` + `calculateMetadata`.
- Added Douyin `editorial` theme, Web Setup/Onboarding wizard, masked notification editor, `--demo` client showcase mode, `start.sh`, `Dockerfile`, and `docker-compose.yml`.

## [0.4.0] - 2026-12-07
- Unified symmetric 5-step Studio workflow across X, Xiaohongshu, and Douyin + `core/renderer.py` headless Chrome PNG renderer.

## [0.3.0] - 2026-12-07
- Added Dual-Engine Creator Studio (`core/router.py`, `$0` Subscription Briefs + optional BYOK OpenAI-compatible API).

## [0.2.0] - 2026-12-07
- Added zero-dependency Web Operations Workbench (`web/server.py`, `web/static/`) and offline Agent Brain (`state_db.py`, `guardrails.py`, `notifier.py`, `skills/social-ops/SKILL.md`).

## [0.1.0] - 2026-12-07
- Initialized sanitized `social-ops-agent` monorepo across X, Xiaohongshu, and Douyin.
