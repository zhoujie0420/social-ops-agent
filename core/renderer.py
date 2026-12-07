#!/usr/bin/env python3
"""Zero-dependency headless Chrome HTML-to-PNG card renderer for X and Xiaohongshu."""

from __future__ import annotations

import html
import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
RUNTIME_DIR = REPO_ROOT / "runtime"
LOCAL_CONFIG_PATH = REPO_ROOT / "config" / "accounts.local.yaml"


def _read_local_handle(platform: str, fallback: str) -> str:
    """Read local display handle from gitignored config/accounts.local.yaml at runtime."""
    if not LOCAL_CONFIG_PATH.exists():
        return fallback
    in_plat = False
    target_key = "handle" if platform == "x" else "account_name"
    for raw in LOCAL_CONFIG_PATH.read_text(encoding="utf-8").splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        line = raw.strip()
        if indent == 2 and line.endswith(":"):
            in_plat = line[:-1].strip() == platform
            continue
        if in_plat and indent >= 4 and line.startswith(f"{target_key}:"):
            val = line.split(":", 1)[1].split("#", 1)[0].strip().strip('"').strip("'")
            return val or fallback
    return fallback


def find_chrome_binary() -> str:
    """Locate system Chrome/Chromium or Remotion's bundled chrome-headless-shell."""
    env_bin = (os.environ.get("CHROME_BIN") or "").strip()
    if env_bin and Path(env_bin).exists():
        return env_bin

    candidates = [
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        shutil.which("google-chrome") or "",
        shutil.which("chromium") or "",
        shutil.which("chromium-browser") or "",
    ]
    for cand in candidates:
        if cand and Path(cand).exists():
            return cand

    remotion_root = (
        REPO_ROOT / "platforms" / "douyin" / "video-engine" / "node_modules" / ".remotion" / "chrome-headless-shell"
    )
    if remotion_root.exists():
        for exe in remotion_root.rglob("chrome-headless-shell"):
            if exe.is_file() and os.access(exe, os.X_OK):
                return str(exe)

    raise RuntimeError("No Chrome/Chromium binary found. Set CHROME_BIN or install Google Chrome.")


def render_html_to_png(html_path: Path, out_png: Path, width: int, height: int, scale: int = 2) -> Path:
    chrome = find_chrome_binary()
    out_png.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        chrome,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--hide-scrollbars",
        f"--window-size={width},{height}",
        f"--force-device-scale-factor={scale}",
        f"--screenshot={out_png}",
        html_path.resolve().as_uri(),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=25)
    if res.returncode != 0 or not out_png.exists():
        cmd[1] = "--headless"
        res2 = subprocess.run(cmd, capture_output=True, text=True, timeout=25)
        if res2.returncode != 0 or not out_png.exists():
            raise RuntimeError(f"Chrome render failed: {(res2.stderr or res.stderr)[-300:]}")
    return out_png


def render_x_card(draft_data: dict[str, Any]) -> dict[str, Any]:
    """Render 1200x675@2x Wall-Street dark-mode card HTML & PNG into runtime/x/."""
    x_dir = RUNTIME_DIR / "x"
    x_dir.mkdir(parents=True, exist_ok=True)

    today_str = datetime.now().strftime("%b %-d, %Y").upper()
    eyebrow = str(draft_data.get("eyebrow") or f"MACRO & AI DESK · {today_str}")
    headline = str(draft_data.get("card_headline") or "Liquidity vs. Narrative")
    badge = str(draft_data.get("badge") or "Market Pulse · Live Tape")
    desk_note = str(draft_data.get("desk_note") or draft_data.get("cn_note") or "Balance sheets beat hype every cycle.")
    handle = str(draft_data.get("handle") or _read_local_handle("x", "@your_handle"))

    raw_metrics = draft_data.get("card_metrics") or []
    metrics = []
    accents = ["cyan", "amber", "emerald", "rose"]
    for idx in range(4):
        m = raw_metrics[idx] if idx < len(raw_metrics) and isinstance(raw_metrics[idx], dict) else {}
        metrics.append(
            {
                "accent": accents[idx % len(accents)],
                "label": str(m.get("label") or f"SIGNAL {idx + 1}"),
                "tag": str(m.get("tag") or "Watch"),
                "value": str(m.get("value") or "—"),
                "sub": str(m.get("sub") or "Update metric in Workbench"),
            }
        )

    cards_html = "\n".join(
        f"""      <div class="card {m['accent']}">
        <div class="card-top">
          <span class="label">{html.escape(m['label'])}</span>
          <span class="tag {m['accent']}">{html.escape(m['tag'])}</span>
        </div>
        <div class="value">{html.escape(m['value'])}</div>
        <div class="sub">{html.escape(m['sub'])}</div>
      </div>"""
        for m in metrics
    )

    page_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=1200, initial-scale=1.0" />
