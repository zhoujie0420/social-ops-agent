(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  if (root) {
    root.SOADraftRecovery = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  const STORAGE_PREFIX = "soa_draft_recovery:v1:";
  const SCHEMA_VERSION = 1;
  const VALID_PLATFORMS = new Set(["x", "xiaohongshu", "douyin"]);

  function sanitizeSegment(value, fallback) {
    const raw = String(value ?? "").trim();
    return encodeURIComponent(raw || fallback);
  }

  function buildKey(workspace, platform, episode) {
    if (!VALID_PLATFORMS.has(platform)) return null;
    const ep = platform === "douyin" ? String(episode ?? "").trim() : "current";
    if (platform === "douyin" && !ep) return null;
    return `${STORAGE_PREFIX}${sanitizeSegment(workspace, "default")}:${platform}:${sanitizeSegment(ep, "current")}`;
  }

  function normalizeEditorState(platform, data) {
    const d = data && typeof data === "object" ? data : {};
    if (platform === "x") {
      return {
        main_post: String(d.main_post ?? ""),
        card_headline: String(d.card_headline ?? ""),
        card_style: String(d.card_style || "terminal_dark"),
        desk_note: String(d.desk_note ?? ""),
        card_metrics_raw: String(d.card_metrics_raw ?? "[]"),
      };
    }
    if (platform === "xiaohongshu") {
      return {
        format_id: String(d.format_id || "life_comic"),
        title: String(d.title ?? ""),
        body: String(d.body ?? ""),
        hashtags: String(d.hashtags ?? ""),
        slides: String(d.slides ?? ""),
      };
    }
    if (platform === "douyin") {
      const cmp = d.compare && typeof d.compare === "object" ? d.compare : {};
      const beats = Array.isArray(d.beats)
        ? d.beats.map((b) => ({
            layout: String(b?.layout || "cards"),
            headline: String(b?.headline ?? ""),
            narration: String(b?.narration ?? ""),
          }))
        : [];
      return {
        title: String(d.title ?? ""),
        cover_line1: String(d.cover_line1 ?? ""),
        cover_line2: String(d.cover_line2 ?? ""),
        voice: String(d.voice || "zh-CN-XiaoxiaoNeural"),
        rate: String(d.rate || "+28%"),
        theme: String(d.theme || "dark"),
        compare_enabled: Boolean(d.compare_enabled),
        compare: {
          before_label: String(cmp.before_label ?? ""),
          before_value: String(cmp.before_value ?? ""),
          after_label: String(cmp.after_label ?? ""),
          after_value: String(cmp.after_value ?? ""),
        },
        beats,
      };
    }
    return null;
  }

  function serverDraftToEditorState(platform, serverDraft) {
    const src = serverDraft && typeof serverDraft === "object" ? serverDraft : {};
    if (platform === "x") {
      return normalizeEditorState("x", {
        main_post: src.main_post || "",
        card_headline: src.card_headline || "",
        card_style: src.card_style || "terminal_dark",
        desk_note: src.desk_note || src.cn_note || "",
        card_metrics_raw: JSON.stringify(src.card_metrics || [], null, 2),
      });
    }
    if (platform === "xiaohongshu") {
      return normalizeEditorState("xiaohongshu", {
        format_id: src.format_id || "life_comic",
        title: src.title || "",
        body: src.body || "",
        hashtags: Array.isArray(src.hashtags) ? src.hashtags.join(" ") : String(src.hashtags || ""),
        slides: Array.isArray(src.slides) ? src.slides.join("\n") : String(src.slides || ""),
      });
    }
    if (platform === "douyin") {
      const cmp = src.cover && typeof src.cover === "object" ? src.cover.compare : null;
      return normalizeEditorState("douyin", {
        title: src.title || "",
        cover_line1: src.cover?.title_line1 || "",
        cover_line2: src.cover?.title_line2 || "",
        voice: src.voice || "zh-CN-XiaoxiaoNeural",
        rate: src.rate || "+28%",
        theme: src.theme || src.cover?.theme || "dark",
        compare_enabled: Boolean(cmp),
        compare: {
          before_label: cmp?.before_label || "",
          before_value: cmp?.before_value || "",
          after_label: cmp?.after_label || "",
          after_value: cmp?.after_value || "",
        },
        beats: (src.beats || []).map((b) => ({
          layout: b?.layout || "cards",
          headline: b?.headline || "",
          narration: b?.narration || b?.subtitle || "",
        })),
      });
    }
    return null;
  }

  function statesEqual(platform, a, b) {
    const na = normalizeEditorState(platform, a);
    const nb = normalizeEditorState(platform, b);
    if (!na || !nb) return false;
    return JSON.stringify(na) === JSON.stringify(nb);
  }

  function saveSnapshot(storage, { workspace, platform, episode, data, serverState, now }) {
    if (!storage) return { saved: false, reason: "no_storage" };
    const key = buildKey(workspace, platform, episode);
    if (!key) return { saved: false, reason: "invalid_key" };
    const normalized = normalizeEditorState(platform, data);
    if (!normalized) return { saved: false, reason: "invalid_platform" };

    if (serverState && statesEqual(platform, normalized, serverState)) {
      try {
        storage.removeItem(key);
      } catch (_) {}
      return { saved: false, cleared: true, reason: "matches_server", key };
    }

    const record = {
      v: SCHEMA_VERSION,
      workspace: String(workspace || "default"),
      platform,
      episode: platform === "douyin" ? String(episode || "") : "current",
      saved_at: (now instanceof Date ? now : new Date()).toISOString(),
      data: normalized,
    };
    try {
      storage.setItem(key, JSON.stringify(record));
      return { saved: true, key, record };
    } catch (err) {
      return { saved: false, reason: "storage_error", error: err?.message || String(err) };
    }
  }

  function loadSnapshot(storage, { workspace, platform, episode }) {
    if (!storage) return null;
    const key = buildKey(workspace, platform, episode);
    if (!key) return null;
    try {
      const raw = storage.getItem(key);
      if (!raw) return null;
      const parsed = JSON.parse(raw);
      if (!parsed || parsed.v !== SCHEMA_VERSION || parsed.platform !== platform || !parsed.data) {
        storage.removeItem(key);
        return null;
      }
      return {
        key,
        v: parsed.v,
        workspace: parsed.workspace || String(workspace || "default"),
        platform,
        episode: parsed.episode || (platform === "douyin" ? String(episode || "") : "current"),
        saved_at: String(parsed.saved_at || ""),
        data: normalizeEditorState(platform, parsed.data),
      };
    } catch (_) {
      try {
        storage.removeItem(key);
      } catch (__) {}
      return null;
    }
  }

  function getPendingRecovery(storage, { workspace, platform, episode, serverState }) {
    const snap = loadSnapshot(storage, { workspace, platform, episode });
    if (!snap) return null;
    if (serverState && statesEqual(platform, snap.data, serverState)) {
      clearSnapshot(storage, { workspace, platform, episode });
      return null;
    }
    return snap;
  }

  function clearSnapshot(storage, { workspace, platform, episode }) {
    if (!storage) return false;
    const key = buildKey(workspace, platform, episode);
    if (!key) return false;
    try {
      storage.removeItem(key);
      return true;
    } catch (_) {
      return false;
    }
  }

  function purgeWorkspaceSnapshots(storage, workspace) {
    if (!storage) return 0;
    const prefix = `${STORAGE_PREFIX}${sanitizeSegment(workspace, "default")}:`;
    const toRemove = [];
    try {
      for (let i = 0; i < storage.length; i += 1) {
        const k = storage.key(i);
        if (k && k.startsWith(prefix)) toRemove.push(k);
      }
      toRemove.forEach((k) => storage.removeItem(k));
    } catch (_) {}
    return toRemove.length;
  }

  return {
    STORAGE_PREFIX,
    SCHEMA_VERSION,
    buildKey,
    normalizeEditorState,
    serverDraftToEditorState,
    statesEqual,
    saveSnapshot,
    loadSnapshot,
    getPendingRecovery,
    clearSnapshot,
    purgeWorkspaceSnapshots,
  };
});
