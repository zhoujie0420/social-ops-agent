# Commercial Deployment Guide (Auth, RBAC & White-Label)

`social-ops-agent` remains zero-config for single-user local usage, while supporting full **login authentication, 3-role RBAC, draft approvals, and white-label branding** for commercial agency / enterprise server deployments.

## 1. Enabling Authentication & 3-Role RBAC

Auth is **automatically enabled** when either `SOA_ADMIN_PASSWORD` is set or `config/users.local.yaml` exists.

### Quick Start (Admin Bootstrap via Env)

```bash
export SOA_AUTH_ENABLED=true
export SOA_ADMIN_USER=admin
export SOA_ADMIN_PASSWORD="use-a-strong-password"
export SOA_SESSION_SECRET="$(openssl rand -hex 32)"
python3 core/agent_cli.py serve --host 127.0.0.1 --port 8787
```

### Multi-User Team Config (Web UI or `config/users.local.yaml`, gitignored)

Admins can add/update/delete `admin`, `operator`, and `viewer` accounts directly in **配置与风控 → 👥 团队成员与 3 角色权限管理 (Team & RBAC)** (`GET/POST /api/auth/users`, `POST /api/auth/users/delete`). Passwords are salted & hashed with PBKDF2-SHA256 (`200,000` rounds) and persisted with `0600` permissions to `config/users.local.yaml`, with automatic last-admin and self-delete lockout protection.

You can also pre-provision `config/users.local.yaml` manually:

```bash
python3 -c 'from core import auth; print(auth.hash_password("your-password"))'
```

Then place users in `config/users.local.yaml`:

```yaml
users:
  admin:
    role: admin
    display_name: "运营主管"
    password_hash: "pbkdf2_sha256$200000$<salt>$<hash>"
  ops_lily:
    role: operator
    display_name: "内容运营 Lily"
    password_hash: "pbkdf2_sha256$200000$<salt>$<hash>"
  client_brand_a:
    role: viewer
    display_name: "甲方只读"
    password_hash: "pbkdf2_sha256$200000$<salt>$<hash>"
```

### Role Matrix

| Role | View & Export Reports | Edit Drafts / Render / Submit Review | Approve/Reject Reviews & Manage Secrets/Workspaces/Branding |
|---|---|---|---|
| `admin` | Yes | Yes | Yes |
| `operator` | Yes | Yes | No (`403 Forbidden`) |
| `viewer` | Yes | No (`403 Forbidden`) | No (`403 Forbidden`) |

## 2. White-Label Branding

Configure via **配置与风控 → 🎨 白标品牌定制** (saved to gitignored `config/branding.local.yaml`) or environment variables:
- `SOA_BRAND_NAME`
- `SOA_BRAND_TAGLINE`
- `SOA_BRAND_ACCENT` (6-digit hex, e.g. `#0ea5e9`)
- `SOA_BRAND_LOGO_URL`
- `SOA_BRAND_FOOTER` (printed in exported Markdown client reports)

## 3. Offline Commercial License Keys & Audit Logs

Issue a signed offline commercial license key (zero SaaS phone-home):

```bash
python3 -c 'from core import licensing; print(licensing.issue_license_key(licensee="Acme Agency", tier="agency", expires_at="2027-12-31", max_workspaces=25))'
```

Activate it via **配置与风控 → 📜 商业授权与团队审计日志** (stored in gitignored `config/license.local.key`) or by setting `SOA_LICENSE_KEY`. Team approvals, publishing confirmations, and license activations are recorded in `audit_logs` and exportable at `GET /api/audit/export`.

## 4. Production Docker Compose & Automated Backups

```bash
cp .env.example .env
# Edit .env with strong SOA_ADMIN_PASSWORD, SOA_SESSION_SECRET, and optional API tokens

docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

Schedule daily sanitized backups for all workspaces (keeps 14 days by default):

```bash
30 3 * * * cd /opt/social-ops-agent && python3 scripts/backup_workspaces.py --out-dir ./backups --keep-days 14
```

## 5. Optional PostgreSQL Backend & Request-Scoped Workspaces (`v1.30`)

Built-in SQLite requires zero configuration and remains the default. For multi-instance or higher-concurrency SaaS deployments:

1. Install a PostgreSQL DB-API driver (`pip install "psycopg[binary]"` or `pip install psycopg2-binary`).
2. Set `SOA_DATABASE_URL=postgresql://user:pass@host:5432/social_ops_agent` in `.env`.
3. `core/db_adapter.py` automatically translates schema/queries to PostgreSQL and isolates each brand workspace into its own schema (`soa_<workspace_slug>`).
4. API clients and multi-user dashboards can target a specific workspace per request without mutating process-global state by passing `X-SOA-Workspace: <slug>` (or `?workspace=<slug>`). Verify active storage backend at `GET /health` (`db_backend`, `workspace_context_supported`).


