# Douyin (抖音) — Autonomous Short-Video Pipeline

Daily (`09:00`) hot-topic harvesting, CLI analytics reflection, TTS synthesis (`edge-tts`), and deterministic `1080x1920` Remotion video rendering.

## Files
- [playbooks/strategy.md](playbooks/strategy.md): v3.0 mass-hot-topic & high-comment strategy + v2.2 anti-throttling rules.
- [playbooks/benchmarks.md](playbooks/benchmarks.md): Benchmark creator teardown & script templates.
- [scripts/](scripts/): Portable Python pipeline scripts (`fetch_hot_topics.py`, `generate_audio.py`, `render_vibemotion.py`, `render_cinematic.py`, `render_xhs_cards.py`, `build_html.py`, `assemble_video.py`, `parse_search.py`).
- [video-engine/](video-engine/): Remotion React + TypeScript composition engine (`DouyinEpisode`, `Cover`, `CinematicEpisode`, `CinematicCover`, `XhsDeck`).
- [examples/episode.example.json](examples/episode.example.json): Sample structured episode input.
- [sidecar.example.json](sidecar.example.json): Sanitized Antigravity scheduled sidecar template.

## Quick Setup
```bash
python3 -m venv ../../runtime/douyin/.venv
../../runtime/douyin/.venv/bin/pip install -r requirements.txt
cd video-engine && npm ci
```
