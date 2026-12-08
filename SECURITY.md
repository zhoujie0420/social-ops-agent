# Security & Privacy Policy

## Supported Scope
`social-ops-agent` enforces strict separation between public application code and private user state:
- Private configs live in gitignored `config/accounts.local.yaml` or `runtime/workspaces/<slug>/accounts.local.yaml`.
- Analytics, drafts, SQLite databases (`state.db`), and generated media live inside gitignored `runtime/`.
- HTTP endpoints (`/api/notify/status`, `/api/llm/status`) mask secrets (`••••xxxx`) and never return raw webhook URLs or API keys.
- Workspace ZIP backups (`export_workspace_zip`) explicitly exclude `accounts.local.yaml`, `.env`, and media binaries.
- `--demo` showcase mode locks all mutating endpoints with HTTP `403`.

## Reporting a Vulnerability
Please **do not** open a public issue containing credentials, reproduction tokens, or live webhook URLs. Report vulnerabilities privately via GitHub Security Advisories on `zhoujie0420/social-ops-agent`.
