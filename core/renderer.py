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


X_THEMES: dict[str, dict[str, Any]] = {
    "terminal_dark": {
        "label": "华尔街暗黑终端",
        "bg": "#0B0F17",
        "canvas_bg": (
            "radial-gradient(900px 420px at 88% -10%, rgba(56,189,248,0.12), transparent 60%), "
            "radial-gradient(700px 360px at 10% 110%, rgba(245,158,11,0.09), transparent 60%), #0B0F17"
        ),
        "fg": "#F8FAFC",
        "card_bg": "rgba(17,24,39,0.74)",
        "card_border": "rgba(255,255,255,0.08)",
        "muted": "#94A3B8",
        "sub_fg": "#CBD5E1",
        "accent": "#38BDF8",
        "badge_bg": "rgba(255,255,255,0.04)",
        "badge_fg": "#CBD5E1",
        "value_fg": "#FFFFFF",
        "footer_border": "rgba(255,255,255,0.08)",
        "tag_fg": {"cyan": "#7DD3FC", "amber": "#FBBF24", "emerald": "#34D399", "rose": "#FDA4AF"},
        "tag_bg": {"cyan": "rgba(56,189,248,0.14)", "amber": "rgba(245,158,11,0.14)", "emerald": "rgba(16,185,129,0.14)", "rose": "rgba(251,113,133,0.14)"},
    },
    "editorial_paper": {
        "label": "财经报刊编辑风",
        "bg": "#FAF6EE",
        "canvas_bg": "#FAF6EE",
        "fg": "#111827",
        "card_bg": "#FFFFFF",
        "card_border": "#111827",
        "muted": "#4B5563",
        "sub_fg": "#374151",
        "accent": "#DC2626",
        "badge_bg": "#FEE2E2",
        "badge_fg": "#991B1B",
        "value_fg": "#0F172A",
        "footer_border": "#D1D5DB",
        "tag_fg": {"cyan": "#1D4ED8", "amber": "#B45309", "emerald": "#047857", "rose": "#BE123C"},
        "tag_bg": {"cyan": "#DBEAFE", "amber": "#FEF3C7", "emerald": "#D1FAE5", "rose": "#FFE4E6"},
    },
    "clean_saas": {
        "label": "极简白底 SaaS",
        "bg": "#FFFFFF",
        "canvas_bg": (
            "radial-gradient(900px 420px at 90% 0%, rgba(79,70,229,0.08), transparent 60%), #FFFFFF"
        ),
        "fg": "#0F172A",
        "card_bg": "#F8FAFC",
        "card_border": "#E2E8F0",
        "muted": "#64748B",
        "sub_fg": "#334155",
        "accent": "#4F46E5",
        "badge_bg": "#EEF2FF",
        "badge_fg": "#4338CA",
        "value_fg": "#0F172A",
        "footer_border": "#E2E8F0",
        "tag_fg": {"cyan": "#0369A1", "amber": "#B45309", "emerald": "#047857", "rose": "#BE123C"},
        "tag_bg": {"cyan": "#E0F2FE", "amber": "#FEF3C7", "emerald": "#D1FAE5", "rose": "#FFE4E6"},
    },
}


