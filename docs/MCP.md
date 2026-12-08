# Safe Offline MCP Server (`core/mcp_server.py`)

`social-ops-agent` ships a **zero-dependency stdio MCP server** exposing the offline Agent Brain to Claude Desktop, Cursor, Antigravity, or any MCP-compatible host.

---

## Security & Anti-Ban Boundary

By design, this MCP server exposes **ONLY offline planning, compliance, attribution, calendar, and webhook notification tools**:
- `social_ops_attribution` — query SQLite win-rate weights & Xiaohongshu cooldown state
- `social_ops_check_compliance` — offline policy & banned-jargon gate
- `social_ops_route_topic` — generate `$0` Subscription Briefs or optional BYOK API bundles
- `social_ops_list_calendar` — read scheduled/draft/published calendar items
- `social_ops_schedule_item` — add upcoming planned items to the calendar
- `social_ops_list_templates` — inspect all 13 visual template skins across X, Xiaohongshu, and Douyin
- `social_ops_notify` — dry-run or push drafts to Feishu / WeWork / Telegram / DingTalk webhooks

### Read-Only MCP Resources (`resources/list` & `resources/read`)
- `social-ops://policy/{x,xiaohongshu,douyin}` — live compliance & cooldown rules
- `social-ops://schema/{analytics,draft,policy}` — shared JSON Schema contracts
- `social-ops://skill/social-ops` — full `SKILL.md` workflow instructions

> **Important**: It intentionally **DOES NOT** expose headless platform auto-posting tools (to keep account ban risk at zero). Actual browser execution continues to use persistent local browser profiles (`ego-browser`) or official `douyin-open-cli`.

---

## Quick Setup (Claude Desktop / Cursor / Antigravity)

Add the following entry to your MCP client configuration (replace `<REPO_PATH>` with your local clone path):

```json
{
  "mcpServers": {
    "social-ops-agent": {
      "command": "python3",
      "args": ["<REPO_PATH>/core/agent_cli.py", "mcp"]
    }
  }
}
```
