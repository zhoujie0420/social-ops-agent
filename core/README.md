# Core Agent Architecture (`core/`)

`core/` provides the shared contracts and orchestration CLI that unify the three platform pipelines (`x`, `xiaohongshu`, `douyin`) into a single extensible Agent architecture.

## Execution Loop

Each platform adapter implements the same 7-stage lifecycle:

1. **Perceive**: Fetch unread mentions/comments, account metrics, and trending topics.
2. **Analyze & Reflect**: Compare performance by `format_id` or topic angle against historical JSON/JSONL logs; write reflection rules when engagement drops below threshold.
3. **Plan**: Select an eligible topic & visual format respecting cooldowns, jargon bans, and banned-account lists.
4. **Render**: Compile HTML cards (`1200x675` for X, `900x1200` for Xiaohongshu) or `1080x1920` Remotion MP4s + Edge-TTS audio (for Douyin).
5. **Guard**: Enforce `/account/access` / CAPTCHA circuit breakers, compliance word filters, and pre-commit secret checks.
6. **Publish or Stage Draft**: Execute read-only draft staging (`x`), browser publishing (`xiaohongshu`), or CLI bundle/publishing (`douyin`).
7. **Log**: Persist normalized snapshots matching `core/schemas/analytics.schema.json`.

## Shared Schemas
- [schemas/analytics.schema.json](schemas/analytics.schema.json)
- [schemas/content_draft.schema.json](schemas/content_draft.schema.json)
- [schemas/platform_policy.schema.json](schemas/platform_policy.schema.json)

## CLI Commands
```bash
python3 core/agent_cli.py status
python3 core/agent_cli.py doctor
python3 core/agent_cli.py check-secrets
```
