import argparse
import html
import json
from pathlib import Path

ACCENTS = {
    "cyan": {"main": "#22D3EE", "soft": "rgba(34,211,238,0.14)", "border": "rgba(34,211,238,0.42)", "glow": "rgba(34,211,238,0.22)"},
    "amber": {"main": "#FBBF24", "soft": "rgba(251,191,36,0.14)", "border": "rgba(251,191,36,0.42)", "glow": "rgba(251,191,36,0.22)"},
    "violet": {"main": "#A78BFA", "soft": "rgba(167,139,250,0.14)", "border": "rgba(167,139,250,0.42)", "glow": "rgba(167,139,250,0.22)"},
}

BASE_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body {
  width: 1080px;
  height: 1920px;
  overflow: hidden;
  background: #060913;
  color: #F8FAFC;
  font-family: "PingFang SC", "Hiragino Sans GB", "STHeiti", -apple-system, BlinkMacSystemFont, sans-serif;
  -webkit-font-smoothing: antialiased;
}
.canvas {
  position: relative;
  width: 1080px;
  height: 1920px;
  background:
    radial-gradient(900px 700px at 20% 18%, var(--glow), transparent 65%),
    radial-gradient(800px 650px at 82% 72%, rgba(56, 189, 248, 0.12), transparent 65%),
    linear-gradient(165deg, #060913 0%, #0B1224 55%, #070B16 100%);
}
.grid {
  position: absolute;
  inset: 0;
  background-image:
    linear-gradient(rgba(148, 163, 184, 0.055) 1px, transparent 1px),
    linear-gradient(90deg, rgba(148, 163, 184, 0.055) 1px, transparent 1px);
  background-size: 54px 54px;
  mask-image: linear-gradient(to bottom, transparent 0%, black 15%, black 82%, transparent 100%);
}
/* Douyin safe zone: top 190px, right 165px, bottom 390px, left 64px */
.safe {
  position: absolute;
  top: 190px;
  left: 64px;
  right: 165px;
  bottom: 400px;
  display: flex;
  flex-direction: column;
}
.topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 22px;
}
.pill {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  padding: 10px 22px;
  border-radius: 999px;
  background: var(--soft);
  border: 1.5px solid var(--border);
  color: var(--accent);
  font-size: 26px;
  font-weight: 700;
  letter-spacing: 0.5px;
}
.dot {
  width: 12px;
  height: 12px;
  border-radius: 50%;
  background: var(--accent);
  box-shadow: 0 0 14px var(--accent);
}
.ai-tag {
  font-size: 22px;
  font-weight: 600;
  color: rgba(226, 232, 240, 0.72);
  padding: 8px 16px;
  border-radius: 10px;
  background: rgba(15, 23, 42, 0.78);
  border: 1px solid rgba(148, 163, 184, 0.22);
}
.progress-track {
  width: 100%;
  height: 8px;
  background: rgba(148, 163, 184, 0.16);
  border-radius: 999px;
  overflow: hidden;
  margin-bottom: 44px;
}
.progress-fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, var(--accent), #60A5FA);
}
.headline {
  font-size: 62px;
  font-weight: 800;
  line-height: 1.18;
  letter-spacing: -0.5px;
  color: #FFFFFF;
  margin-bottom: 42px;
  text-shadow: 0 8px 28px rgba(0, 0, 0, 0.45);
}
.stage {
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 24px;
  padding-bottom: 150px;
}
.card {
  background: rgba(15, 23, 42, 0.78);
  border: 1.5px solid rgba(148, 163, 184, 0.22);
  border-left: 6px solid var(--accent);
  border-radius: 24px;
  padding: 32px 34px;
  box-shadow: 0 18px 42px rgba(2, 6, 23, 0.55);
}
.card-badge {
  display: inline-block;
  font-size: 24px;
  font-weight: 700;
  color: var(--accent);
  background: var(--soft);
  padding: 6px 16px;
  border-radius: 10px;
  margin-bottom: 14px;
}
.card-title {
  font-size: 38px;
  font-weight: 800;
  color: #F8FAFC;
  line-height: 1.25;
  margin-bottom: 10px;
}
.card-desc {
  font-size: 28px;
  font-weight: 500;
  color: #CBD5E1;
  line-height: 1.42;
}
.terminal {
  background: rgba(9, 13, 24, 0.94);
  border: 1.5px solid var(--border);
  border-radius: 24px;
  overflow: hidden;
  box-shadow: 0 24px 54px rgba(2, 6, 23, 0.75);
}
.term-head {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 20px 26px;
  background: rgba(30, 41, 59, 0.65);
  border-bottom: 1px solid rgba(148, 163, 184, 0.16);
}
.term-btn { width: 15px; height: 15px; border-radius: 50%; }
.term-title { margin-left: 10px; font-size: 23px; color: #94A3B8; font-family: "Menlo", "SF Mono", monospace; }
.term-body {
  padding: 32px 30px;
  display: flex;
  flex-direction: column;
  gap: 18px;
  font-family: "Menlo", "SF Mono", "PingFang SC", monospace;
  font-size: 26px;
  line-height: 1.45;
}
.term-cmd { color: #38BDF8; font-weight: 700; }
.term-ok { color: #34D399; font-weight: 600; }
.term-run { color: #FBBF24; font-weight: 700; }
.grid2x2 {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 22px;
}
.gcard {
  background: rgba(15, 23, 42, 0.82);
  border: 1.5px solid rgba(148, 163, 184, 0.22);
  border-radius: 24px;
  padding: 32px 26px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.gnum {
  font-size: 32px;
  font-weight: 800;
  color: var(--accent);
  font-family: "Menlo", monospace;
}
.gtitle { font-size: 34px; font-weight: 800; color: #FFFFFF; line-height: 1.2; }
.gdesc { font-size: 25px; color: #CBD5E1; line-height: 1.4; }
.metric-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: rgba(15, 23, 42, 0.82);
  border: 1.5px solid var(--border);
  border-radius: 24px;
  padding: 34px 36px;
}
.metric-left { display: flex; flex-direction: column; gap: 8px; }
.metric-label { font-size: 34px; font-weight: 800; color: #F8FAFC; }
.metric-sub { font-size: 25px; color: #94A3B8; }
.metric-val { font-size: 56px; font-weight: 900; color: var(--accent); letter-spacing: -1px; }
.compare {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 22px;
}
.ccol {
  background: rgba(15, 23, 42, 0.85);
  border: 1.5px solid rgba(148, 163, 184, 0.24);
  border-radius: 24px;
  padding: 34px 28px;
  display: flex;
  flex-direction: column;
  gap: 18px;
}
.ccol.highlight { border-color: var(--border); background: rgba(17, 26, 48, 0.92); }
.ctitle { font-size: 28px; font-weight: 700; color: #94A3B8; }
.chigh { font-size: 46px; font-weight: 900; color: var(--accent); line-height: 1.15; }
.cunit { font-size: 24px; color: #E2E8F0; font-weight: 600; }
.cpts { display: flex; flex-direction: column; gap: 12px; margin-top: 8px; }
.cpt { font-size: 25px; color: #CBD5E1; line-height: 1.35; }
.cta-box {
  background: linear-gradient(145deg, rgba(15, 23, 42, 0.92), rgba(30, 41, 59, 0.78));
  border: 2px solid var(--border);
  border-radius: 28px;
  padding: 44px 38px;
  display: flex;
  flex-direction: column;
  gap: 26px;
}
.cta-title { font-size: 44px; font-weight: 900; color: #FFFFFF; line-height: 1.25; }
.cta-pt {
  font-size: 30px;
  font-weight: 700;
  color: #E2E8F0;
  padding: 20px 24px;
  border-radius: 16px;
  background: var(--soft);
  border: 1px solid var(--border);
}
.subtitle-wrap {
  position: absolute;
  left: 64px;
  right: 165px;
  bottom: 405px;
  display: flex;
  justify-content: center;
}
.subtitle {
  display: inline-block;
  text-align: center;
  padding: 18px 30px;
  border-radius: 18px;
  background: rgba(2, 6, 23, 0.88);
  border: 1.5px solid rgba(255, 255, 255, 0.16);
  color: #FFFFFF;
  font-size: 36px;
  font-weight: 800;
  line-height: 1.32;
  box-shadow: 0 14px 36px rgba(0, 0, 0, 0.65);
}
"""


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def render_stage(beat: dict) -> str:
    layout = beat["layout"]
    if layout == "hero_terminal":
        lines_html = []
        for ln in beat["terminal_lines"]:
            cls = "term-cmd" if ln.startswith("$") else ("term-ok" if ln.startswith("✓") else "term-run")
            lines_html.append(f'<div class="{cls}">{esc(ln)}</div>')
        return f"""
        <div class="terminal">
          <div class="term-head">
            <div class="term-btn" style="background:#EF4444"></div>
            <div class="term-btn" style="background:#F59E0B"></div>
            <div class="term-btn" style="background:#10B981"></div>
            <div class="term-title">douyin-open-cli — zsh</div>
          </div>
          <div class="term-body">{"".join(lines_html)}</div>
        </div>
        """
    if layout == "cards":
        parts = []
        for c in beat["cards"]:
            parts.append(
                f"""
                <div class="card">
                  <div class="card-badge">{esc(c["badge"])}</div>
                  <div class="card-title">{esc(c["title"])}</div>
                  <div class="card-desc">{esc(c["desc"])}</div>
                </div>
                """
            )
        return "".join(parts)
    if layout == "grid2x2":
        parts = []
        for it in beat["items"]:
            parts.append(
                f"""
                <div class="gcard">
                  <div class="gnum">{esc(it["icon"])}</div>
                  <div class="gtitle">{esc(it["title"])}</div>
                  <div class="gdesc">{esc(it["desc"])}</div>
                </div>
                """
            )
        return f'<div class="grid2x2">{"".join(parts)}</div>'
    if layout == "metrics":
        parts = []
        for m in beat["metrics"]:
            parts.append(
                f"""
                <div class="metric-card">
                  <div class="metric-left">
                    <div class="metric-label">{esc(m["label"])}</div>
                    <div class="metric-sub">{esc(m["sub"])}</div>
                  </div>
                  <div class="metric-val">{esc(m["value"])}</div>
                </div>
                """
            )
        return "".join(parts)
    if layout == "comparison":
        left = beat["left"]
        right = beat["right"]
        lpts = "".join(f'<div class="cpt">• {esc(p)}</div>' for p in left["points"])
        rpts = "".join(f'<div class="cpt">• {esc(p)}</div>' for p in right["points"])
        return f"""
        <div class="compare">
          <div class="ccol highlight">
            <div class="ctitle">{esc(left["title"])}</div>
            <div class="chigh">{esc(left["highlight"])}</div>
            <div class="cunit">{esc(left["unit"])}</div>
            <div class="cpts">{lpts}</div>
          </div>
          <div class="ccol">
            <div class="ctitle">{esc(right["title"])}</div>
            <div class="chigh">{esc(right["highlight"])}</div>
            <div class="cunit">{esc(right["unit"])}</div>
            <div class="cpts">{rpts}</div>
          </div>
        </div>
        """
    if layout == "hero_cta":
        pts = "".join(f'<div class="cta-pt">{esc(p)}</div>' for p in beat["cta_points"])
        return f"""
        <div class="cta-box">
          <div class="cta-title">{esc(beat["cta_title"])}</div>
          {pts}
        </div>
        """
    return ""


def render_beat_html(beat: dict, idx: int, total: int) -> str:
    acc = ACCENTS.get(beat.get("accent", "cyan"), ACCENTS["cyan"])
    pct = round(((idx + 1) / total) * 100, 1)
    stage_html = render_stage(beat)
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<style>
:root {{
  --accent: {acc["main"]};
  --soft: {acc["soft"]};
  --border: {acc["border"]};
  --glow: {acc["glow"]};
}}
{BASE_CSS}
</style>
</head>
<body>
  <div class="canvas">
    <div class="grid"></div>
    <div class="safe">
      <div class="topbar">
        <div class="pill"><span class="dot"></span>{esc(beat["section"])}</div>
        <div class="ai-tag">AI 辅助生成 · {idx+1}/{total}</div>
      </div>
      <div class="progress-track"><div class="progress-fill" style="width:{pct}%"></div></div>
      <div class="headline">{esc(beat["headline"])}</div>
      <div class="stage">{stage_html}</div>
    </div>
    <div class="subtitle-wrap">
      <div class="subtitle">{esc(beat["subtitle"])}</div>
    </div>
  </div>
</body>
</html>
"""


def render_cover_html(cover: dict) -> str:
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<style>
:root {{
  --accent: #22D3EE;
  --soft: rgba(34,211,238,0.16);
  --border: rgba(34,211,238,0.48);
  --glow: rgba(34,211,238,0.28);
}}
{BASE_CSS}
.cover-wrap {{
  position: absolute;
  top: 260px;
  left: 72px;
  right: 72px;
  bottom: 420px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  text-align: center;
  gap: 38px;
}}
.cover-tag {{
  display: inline-flex;
  align-items: center;
  gap: 12px;
  padding: 14px 32px;
  border-radius: 999px;
  background: var(--soft);
  border: 2px solid var(--border);
  color: #22D3EE;
  font-size: 32px;
  font-weight: 800;
}}
.cover-h1 {{
  font-size: 108px;
  font-weight: 900;
  line-height: 1.12;
  color: #FFFFFF;
  letter-spacing: -1px;
  text-shadow: 0 12px 40px rgba(0,0,0,0.6);
}}
.cover-h2 {{
  font-size: 96px;
  font-weight: 900;
  line-height: 1.14;
  background: linear-gradient(90deg, #22D3EE, #FBBF24);
  -webkit-background-clip: text;
  color: transparent;
}}
.cover-card {{
  margin-top: 10px;
  padding: 30px 40px;
  border-radius: 26px;
  background: rgba(15, 23, 42, 0.85);
  border: 1.5px solid rgba(148, 163, 184, 0.28);
  font-size: 36px;
  font-weight: 700;
  color: #E2E8F0;
  line-height: 1.4;
}}
.cover-badge {{
  padding: 10px 24px;
  border-radius: 12px;
  background: rgba(15, 23, 42, 0.8);
  border: 1px solid rgba(148, 163, 184, 0.25);
  font-size: 24px;
  color: #94A3B8;
  font-weight: 600;
}}
</style>
</head>
<body>
  <div class="canvas">
    <div class="grid"></div>
    <div class="cover-wrap">
      <div class="cover-tag"><span class="dot"></span>{esc(cover["tag"])}</div>
      <div class="cover-h1">{esc(cover["title_line1"])}</div>
      <div class="cover-h2">{esc(cover["title_line2"])}</div>
      <div class="cover-card">{esc(cover["sub"])}</div>
      <div class="cover-badge">{esc(cover["badge"])} · AI Automation Lab</div>
    </div>
  </div>
</body>
</html>
"""


REPO_ROOT = Path(__file__).resolve().parents[3]
DOUYIN_RUNTIME = REPO_ROOT / "runtime" / "douyin"

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--episode-dir",
        default=str(DOUYIN_RUNTIME / "drafts" / "ep01"),
    )
    args = parser.parse_args()
    ep_dir = Path(args.episode_dir)
    ep = json.loads((ep_dir / "episode.json").read_text(encoding="utf-8"))
    html_dir = ep_dir / "html"
    html_dir.mkdir(parents=True, exist_ok=True)
    (ep_dir / "frames").mkdir(parents=True, exist_ok=True)

    (html_dir / "cover.html").write_text(render_cover_html(ep["cover"]), encoding="utf-8")
    beats = ep["beats"]
    for i, beat in enumerate(beats):
        (html_dir / f"beat_{beat['id']}.html").write_text(
            render_beat_html(beat, i, len(beats)), encoding="utf-8"
        )
    print(f"Generated cover.html + {len(beats)} beat HTML files in {html_dir}")


if __name__ == "__main__":
    main()
