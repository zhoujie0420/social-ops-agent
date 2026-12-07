# Xiaohongshu (小红书) — Format-Rotated Lifestyle AI Operations

Daily (`19:30`) creator analytics, benchmark-inspired visual rotation, card rendering, publishing, and organic comment engagement.

## Files
- [playbooks/style_playbook.md](playbooks/style_playbook.md): Reweighted 5-format playbook anchoring every visual layout (`life_comic`, `community_chat`, `honest_review`, `opinion_note`, capped `light_infographic`) in relatable everyday lifestyle hooks, with a 2-post format cooldown and strict dev-jargon ban.
- [templates/cards.html](templates/cards.html): `900x1200` (`@2x`) HTML card template rendered via browser screenshot.
- [sidecar.example.json](sidecar.example.json): Sanitized Antigravity scheduled sidecar template.

## Local Runtime Outputs (`../../runtime/xiaohongshu/`, gitignored)
- `analytics_history.json`: Note-level impressions, views, CTR, likes, comments, saves, and `format_id` attribution.
- `cards.html` + `card_*.png`: Per-run generated carousel slides.
