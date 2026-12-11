#!/usr/bin/env python3
"""Offline pre-flight compliance, anti-jargon, and cooldown guardrails."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from core import state_db

REPO_ROOT = Path(__file__).resolve().parent.parent


def load_policy(platform: str) -> dict[str, Any]:
    policy_path = REPO_ROOT / "platforms" / platform / "policy.json"
    if not policy_path.exists():
        raise FileNotFoundError(f"Missing policy file: {policy_path}")
    return json.loads(policy_path.read_text(encoding="utf-8"))


def _match_term(text: str, term: str) -> bool:
    if re.fullmatch(r"[A-Za-z0-9_.\-]+", term):
        return re.search(rf"(?<![A-Za-z0-9_]){re.escape(term)}(?![A-Za-z0-9_])", text, re.IGNORECASE) is not None
    return term.lower() in text.lower()


def _flatten_douyin_episode(ep: dict[str, Any]) -> tuple[str, str]:
    chunks: list[str] = []
    publish = ep.get("publish") if isinstance(ep.get("publish"), dict) else {}
    title = str(publish.get("title") or "")
    if title:
        chunks.append(title)

    cover = ep.get("cover") if isinstance(ep.get("cover"), dict) else {}
    for val in cover.values():
        if isinstance(val, str):
            chunks.append(val)
        elif isinstance(val, dict):
            chunks.extend(str(v) for v in val.values() if isinstance(v, str))

    for beat in ep.get("beats") or []:
        if not isinstance(beat, dict):
            continue
        for key in ("headline", "narration", "subtitle", "hook_tag", "cta_title", "result_banner"):
            val = beat.get(key)
            if isinstance(val, str) and val:
                chunks.append(val)
    return title, "\n".join(chunks)


def check_content(
    *,
    platform: str,
    title: str = "",
    body: str = "",
    format_id: str = "",
    target_handle: str = "",
    target_url: str = "",
    is_reply: bool = False,
    episode_data: dict[str, Any] | None = None,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Validate draft copy, metadata, or Douyin episode JSON against platform policy."""
    policy = load_policy(platform)
    errors: list[str] = []
    warnings: list[str] = []

    effective_title = title
    combined = f"{title}\n{body}".strip()

    if platform == "douyin" and episode_data:
        ep_title, ep_text = _flatten_douyin_episode(episode_data)
        if not effective_title and ep_title:
            effective_title = ep_title
        combined = f"{combined}\n{ep_text}".strip()

    if platform == "x":
        if policy.get("disallow_non_ascii_cjk") and re.search(r"[\u4e00-\u9fff]", combined):
            errors.append("X draft contains Chinese/CJK characters (pure English required).")

        if policy.get("disallow_hashtags"):
            tags = re.findall(r"#[A-Za-z0-9_]+", combined)
            if tags:
                errors.append(f"X draft contains hashtags ({', '.join(tags)}); hashtags are disallowed.")

        if policy.get("disallow_urls_in_main") and not is_reply:
            if re.search(r"https?://\S+", combined):
                errors.append("X main post contains an external URL (disallowed in main posts).")

        for phrase in policy.get("banned_phrases") or []:
            if phrase.lower() in combined.lower():
                errors.append(f"Banned cliché phrase detected: '{phrase}'.")

        clean_handle = target_handle.lstrip("@").strip().lower()
        banned_accounts = {a.lstrip("@").lower() for a in policy.get("banned_reply_accounts") or []}
        if clean_handle and clean_handle in banned_accounts:
            errors.append(f"Target @{clean_handle} is on the banned mega-bot news list.")

        if target_url and state_db.is_reply_duplicate("x", target_url, db_path=db_path):
            errors.append(f"Target URL already logged in reply_dedupe: {target_url}")

    elif platform == "xiaohongshu":
        max_title = int(policy.get("max_title_chars") or 20)
        if effective_title and len(effective_title) > max_title:
            errors.append(f"Title length {len(effective_title)} exceeds {max_title} chars.")

        for term in policy.get("banned_jargon") or []:
            if _match_term(combined, term):
                errors.append(f"Banned hardcore dev jargon detected: '{term}'.")

        for phrase in policy.get("banned_phrases") or []:
            if phrase.lower() in combined.lower():
                errors.append(f"Banned AI cliché detected: '{phrase}'.")

        for term in policy.get("banned_compliance_terms") or []:
            if _match_term(combined, term):
                errors.append(f"Domestic compliance term detected: '{term}'.")

        max_excl = int(policy.get("max_exclamations") or 1)
        excl_count = combined.count("!") + combined.count("！")
        if excl_count > max_excl:
            errors.append(f"Exclamation count {excl_count} exceeds max {max_excl}.")

        check_db = Path(db_path) if db_path else state_db.DEFAULT_DB_PATH
        if check_db.exists():
            attr = state_db.get_attribution("xiaohongshu", db_path=check_db)
            cd = attr.get("active_cooldowns", {}).get("xiaohongshu", {})
            last_2 = cd.get("last_2_formats") or []
            if format_id and format_id in last_2:
                errors.append(f"Format '{format_id}' violates 2-post cooldown (recent: {last_2}).")
            if format_id in ("infographic", "light_infographic") and cd.get("light_infographic_blocked"):
                errors.append(f"Format '{format_id}' is blocked by the 1-in-5 infographic cap.")
            if effective_title and re.search(r"把.+?(发给|丢给)ai", effective_title, re.IGNORECASE) and cd.get("ba_pattern_used_last_7d"):
                warnings.append("Title uses '把XX发给/丢给ai' syntax within the 7-day cooldown window.")

    elif platform == "douyin":
        for phrase in policy.get("banned_phrases") or []:
            if phrase.lower() in combined.lower():
                errors.append(f"Banned Douyin throttling/promo term detected: '{phrase}'.")

        if effective_title:
            missing_tags = [t for t in policy.get("required_hashtags") or [] if t not in effective_title]
            if missing_tags:
                warnings.append(f"Title missing official hashtags: {', '.join(missing_tags)}")

        if episode_data and isinstance(episode_data.get("beats"), list):
            beat_count = len(episode_data["beats"])
            if beat_count < 5 or beat_count > 9:
                warnings.append(f"Beat count {beat_count} outside recommended 5-9 scenes.")

    else:
        errors.append(f"Unsupported platform: {platform}")

    return {
        "passed": len(errors) == 0,
        "platform": platform,
        "errors": errors,
        "warnings": warnings,
    }