def build_x_card_html(
    draft_data: dict[str, Any],
    *,
    handle_override: str | None = None,
) -> tuple[str, str]:
    """Build 1200x675 X card HTML without touching disk (for live preview & PNG render)."""
    style_id = str(draft_data.get("card_style") or "terminal_dark").strip()
    if style_id not in X_THEMES:
        style_id = "terminal_dark"
    theme = X_THEMES[style_id]

    today_str = datetime.now().strftime("%b %-d, %Y").upper()
    eyebrow = str(draft_data.get("eyebrow") or f"MACRO & AI DESK · {today_str}")
    headline = str(draft_data.get("card_headline") or "Liquidity vs. Narrative")
    badge = str(draft_data.get("badge") or "Market Pulse · Live Tape")
    desk_note = str(draft_data.get("desk_note") or draft_data.get("cn_note") or "Balance sheets beat hype every cycle.")
    handle = handle_override if handle_override is not None else str(draft_data.get("handle") or _read_local_handle("x", "@your_handle"))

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
    background: {theme['bg']}; color: {theme['fg']};
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Inter", sans-serif;
    -webkit-font-smoothing: antialiased;
  }}
  .canvas {{
    width: 1200px; height: 675px; padding: 46px 54px 40px;
    display: flex; flex-direction: column; justify-content: space-between;
    background: {theme['canvas_bg']};
    border: 1px solid {theme['card_border']};
  }}
  .header {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 20px; }}
  .eyebrow {{ font-size: 13px; font-weight: 700; letter-spacing: 2.2px; text-transform: uppercase; color: {theme['accent']}; margin-bottom: 10px; }}
  .title {{ font-size: 38px; font-weight: 800; letter-spacing: -0.8px; line-height: 1.15; color: {theme['fg']}; }}
  .badge {{ display: inline-flex; align-items: center; gap: 8px; padding: 8px 14px; border-radius: 999px; background: {theme['badge_bg']}; border: 1px solid {theme['card_border']}; font-size: 13px; font-weight: 600; color: {theme['badge_fg']}; white-space: nowrap; }}
  .dot {{ width: 8px; height: 8px; border-radius: 50%; background: {theme['accent']}; }}
  .grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 22px; margin: 26px 0; }}
  .card {{ background: {theme['card_bg']}; border: 1.5px solid {theme['card_border']}; border-radius: 16px; padding: 26px 30px; display: flex; flex-direction: column; justify-content: space-between; min-height: 186px; position: relative; overflow: hidden; }}
  .card::before {{ content: ""; position: absolute; top: 0; left: 0; width: 4px; height: 100%; }}
  .card.amber::before {{ background: #F59E0B; }}
  .card.cyan::before {{ background: #38BDF8; }}
  .card.emerald::before {{ background: #10B981; }}
  .card.rose::before {{ background: #FB7185; }}
  .card-top {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; }}
  .label {{ font-size: 13px; font-weight: 700; letter-spacing: 1.4px; text-transform: uppercase; color: {theme['muted']}; }}
  .tag {{ font-size: 12px; font-weight: 600; padding: 4px 10px; border-radius: 6px; }}
  .tag.amber {{ background: {theme['tag_bg']['amber']}; color: {theme['tag_fg']['amber']}; }}
  .tag.cyan {{ background: {theme['tag_bg']['cyan']}; color: {theme['tag_fg']['cyan']}; }}
  .tag.emerald {{ background: {theme['tag_bg']['emerald']}; color: {theme['tag_fg']['emerald']}; }}
  .tag.rose {{ background: {theme['tag_bg']['rose']}; color: {theme['tag_fg']['rose']}; }}
  .value {{ font-size: 52px; font-weight: 800; letter-spacing: -1.4px; line-height: 1.05; color: {theme['value_fg']}; margin: 10px 0 8px; font-variant-numeric: tabular-nums; }}
  .sub {{ font-size: 15px; font-weight: 500; color: {theme['sub_fg']}; }}
  .footer {{ display: flex; justify-content: space-between; align-items: center; padding-top: 18px; border-top: 1px solid {theme['footer_border']}; gap: 16px; }}
  .takeaway {{ font-size: 15px; color: {theme['sub_fg']}; }}
  .handle {{ font-size: 15px; font-weight: 700; color: {theme['muted']}; white-space: nowrap; }}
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
    return style_id, page_html


def render_x_card(draft_data: dict[str, Any]) -> dict[str, Any]:
    """Render 1200x675@2x card HTML & PNG into runtime/x/ with selectable theme skin."""
    x_dir = RUNTIME_DIR / "x"
    x_dir.mkdir(parents=True, exist_ok=True)
    style_id, page_html = build_x_card_html(draft_data)

    html_path = x_dir / "x_card.html"
    png_path = x_dir / "x_card.png"
    html_path.write_text(page_html, encoding="utf-8")
    render_html_to_png(html_path, png_path, width=1200, height=675, scale=2)
    return {
        "ok": True,
        "card_style": style_id,
        "html_path": str(html_path),
        "png_path": str(png_path),
        "card_url": "/media/x/x_card.png",
    }


XHS_THEMES: dict[str, dict[str, Any]] = {
    "life_comic": {
        "label": "日常漫画风",
        "bg": "#FAF7F0",
        "card_bg": "#FFFFFF",
        "fg": "#1F1D1A",
        "muted": "#6E685F",
        "accent": "#E07A5F",
        "font": '"PingFang SC", "Hiragino Sans GB", -apple-system, sans-serif',
        "tag": "日常切片 · 漫画风",
    },
    "community_chat": {
        "label": "广场茶话会",
        "bg": "#F9F6EE",
        "card_bg": "#FFFDF8",
        "fg": "#1A1917",
        "muted": "#6C675E",
        "accent": "#2563EB",
        "font": '"PingFang SC", "Hiragino Sans GB", -apple-system, sans-serif',
        "tag": "广场茶话会",
    },
    "honest_review": {
        "label": "真实踩坑实测",
        "bg": "#F5F7FA",
        "card_bg": "#FFFFFF",
        "fg": "#111827",
        "muted": "#64748B",
        "accent": "#059669",
        "font": '"PingFang SC", -apple-system, sans-serif',
        "tag": "真实踩坑实测",
    },
    "opinion_note": {
        "label": "生活碎碎念",
        "bg": "#F6F3EC",
        "card_bg": "#FAF8F2",
        "fg": "#24211D",
        "muted": "#756E64",
        "accent": "#9A3412",
        "font": '"Songti SC", "STSong", Georgia, serif',
        "tag": "生活碎碎念",
    },
    "light_infographic": {
        "label": "轻量化清单",
        "bg": "#F7F8FA",
        "card_bg": "#FFFFFF",
        "fg": "#111827",
        "muted": "#4B5563",
        "accent": "#2563EB",
        "font": '"PingFang SC", -apple-system, sans-serif',
        "tag": "下班后生活清单",
    },
    "vs_compare": {
        "label": "红蓝对比测评",
        "bg": "#FFFFFF",
        "card_bg": "#F8FAFC",
        "fg": "#0F172A",
        "muted": "#475569",
        "accent": "#DC2626",
        "font": '"PingFang SC", -apple-system, sans-serif',
        "tag": "实测对比卡",
    },
    "memo_dark": {
        "label": "深夜备忘录暗黑",
        "is_dark": True,
        "bg": "#12141A",
        "card_bg": "#1C2029",
        "fg": "#F8FAFC",
        "muted": "#94A3B8",
        "accent": "#F59E0B",
        "font": '"PingFang SC", -apple-system, sans-serif',
        "tag": "深夜复盘备忘",
    },
    "magazine_cream": {
        "label": "极简杂志奶油",
        "bg": "#F7F2E9",
        "card_bg": "#FFFDF9",
        "fg": "#1F2937",
        "muted": "#6B7280",
        "accent": "#166534",
        "font": '"Songti SC", "STSong", Georgia, serif',
        "tag": "杂志刊物风",
    },
}


def get_template_catalog() -> dict[str, list[dict[str, str]]]:
    """Return all available visual skins across X, Xiaohongshu, and Douyin."""
    return {
        "x": [
            {
                "id": k,
                "label": v["label"],
                "bg": v["bg"],
                "fg": v["fg"],
                "accent": v["accent"],
            }
            for k, v in X_THEMES.items()
        ],
        "xiaohongshu": [
            {
                "id": k,
                "label": v["label"],
                "bg": v["bg"],
                "fg": v["fg"],
                "accent": v["accent"],
                "tag": v["tag"],
            }
            for k, v in XHS_THEMES.items()
        ],
        "douyin": [
            {"id": "dark", "label": "科技暗黑风", "bg": "#060913", "fg": "#F8FAFC", "accent": "#38BDF8"},
            {"id": "editorial", "label": "报刊编辑风", "bg": "#FAF6EE", "fg": "#111827", "accent": "#DC2626"},
        ],
    }


def _build_xhs_slide_html(
    theme: dict[str, Any],
    *,
    is_cover: bool,
    title: str,
    text: str,
    index: int,
    total: int,
    footer_tag: str,
) -> str:
    border_col = "rgba(255,255,255,0.12)" if theme.get("is_dark") else "rgba(0,0,0,0.08)"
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
    background: {theme['card_bg']}; border: 2px solid {border_col};
    border-left: 8px solid {theme['accent']}; border-radius: 20px;
    padding: 30px 34px; font-size: 31px; line-height: 1.65;
  }}
  .footer {{
    display: flex; justify-content: space-between; align-items: center;
    padding-top: 26px; border-top: 2px solid {border_col};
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


def build_xhs_slides_html(
    draft_data: dict[str, Any],
    *,
    footer_tag_override: str | None = None,
) -> tuple[str, list[str]]:
    """Build 1-4 Xiaohongshu 900x1200 slide HTML documents without touching disk."""
    fmt = str(draft_data.get("format_id") or "life_comic").strip()
    if fmt not in XHS_THEMES:
        fmt = "life_comic"
    theme = XHS_THEMES[fmt]
    title = str(draft_data.get("title") or "AI 日常小切片").strip()
    body = str(draft_data.get("body") or "").strip()
    if footer_tag_override is not None:
        footer_tag = footer_tag_override
    elif str(draft_data.get("footer_tag") or "").strip():
        footer_tag = str(draft_data["footer_tag"]).strip()
    else:
        local_name = _read_local_handle("xiaohongshu", "").strip()
        footer_tag = local_name if (local_name and not local_name.startswith("<")) else "生活实测笔记"

    raw_slides = draft_data.get("slides") or []
    slides = [str(s).strip() for s in raw_slides if str(s).strip()]
    if not slides:
        slides = [body[:60] if body else "普通人的真实 AI 体验", body or title]
    slides = slides[:4]

    total = len(slides)
    html_list: list[str] = []
    for idx, slide_text in enumerate(slides, 1):
        slide_title = title if idx == 1 else f"Part {idx - 1} · 真实切片"
        html_list.append(
            _build_xhs_slide_html(
                theme,
                is_cover=(idx == 1),
                title=slide_title,
                text=slide_text,
                index=idx,
                total=total,
                footer_tag=footer_tag,
            )
        )
    return fmt, html_list


def render_xhs_cards(draft_data: dict[str, Any]) -> dict[str, Any]:
    """Render 1-4 Xiaohongshu 900x1200@2x PNG slides into runtime/xiaohongshu/."""
    xhs_dir = RUNTIME_DIR / "xiaohongshu"
    xhs_dir.mkdir(parents=True, exist_ok=True)

    fmt, html_list = build_xhs_slides_html(draft_data)
    total = len(html_list)
    card_urls: list[str] = []

    for idx, s_html in enumerate(html_list, 1):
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

    (xhs_dir / "cards.html").write_text(html_list[0], encoding="utf-8")
    return {"ok": True, "count": total, "format_id": fmt, "card_urls": card_urls}