<title>{html.escape(headline)}</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1200px; height: 675px; overflow: hidden;
    background: #0B0F17; color: #F3F6FA;
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Inter", sans-serif;
    -webkit-font-smoothing: antialiased;
  }}
  .canvas {{
    width: 1200px; height: 675px; padding: 46px 54px 40px;
    display: flex; flex-direction: column; justify-content: space-between;
    background:
      radial-gradient(900px 420px at 88% -10%, rgba(56,189,248,0.12), transparent 60%),
      radial-gradient(700px 360px at 10% 110%, rgba(245,158,11,0.09), transparent 60%),
      #0B0F17;
    border: 1px solid rgba(255,255,255,0.06);
  }}
  .header {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 20px; }}
  .eyebrow {{ font-size: 13px; font-weight: 700; letter-spacing: 2.2px; text-transform: uppercase; color: #38BDF8; margin-bottom: 10px; }}
  .title {{ font-size: 38px; font-weight: 800; letter-spacing: -0.8px; line-height: 1.15; color: #F8FAFC; }}
  .badge {{ display: inline-flex; align-items: center; gap: 8px; padding: 8px 14px; border-radius: 999px; background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.10); font-size: 13px; font-weight: 600; color: #CBD5E1; white-space: nowrap; }}
  .dot {{ width: 8px; height: 8px; border-radius: 50%; background: #38BDF8; }}
  .grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 22px; margin: 26px 0; }}
  .card {{ background: rgba(17,24,39,0.74); border: 1px solid rgba(255,255,255,0.08); border-radius: 16px; padding: 26px 30px; display: flex; flex-direction: column; justify-content: space-between; min-height: 186px; position: relative; overflow: hidden; }}
  .card::before {{ content: ""; position: absolute; top: 0; left: 0; width: 4px; height: 100%; }}
  .card.amber::before {{ background: #F59E0B; }}
  .card.cyan::before {{ background: #38BDF8; }}
  .card.emerald::before {{ background: #10B981; }}
  .card.rose::before {{ background: #FB7185; }}
  .card-top {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; }}
  .label {{ font-size: 13px; font-weight: 700; letter-spacing: 1.4px; text-transform: uppercase; color: #94A3B8; }}
  .tag {{ font-size: 12px; font-weight: 600; padding: 4px 10px; border-radius: 6px; }}
  .tag.amber {{ background: rgba(245,158,11,0.14); color: #FBBF24; }}
  .tag.cyan {{ background: rgba(56,189,248,0.14); color: #7DD3FC; }}
  .tag.emerald {{ background: rgba(16,185,129,0.14); color: #34D399; }}
  .tag.rose {{ background: rgba(251,113,133,0.14); color: #FDA4AF; }}
  .value {{ font-size: 52px; font-weight: 800; letter-spacing: -1.4px; line-height: 1.05; color: #FFFFFF; margin: 10px 0 8px; font-variant-numeric: tabular-nums; }}
  .sub {{ font-size: 15px; font-weight: 500; color: #CBD5E1; }}
  .footer {{ display: flex; justify-content: space-between; align-items: center; padding-top: 18px; border-top: 1px solid rgba(255,255,255,0.08); gap: 16px; }}
  .takeaway {{ font-size: 15px; color: #CBD5E1; }}
  .handle {{ font-size: 15px; font-weight: 700; color: #64748B; white-space: nowrap; }}
</style>
</head>
<body>
  <div class="canvas">
    <div class="header">
      <div>
        <div class="eyebrow">{html.escape(eyebrow)}</div>
        <h1 class="title">{html.escape(headline)}</h1>
      </div>
      <div class="badge"><span class="dot"></span><span>{html.escape(badge)}</span></div>
    </div>
    <div class="grid">
{cards_html}
    </div>
    <div class="footer">
      <div class="takeaway"><strong>Desk Note:</strong> {html.escape(desk_note)}</div>
      <div class="handle">{html.escape(handle)}</div>
    </div>
  </div>
</body>
</html>
"""

    html_path = x_dir / "x_card.html"
    png_path = x_dir / "x_card.png"
    html_path.write_text(page_html, encoding="utf-8")
    render_html_to_png(html_path, png_path, width=1200, height=675, scale=2)
    return {
        "ok": True,
        "html_path": str(html_path),
        "png_path": str(png_path),
        "card_url": "/media/x/x_card.png",
    }


XHS_THEMES: dict[str, dict[str, str]] = {
    "life_comic": {
        "bg": "#FAF7F0",
        "card_bg": "#FFFFFF",
        "fg": "#1F1D1A",
        "muted": "#6E685F",
        "accent": "#E07A5F",
        "font": '"PingFang SC", "Hiragino Sans GB", -apple-system, sans-serif',
        "tag": "日常切片 · 漫画风",
    },
    "community_chat": {
        "bg": "#F9F6EE",
        "card_bg": "#FFFDF8",
        "fg": "#1A1917",
        "muted": "#6C675E",
        "accent": "#2563EB",
        "font": '"PingFang SC", "Hiragino Sans GB", -apple-system, sans-serif',
        "tag": "广场茶话会",
    },
    "honest_review": {
        "bg": "#F5F7FA",
        "card_bg": "#FFFFFF",
        "fg": "#111827",
        "muted": "#64748B",
        "accent": "#059669",
        "font": '"PingFang SC", -apple-system, sans-serif',
        "tag": "真实踩坑实测",
    },
    "opinion_note": {
        "bg": "#F6F3EC",
        "card_bg": "#FAF8F2",
        "fg": "#24211D",
        "muted": "#756E64",
        "accent": "#9A3412",
        "font": '"Songti SC", "STSong", Georgia, serif',
        "tag": "生活碎碎念",
    },
    "light_infographic": {
        "bg": "#F7F8FA",
        "card_bg": "#FFFFFF",
        "fg": "#111827",
        "muted": "#4B5563",
        "accent": "#2563EB",
        "font": '"PingFang SC", -apple-system, sans-serif',
        "tag": "下班后生活清单",
    },
}


def _build_xhs_slide_html(
    theme: dict[str, str],
    *,
    is_cover: bool,
    title: str,
    text: str,
    index: int,
    total: int,
    footer_tag: str,
) -> str:
    safe_title = html.escape(title)
    paragraphs = [p.strip() for p in text.splitlines() if p.strip()]
    body_blocks = "\n".join(
        f'<div class="para-card"><p>{html.escape(p)}</p></div>' for p in (paragraphs or [title])
    )
    if is_cover:
        main_section = f"""
      <div class="cover-main">
        <div class="pill">{html.escape(theme['tag'])}</div>
        <h1 class="cover-title">{safe_title}</h1>
        <p class="cover-sub">{html.escape(paragraphs[0] if paragraphs else '')}</p>
      </div>"""
    else:
        main_section = f"""
      <div class="slide-main">
        <div class="slide-top">
          <span class="pill">{html.escape(theme['tag'])}</span>
          <span class="page-num">{index:02d} / {total:02d}</span>
        </div>
        <h2 class="slide-title">{safe_title}</h2>
        <div class="para-stack">{body_blocks}</div>
      </div>"""

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=900, initial-scale=1.0" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 900px; height: 1200px; overflow: hidden;
    background: {theme['bg']}; color: {theme['fg']};
    font-family: {theme['font']}; -webkit-font-smoothing: antialiased;
  }}
  .wrap {{
    width: 900px; height: 1200px; padding: 72px 68px 56px;
    display: flex; flex-direction: column; justify-content: space-between;
    border: 14px solid {theme['bg']};
  }}
  .pill {{
    display: inline-block; padding: 10px 22px; border-radius: 999px;
    background: {theme['card_bg']}; border: 2px solid {theme['accent']};
    color: {theme['accent']}; font-size: 22px; font-weight: 700; letter-spacing: 1px;
  }}
  .cover-main {{ margin-top: 90px; display: flex; flex-direction: column; align-items: flex-start; gap: 38px; }}
  .cover-title {{ font-size: 74px; font-weight: 800; line-height: 1.22; letter-spacing: -1px; color: {theme['fg']}; }}
  .cover-sub {{ font-size: 32px; line-height: 1.6; color: {theme['muted']}; max-width: 720px; }}
  .slide-main {{ display: flex; flex-direction: column; gap: 32px; }}
  .slide-top {{ display: flex; justify-content: space-between; align-items: center; }}
  .page-num {{ font-size: 24px; font-weight: 700; color: {theme['muted']}; font-family: ui-monospace, monospace; }}
  .slide-title {{ font-size: 46px; font-weight: 800; line-height: 1.3; }}
  .para-stack {{ display: flex; flex-direction: column; gap: 22px; }}
  .para-card {{
    background: {theme['card_bg']}; border: 2px solid rgba(0,0,0,0.08);
    border-left: 8px solid {theme['accent']}; border-radius: 20px;
    padding: 30px 34px; font-size: 31px; line-height: 1.65;
  }}
  .footer {{
    display: flex; justify-content: space-between; align-items: center;
    padding-top: 26px; border-top: 2px solid rgba(0,0,0,0.08);
    font-size: 24px; color: {theme['muted']}; font-weight: 600;
  }}
</style>
</head>
<body>
  <div class="wrap">
    {main_section}
    <div class="footer">
      <span>{"左滑看具体内容 →" if is_cover else "真实生活实测 · 拒绝套话"}</span>
      <span>{html.escape(footer_tag)}</span>
    </div>
  </div>
</body>
</html>
"""


def render_xhs_cards(draft_data: dict[str, Any]) -> dict[str, Any]:
    """Render 1-4 Xiaohongshu 900x1200@2x PNG slides into runtime/xiaohongshu/."""
    xhs_dir = RUNTIME_DIR / "xiaohongshu"
    xhs_dir.mkdir(parents=True, exist_ok=True)

    fmt = str(draft_data.get("format_id") or "life_comic")
    theme = XHS_THEMES.get(fmt, XHS_THEMES["life_comic"])
    title = str(draft_data.get("title") or "AI 日常小切片").strip()
    body = str(draft_data.get("body") or "").strip()
    footer_tag = str(draft_data.get("footer_tag") or "AI日常笔记")

    raw_slides = draft_data.get("slides") or []
    slides = [str(s).strip() for s in raw_slides if str(s).strip()]
    if not slides:
        slides = [body[:60] if body else "普通人的真实 AI 体验", body or title]
    slides = slides[:4]

    total = len(slides)
    card_urls: list[str] = []
    combined_parts: list[str] = []

    for idx, slide_text in enumerate(slides, 1):
        slide_title = title if idx == 1 else f"Part {idx - 1} · 真实切片"
        s_html = _build_xhs_slide_html(
            theme,
            is_cover=(idx == 1),
            title=slide_title,
            text=slide_text,
            index=idx,
            total=total,
            footer_tag=footer_tag,
        )
        combined_parts.append(s_html)
        tmp_html = xhs_dir / f"_render_slide_{idx}.html"
        out_png = xhs_dir / f"card_{idx}.png"
        tmp_html.write_text(s_html, encoding="utf-8")
        try:
            render_html_to_png(tmp_html, out_png, width=900, height=1200, scale=2)
        finally:
            tmp_html.unlink(missing_ok=True)
        card_urls.append(f"/media/xiaohongshu/card_{idx}.png")

    for old_png in xhs_dir.glob("card_*.png"):
        stem_num = old_png.stem.replace("card_", "")
        if stem_num.isdigit() and int(stem_num) > total:
            old_png.unlink(missing_ok=True)

    (xhs_dir / "cards.html").write_text(combined_parts[0], encoding="utf-8")
    return {"ok": True, "count": total, "format_id": fmt, "card_urls": card_urls}
