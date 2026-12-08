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

## Upcoming Maintenance Backlog
- [ ] **v1.1 — Brand Presets UI Selector & MCP Resource Endpoints**: Surface workspace presets directly inside Studio headers and add MCP `resources/list` for playbooks & schemas.
- [ ] **v1.1 — Automated Release Check & CI Coverage Expansion**: Add MCP stdio subprocess framing test and Docker build verification in CI.
