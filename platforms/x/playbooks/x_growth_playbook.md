# X (Twitter) Zero-Risk Blue-V Growth Playbook

> Mode: **Read-Only Radar + Draft Mode** (`10:00` & `22:00` local time)
> Target Persona: Pure-English Macro / Crypto / AI Valuation commentary (`@your_handle`).

---

## 1. Hard Safety Guardrails

1. **Zero-Write Automation Policy**: Never invoke write actions (`tweetButton`, replies, quote-tweets, likes, follows, bookmarks) from automated browser scripts. All mutations are reviewed and posted manually by the operator.
2. **Circuit Breaker (`/account/access` & CAPTCHA)**: If X redirects to `/account/access`, login walls, Cloudflare checks, rate limits, or CAPTCHAs, **stop immediately** without retrying or bypassing, close the session cleanly, and notify the operator to unlock manually.
3. **Graph Isolation**: Keep personal browsing/Chinese-language engagement on a separate manual-only account so the main Blue-V account stays strictly anchored in English Macro / Crypto / AI feeds.

---

## 2. Voice & Anti-Deboost Rules

- **100% Pure English**: Never mix non-English text into posts or replies.
- **No Slop / Spam Triggers**: Zero hashtags (`#Crypto`, `#BTC`, `#AI`), zero external URLs in main posts, zero AI clichés (`delve`, `tapestry`, `landscape`, `moreover`, `game-changer`, `buckle up`).
- **Voice**: Concise Hong Kong / Wall-Street trading-desk peer tone — sharp numbers, dry wit, or contrarian balance-sheet pushback.
- **Banned Mega-Bot Reply Traps**: Avoid mega news bots (`@WatcherGuru`, `@unusual_whales`, `@zerohedge`, `@DeItaone`, `@KobeissiLetter`) where automated reply swarms trigger Reply Deboost.
- **Mid-Tier Human Targeting**: Target opinionated real-human peers (`~3K–80K` followers, `3–45` replies, age `<= 6h`) so replies earn 1-on-1 conversations (`150x` Extended Conversation weighting).

---

## 3. Twice-Daily Execution Flow

1. **Safety & Health Check**: Open `x.com/home` read-only via `ego-browser` using the configured browser profile. Abort immediately on `/account/access` or CAPTCHA.
2. **Mentions Radar**: Check `x.com/notifications/mentions` and draft witty English responses for unread genuine human comments.
3. **Analytics Tracking**: Read profile and `/with_replies` metrics (followers, pinned views, recent post views, reply-view recovery trend) and append to `runtime/x/x_analytics_history.json`. Run `from:<handle>` search visibility check once daily.
4. **Peer Radar**: Scout `1–2` conversation-worthy mid-tier English posts not already present in `runtime/x/replied_log.json`.
5. **Local Draft Packaging**:
   - **10:00 Run**: Render a dark-mode data card (`platforms/x/templates/x_card.html` -> `runtime/x/x_card.png`, `1200x675@2x`) + 1 crisp morning desk take.
   - **22:00 Run**: Draft 1 bookmark-worthy spoken-style breakdown (`120–240` words) OR 1 sharp Quote Tweet draft.
   - Save copy-pasteable main post + `2` peer reply drafts to `runtime/x/daily_drafts.md` (manual posting should space replies `60–90s` apart).
