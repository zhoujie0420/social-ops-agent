# X (Twitter) — Read-Only Radar & Draft Module

Twice-daily (`10:00` & `22:00`) Blue-V growth workflow operating in **Zero-Write Read-Only Mode** to eliminate anti-bot lockouts while preserving fast human-in-the-loop publishing.

## Files
- [playbooks/x_growth_playbook.md](playbooks/x_growth_playbook.md): Voice, anti-deboost, mid-tier peer selection (`3K–80K` followers), and `/account/access` circuit-breaker rules.
- [templates/x_card.html](templates/x_card.html): `1200x675` dark-mode macro/AI data card HTML template.
- [sidecar.example.json](sidecar.example.json): Sanitized Antigravity scheduled sidecar template.

## Local Runtime Outputs (`../../runtime/x/`, gitignored)
- `x_analytics_history.json`: Longitudinal snapshots of followers, main-post views, and reply-view recovery.
- `replied_log.json`: Deduplication log of previously engaged tweet URLs.
- `daily_drafts.md` + `x_card.png`: Ready-to-copy English main post + 2 peer reply drafts generated for mobile posting.