def _strip_phrase(text: str, phrase: str) -> tuple[str, bool]:
    if re.fullmatch(r"[A-Za-z0-9_.\-]+", phrase):
        pat = re.compile(rf"(?<![A-Za-z0-9_]){re.escape(phrase)}(?![A-Za-z0-9_])", re.IGNORECASE)
    else:
        pat = re.compile(re.escape(phrase), re.IGNORECASE)
    new_text, count = pat.subn("", text)
    return new_text, count > 0


def auto_fix_content(
    *,
    platform: str,
    title: str = "",
    body: str = "",
    format_id: str = "",
    target_handle: str = "",
    target_url: str = "",
    is_reply: bool = False,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Deterministically clean common banned phrases, jargon, hashtags, and extra exclamations."""
    plat = (platform or "").strip().lower()
    policy = load_policy(plat)
    new_title = title
    new_body = body
    changes: list[str] = []

    if plat == "x":
        stripped_tags_t = re.sub(r"(?<!\w)#[A-Za-z0-9_]+", "", new_title)
        stripped_tags_b = re.sub(r"(?<!\w)#[A-Za-z0-9_]+", "", new_body)
        if stripped_tags_t != new_title or stripped_tags_b != new_body:
            new_title, new_body = stripped_tags_t, stripped_tags_b
            changes.append("Removed disallowed #hashtags from X post")
        if not is_reply:
            stripped_urls_t = re.sub(r"https?://\S+", "", new_title)
            stripped_urls_b = re.sub(r"https?://\S+", "", new_body)
            if stripped_urls_t != new_title or stripped_urls_b != new_body:
                new_title, new_body = stripped_urls_t, stripped_urls_b
                changes.append("Removed external URLs from original X post")
        for phrase in policy.get("banned_phrases") or []:
            new_title, hit_t = _strip_phrase(new_title, phrase)
            new_body, hit_b = _strip_phrase(new_body, phrase)
            if hit_t or hit_b:
                changes.append(f"Removed cliché '{phrase}'")

    elif plat == "xiaohongshu":
        for term in list(policy.get("banned_jargon") or []) + list(policy.get("banned_compliance_terms") or []) + list(policy.get("banned_phrases") or []):
            new_title, hit_t = _strip_phrase(new_title, term)
            new_body, hit_b = _strip_phrase(new_body, term)
            if hit_t or hit_b:
                changes.append(f"Stripped '{term}'")

        max_excl = int(policy.get("max_exclamations") or 1)
        combined = f"{new_title}\n{new_body}"
        total_excl = combined.count("!") + combined.count("！")
        if total_excl > max_excl:
            seen = 0
            def _cap_excl(text_val: str) -> str:
                nonlocal seen
                out_chars = []
                for ch in text_val:
                    if ch in ("!", "！"):
                        seen += 1
                        out_chars.append(ch if seen <= max_excl else "。")
                    else:
                        out_chars.append(ch)
                return "".join(out_chars)
            new_title = _cap_excl(new_title)
            new_body = _cap_excl(new_body)
            changes.append(f"Capped exclamation marks at {max_excl}")

        max_title = int(policy.get("max_title_chars") or 20)
        new_title = re.sub(r"\s{2,}", " ", new_title).strip()
        if len(new_title) > max_title:
            new_title = new_title[:max_title].rstrip()
            changes.append(f"Trimmed title to <= {max_title} chars")

    elif plat == "douyin":
        for phrase in policy.get("banned_phrases") or []:
            new_title, hit_t = _strip_phrase(new_title, phrase)
            new_body, hit_b = _strip_phrase(new_body, phrase)
            if hit_t or hit_b:
                changes.append(f"Removed Douyin throttled phrase '{phrase}'")
        req_tags = policy.get("required_hashtags") or []
        missing = [t for t in req_tags if t not in new_title]
        if missing:
            new_title = f"{new_title.strip()} {' '.join(missing)}".strip()
            changes.append(f"Appended required hashtags: {' '.join(missing)}")

    new_title = re.sub(r"[ \t]{2,}", " ", new_title).strip()
    new_body = re.sub(r"[ \t]{2,}", " ", new_body).strip()
    post_check = check_content(
        platform=plat,
        title=new_title,
        body=new_body,
        format_id=format_id,
        target_handle=target_handle,
        target_url=target_url,
        is_reply=is_reply,
        db_path=db_path,
    )
    return {
        "platform": plat,
        "title": new_title,
        "body": new_body,
        "changes": changes,
        "compliance": post_check,
    }
