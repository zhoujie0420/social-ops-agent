# Server Publishing Architecture (`social-ops-agent`)

`social-ops-agent` uses a **hybrid, guardrail-first publishing pipeline** (`core/publisher.py` + `publish_jobs` table in SQLite) designed specifically for real-world Linux server deployments where datacenter IPs face strict anti-bot risk controls on Xiaohongshu and Douyin.

## 1. Three Server-Safe Publishing Modes

| Mode | Best For | How It Works | Risk Profile |
|---|---|---|---|
| `x_api_v2` | **X (Twitter)** | Official X API v2 (`POST /2/tweets` + v1.1 media upload) signed via pure-stdlib OAuth 1.0a HMAC-SHA1. Runs `guardrails.check_content()` before sending. | **Zero ban risk**; works cleanly from any cloud datacenter IP. |
| `browser_handoff` | **Xiaohongshu & Douyin** (server browser) | Stages rendered PNGs/MP4 + `handoff_manifest.json` under `runtime/browser_handoff/<workspace>/<job_id>/`, mounted read-only at `/home/seluser/handoff` inside `remote-browser` (`docker-compose.browser.yml`). Operator confirms via `/browser/` (noVNC) and clicks **✅ 确认已发** to ingest into `state_db`. | **Human-in-the-loop**; avoids headless scraping/CAPTCHA bypasses. |
| `edge_worker` | **Xiaohongshu & Douyin** (residential IP) | Cloud server queues the job; a lightweight local worker on a home-broadband Mac/Mini PC (or AdsPower host) polls `POST /api/publish/edge/claim`, downloads staged artifacts via `GET /api/publish/jobs/<id>/artifact/<file>`, prefills the local browser profile, and reports back via `POST /api/publish/edge/report`. | **Lowest shadow-ban risk**; combines 24/7 cloud control plane with residential IP execution. |

## 2. Configuration & Secrets

- **X API v2 credentials** can be saved in **配置与风控 → 服务器发布通道** (stored in gitignored `accounts.local.yaml` per workspace, never echoed back in plaintext) or injected via environment variables:
  - `SOA_X_API_KEY`
  - `SOA_X_API_SECRET`
  - `SOA_X_ACCESS_TOKEN`
  - `SOA_X_ACCESS_TOKEN_SECRET`
- **Edge Worker authentication**: set `SOA_EDGE_WORKER_TOKEN` on the server; workers send `Authorization: Bearer <token>` when calling `/api/publish/edge/claim`, `/api/publish/edge/report`, and `/api/publish/jobs/<id>/artifact/<filename>`.

## 3. API Quick Reference

- `GET /api/publish/status` — masked channel readiness and recent `publish_jobs`
- `POST /api/publish/config` — save or clear X API v2 credentials
- `POST /api/publish/enqueue` — enqueue from active Studio draft (`platform`, `mode`, `episode_id`, `execute_now`, `dry_run`)
- `POST /api/publish/execute` — run or dry-run a queued job (`job_id`, `dry_run`)
- `POST /api/publish/confirm` — confirm an `awaiting_confirm` job as published and ingest into `state_db`
- `POST /api/publish/cancel` — cancel a non-published job
- `POST /api/publish/edge/claim` — atomically claim the oldest queued `edge_worker` job
- `POST /api/publish/edge/report` — report `awaiting_confirm`, `published`, or `failed` back to the server
