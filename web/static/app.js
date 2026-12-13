const state = {
  view: "overview",
  studio: "x",
  attrPlat: "all",
  radarMode: "ai",
  radarQuery: "",
  radarExpanded: false,
  creatorEngine: "brief",
  creatorEngineAutoSet: false,
  overview: null,
  drafts: null,
  hotTopics: null,
  policies: null,
  llmStatus: null,
  notifyStatus: null,
  setupStatus: null,
  workspaces: null,
  workspaceSummary: null,
  studioDirty: { x: false, xiaohongshu: false, douyin: false },
  browserStatus: null,
  publishStatus: null,
  schedulerStatus: null,
  authStatus: null,
  branding: null,
  brandKit: null,
  assets: [],
  pluginsData: null,
  renderQueue: null,
  overseasStatus: null,
  rbacUsers: { auth_enabled: false, users: [] },
  licenseStatus: null,
  auditLogs: [],
  approvals: [],
  templates: null,
  presets: [],
  calendar: null,
  calMonth: new Date().toISOString().slice(0, 7),
  calView: "month",
  calWeekOffset: 0,
  calPlat: "all",
  calSelectedIds: [],
  calShiftPreview: null,
  tasks: [],
  currentTask: null,
  selectedEp: null,
};

const VIEW_TITLES = {
  overview: "总览看板",
  creator: "创作台",
  studio: "视觉审阅工坊",
  browser: "服务器浏览器",
  calendar: "排期与周报",
  settings: "配置与风控",
};

function esc(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function showToast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(window.__toastTimer);
  window.__toastTimer = setTimeout(() => el.classList.add("hidden"), 2800);
}

async function api(url, opts = {}) {
  const res = await fetch(url, opts);
  let data = {};
  try {
    data = await res.json();
  } catch {
    data = {};
  }
  if (!res.ok) {
    throw new Error(data.error || `HTTP ${res.status}`);
  }
  return data;
}

async function copyToClipboard(text) {
  if (navigator.clipboard && window.isSecureContext) {
    await navigator.clipboard.writeText(text);
    return;
  }
  const ta = document.createElement("textarea");
  ta.value = text;
  ta.style.position = "fixed";
  ta.style.opacity = "0";
  document.body.appendChild(ta);
  ta.focus();
  ta.select();
  const ok = document.execCommand("copy");
  ta.remove();
  if (!ok) {
    throw new Error("浏览器不允许自动复制，请手动选择文本");
  }
}

async function refreshNotifyAudit() {
  try {
    const st = await api("/api/notify/status");
    renderNotifyStatus(st);
  } catch (_) {}
}

function showPushOutcomeToast(res) {
  if (res?.skipped_disabled) {
    showToast("⚠️ 推送开关已关闭：请在「配置与风控」中开启 Webhook 通知开关");
    return;
  }
  showToast(res?.results?.some((r) => r.ok) ? "✅ 已推送到飞书/Lark" : "⚠️ 未配置通道或推送失败");
}

// Theme
function initTheme() {
  const saved = localStorage.getItem("soa_theme") || "dark";
  document.documentElement.setAttribute("data-theme", saved);
}
document.getElementById("btn-theme").addEventListener("click", () => {
  const cur = document.documentElement.getAttribute("data-theme") || "dark";
  const next = cur === "dark" ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", next);
  localStorage.setItem("soa_theme", next);
});

function renderBrowserStatus() {
  const status = state.browserStatus || {};
  const badge = document.getElementById("browser-state-badge");
  const note = document.getElementById("browser-state-note");
  const unavailable = document.getElementById("browser-unavailable-note");
  const frameWrap = document.getElementById("browser-frame-wrap");
  const start = document.getElementById("btn-browser-start");
  const stop = document.getElementById("btn-browser-stop");
  if (!badge) return;
  badge.textContent = status.active ? "运行中" : status.available ? "已停止" : "未连接";
  badge.classList.toggle("badge-ok", Boolean(status.active));
  badge.classList.toggle("badge-warn", !status.active);
  start.disabled = !status.available || Boolean(state.setupStatus?.demo_mode);
  stop.classList.toggle("hidden", !status.active);
  frameWrap.classList.toggle("hidden", !status.active);
  if (status.active) {
    note.textContent = `浏览器会话已连接 · 工作区：${status.workspace || "default"}`;
    unavailable.classList.add("hidden");
    const frame = document.getElementById("browser-frame");
    if (frame.src === "about:blank") frame.src = "/browser/?autoconnect=1&resize=scale";
  } else {
    note.textContent = "按需启动隔离的 Chromium 会话；浏览器画面由当前服务器提供。";
    const frame = document.getElementById("browser-frame");
    if (frame.src !== "about:blank") frame.src = "about:blank";
    if (!status.available) {
      unavailable.textContent = state.setupStatus?.demo_mode
        ? "DEMO 模式已禁用远程浏览器。"
        : "浏览器服务未连接。使用 docker-compose.browser.yml 启动可视化浏览器服务。";
      unavailable.classList.remove("hidden");
    } else unavailable.classList.add("hidden");
  }
}

document.getElementById("btn-browser-start").addEventListener("click", async () => {
  const btn = document.getElementById("btn-browser-start");
  btn.disabled = true;
  btn.textContent = "启动中…";
  try {
    state.browserStatus = await api("/api/browser/start", { method: "POST" });
    renderBrowserStatus();
    showToast("✅ 服务器浏览器已启动；在画面内输入 noVNC 密码即可操作");
  } catch (err) {
    showToast(`浏览器启动失败：${err.message}`);
    state.browserStatus = await api("/api/browser/status").catch(() => ({ available: false }));
    renderBrowserStatus();
  } finally {
    btn.textContent = "🌐 启动浏览器";
  }
});

document.getElementById("btn-browser-refresh").addEventListener("click", async () => {
  state.browserStatus = await api("/api/browser/status").catch(() => ({ available: false, active: false }));
  renderBrowserStatus();
  showToast(state.browserStatus.available ? "已检查服务器浏览器状态" : "未检测到可用的浏览器服务");
});

document.getElementById("btn-browser-stop").addEventListener("click", async () => {
  try {
    state.browserStatus = await api("/api/browser/stop", { method: "POST" });
    const frame = document.getElementById("browser-frame");
    frame.src = "about:blank";
    renderBrowserStatus();
    showToast("⏹ 浏览器会话已结束，工作区登录状态仍保留");
  } catch (err) {
    showToast(`结束浏览器会话失败：${err.message}`);
  }
});

// Navigation
function switchView(view) {
  if (view !== state.view && state.view === "studio" && hasStudioChanges() && !window.confirm("工坊有尚未保存的修改，仍要离开吗？")) return false;
  state.view = view;
  document.getElementById("view-title").textContent = VIEW_TITLES[view] || view;
  document.querySelectorAll(".view-panel").forEach((el) => {
    el.classList.toggle("hidden", el.id !== `view-${view}`);
  });
  document.querySelectorAll("#sidebar-nav .nav-item").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === view);
  });
  return true;
}

document.getElementById("sidebar-nav").addEventListener("click", (e) => {
  const btn = e.target.closest(".nav-item");
  if (btn) switchView(btn.dataset.view);
});

const DRAFT_AUTOSAVE_DEBOUNCE_MS = 600;
const draftAutosaveTimers = { x: null, xiaohongshu: null, douyin: null };
const RECOVERY_BANNER_IDS = {
  x: "x-recovery-banner",
  xiaohongshu: "xhs-recovery-banner",
  douyin: "dy-recovery-banner",
};

function isDemoMode() {
  return Boolean(state.setupStatus?.demo_mode || state.overview?.demo_mode);
}
function activeWorkspaceSlug() {
  return state.workspaces?.active || state.workspaceSummary?.active || "default";
}
function getDraftStorage() {
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}
function draftRecoveryEpisodeKey(platform, epId = null) {
  return platform === "douyin" ? String(epId ?? state.selectedEp ?? "").trim() : "current";
}
function readStudioEditorState(platform) {
  if (!window.SOADraftRecovery) return null;
  if (platform === "x") {
    return window.SOADraftRecovery.normalizeEditorState("x", {
      main_post: document.getElementById("x-edit-main")?.value || "",
      card_headline: document.getElementById("x-edit-headline")?.value || "",
      card_style: document.getElementById("x-edit-style")?.value || "terminal_dark",
      desk_note: document.getElementById("x-edit-note")?.value || "",
      card_metrics_raw: document.getElementById("x-edit-metrics")?.value || "[]",
    });
  }
  if (platform === "xiaohongshu") {
    return window.SOADraftRecovery.normalizeEditorState("xiaohongshu", {
      format_id: document.getElementById("xhs-edit-format")?.value || "life_comic",
      title: document.getElementById("xhs-edit-title")?.value || "",
      body: document.getElementById("xhs-edit-body")?.value || "",
      hashtags: document.getElementById("xhs-edit-tags")?.value || "",
      slides: document.getElementById("xhs-edit-slides")?.value || "",
    });
  }
  if (platform === "douyin") {
    const beats = [...document.querySelectorAll("#dy-beats-list .beat-item")].map((el) => ({
      layout: el.querySelector(".dy-beat-layout")?.value || "cards",
      headline: el.querySelector(".dy-beat-headline")?.value || "",
      narration: el.querySelector(".dy-beat-narration")?.value || "",
    }));
    return window.SOADraftRecovery.normalizeEditorState("douyin", {
      title: document.getElementById("dy-edit-title")?.value || "",
      cover_line1: document.getElementById("dy-edit-cover1")?.value || "",
      cover_line2: document.getElementById("dy-edit-cover2")?.value || "",
      voice: document.getElementById("dy-edit-voice")?.value || "zh-CN-XiaoxiaoNeural",
      rate: document.getElementById("dy-edit-rate")?.value || "+28%",
      theme: document.getElementById("dy-edit-theme")?.value || "dark",
      compare_enabled: Boolean(document.getElementById("dy-compare-enabled")?.checked),
      compare: {
        before_label: document.getElementById("dy-cmp-before-lbl")?.value || "",
        before_value: document.getElementById("dy-cmp-before-val")?.value || "",
        after_label: document.getElementById("dy-cmp-after-lbl")?.value || "",
        after_value: document.getElementById("dy-cmp-after-val")?.value || "",
      },
      beats,
    });
  }
  return null;
}
function getServerStudioState(platform, epId = null) {
  if (!window.SOADraftRecovery || !state.drafts) return null;
  if (platform === "x") {
    return window.SOADraftRecovery.serverDraftToEditorState("x", state.drafts.x?.draft || {});
  }
  if (platform === "xiaohongshu") {
    return window.SOADraftRecovery.serverDraftToEditorState("xiaohongshu", state.drafts.xiaohongshu?.draft || {});
  }
  if (platform === "douyin") {
    const targetEp = epId ?? state.selectedEp;
    const ep = (state.drafts.douyin?.episodes || []).find((e) => e.id === targetEp);
    return ep ? window.SOADraftRecovery.serverDraftToEditorState("douyin", ep) : null;
  }
  return null;
}
function applyStudioEditorState(platform, data) {
  if (!data) return;
  if (platform === "x") {
    document.getElementById("x-edit-main").value = data.main_post || "";
    document.getElementById("x-edit-headline").value = data.card_headline || "";
    document.getElementById("x-edit-style").value = data.card_style || "terminal_dark";
    document.getElementById("x-edit-note").value = data.desk_note || "";
    document.getElementById("x-edit-metrics").value = data.card_metrics_raw || "[]";
    renderSkinSwatches();
    refreshXLivePreview(false).catch(() => {});
  } else if (platform === "xiaohongshu") {
    document.getElementById("xhs-edit-format").value = data.format_id || "life_comic";
    document.getElementById("xhs-edit-title").value = data.title || "";
    document.getElementById("xhs-edit-body").value = data.body || "";
    document.getElementById("xhs-edit-tags").value = data.hashtags || "";
    document.getElementById("xhs-edit-slides").value = data.slides || "";
    updateXhsTitleCounter();
    renderSkinSwatches();
    refreshXhsLivePreview(false).catch(() => {});
  } else if (platform === "douyin") {
    document.getElementById("dy-edit-title").value = data.title || "";
    document.getElementById("dy-edit-cover1").value = data.cover_line1 || "";
    document.getElementById("dy-edit-cover2").value = data.cover_line2 || "";
    document.getElementById("dy-edit-voice").value = data.voice || "zh-CN-XiaoxiaoNeural";
    document.getElementById("dy-edit-rate").value = data.rate || "+28%";
    document.getElementById("dy-edit-theme").value = data.theme || "dark";
    document.getElementById("dy-compare-enabled").checked = Boolean(data.compare_enabled);
    document.getElementById("dy-cmp-before-lbl").value = data.compare?.before_label || "";
    document.getElementById("dy-cmp-before-val").value = data.compare?.before_value || "";
    document.getElementById("dy-cmp-after-lbl").value = data.compare?.after_label || "";
    document.getElementById("dy-cmp-after-val").value = data.compare?.after_value || "";
    toggleCompareFields();
    const beats = Array.isArray(data.beats) ? data.beats : [];
    document.getElementById("dy-beats-list").innerHTML = beats.length
      ? beats.map((b, idx) => renderBeatItemHtml(b, idx)).join("")
      : `<div class="empty-state">无分镜数据</div>`;
    updateDouyinDurationEstimate();
  }
}
function formatRecoveryTime(iso) {
  if (!iso) return "刚刚";
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return String(iso).replace("T", " ").slice(5, 16);
  const mm = String(dt.getMonth() + 1).padStart(2, "0");
  const dd = String(dt.getDate()).padStart(2, "0");
  const hh = String(dt.getHours()).padStart(2, "0");
  const mi = String(dt.getMinutes()).padStart(2, "0");
  return `${mm}-${dd} ${hh}:${mi}`;
}
function hideRecoveryBanner(platform) {
  const el = document.getElementById(RECOVERY_BANNER_IDS[platform]);
  if (el) {
    el.classList.add("hidden");
    el.innerHTML = "";
  }
}
function refreshRecoveryBanner(platform, epId = null) {
  if (!window.SOADraftRecovery || isDemoMode() || state.studioDirty[platform]) {
    hideRecoveryBanner(platform);
    return;
  }
  const episode = draftRecoveryEpisodeKey(platform, epId);
  const serverState = getServerStudioState(platform, epId);
  if (!serverState || (platform === "douyin" && !episode)) {
    hideRecoveryBanner(platform);
    return;
  }
  const snap = window.SOADraftRecovery.getPendingRecovery(getDraftStorage(), {
    workspace: activeWorkspaceSlug(),
    platform,
    episode,
    serverState,
  });
  if (!snap) {
    hideRecoveryBanner(platform);
    return;
  }
  const el = document.getElementById(RECOVERY_BANNER_IDS[platform]);
  if (!el) return;
  const targetLabel = platform === "douyin" ? `（期次 ${esc(episode)}）` : "";
  el.innerHTML = `
    <div class="recovery-banner-text">
      <strong>🛟 检测到未保存的本地草稿${targetLabel}</strong>
      <span class="text-muted">暂存于 ${esc(formatRecoveryTime(snap.saved_at))}，与当前服务端草稿存在差异。</span>
    </div>
    <div class="recovery-banner-actions">
      <button type="button" class="btn btn-primary btn-recovery-restore" data-platform="${esc(platform)}" data-episode="${esc(episode)}">🔄 恢复本地草稿</button>
      <button type="button" class="btn btn-ghost btn-recovery-discard" data-platform="${esc(platform)}" data-episode="${esc(episode)}">🗑 丢弃暂存</button>
    </div>
  `;
  el.classList.remove("hidden");
}
function updateStudioDirtyBadge(autosaved = false) {
  const el = document.getElementById("studio-dirty-state");
  if (!el) return;
  const dirty = hasStudioChanges();
  if (!dirty) {
    el.textContent = "已保存";
    el.classList.remove("badge-warn");
    el.classList.add("badge-info");
    return;
  }
  el.textContent = autosaved ? "有未保存修改 · 已本地暂存" : "有未保存修改";
  el.classList.remove("badge-info");
  el.classList.add("badge-warn");
}
function clearStudioAutosave(platform, epId = null) {
  clearTimeout(draftAutosaveTimers[platform]);
  draftAutosaveTimers[platform] = null;
  if (window.SOADraftRecovery && !isDemoMode()) {
    window.SOADraftRecovery.clearSnapshot(getDraftStorage(), {
      workspace: activeWorkspaceSlug(),
      platform,
      episode: draftRecoveryEpisodeKey(platform, epId),
    });
  }
  hideRecoveryBanner(platform);
}
function flushStudioAutosave(platform) {
  clearTimeout(draftAutosaveTimers[platform]);
  draftAutosaveTimers[platform] = null;
  if (!window.SOADraftRecovery || isDemoMode() || !state.studioDirty[platform]) return;
  const episode = draftRecoveryEpisodeKey(platform);
  if (platform === "douyin" && !episode) return;
  const res = window.SOADraftRecovery.saveSnapshot(getDraftStorage(), {
    workspace: activeWorkspaceSlug(),
    platform,
    episode,
    data: readStudioEditorState(platform),
    serverState: getServerStudioState(platform),
  });
  if (res.cleared) {
    state.studioDirty[platform] = false;
    updateStudioDirtyBadge(false);
  } else if (res.saved) {
    updateStudioDirtyBadge(true);
  }
}
function scheduleStudioAutosave(platform) {
  clearTimeout(draftAutosaveTimers[platform]);
  if (!window.SOADraftRecovery || isDemoMode()) return;
  hideRecoveryBanner(platform);
  draftAutosaveTimers[platform] = setTimeout(() => flushStudioAutosave(platform), DRAFT_AUTOSAVE_DEBOUNCE_MS);
}

function hasStudioChanges() { return Object.values(state.studioDirty).some(Boolean); }
function discardStudioChanges() {
  for (const platform of Object.keys(state.studioDirty)) {
    if (state.studioDirty[platform]) clearStudioAutosave(platform);
    state.studioDirty[platform] = false;
  }
  updateStudioDirtyBadge(false);
}
function markStudioSaved(platform) {
  state.studioDirty[platform] = false;
  clearStudioAutosave(platform);
  updateStudioDirtyBadge(false);
}
function markStudioDirty(platform) {
  state.studioDirty[platform] = true;
  updateStudioDirtyBadge(false);
  scheduleStudioAutosave(platform);
}
function markStudioFieldDirty(target) {
  const pane = target.closest?.(".studio-pane");
  if (!pane || ["x-history-select", "xhs-history-select", "douyin-ep-select"].includes(target.id)) return;
  const platform = pane.id === "studio-x" ? "x" : pane.id === "studio-xiaohongshu" ? "xiaohongshu" : "douyin";
  markStudioDirty(platform);
}
document.addEventListener("input", (event) => markStudioFieldDirty(event.target));
document.addEventListener("change", (event) => markStudioFieldDirty(event.target));
document.addEventListener("click", (event) => {
  if (event.target.closest("#btn-dy-add-beat, .dy-beat-up, .dy-beat-down, .dy-beat-del")) markStudioDirty("douyin");
  const restoreBtn = event.target.closest(".btn-recovery-restore");
  if (restoreBtn) {
    const platform = restoreBtn.dataset.platform;
    const episode = restoreBtn.dataset.episode || "current";
    const snap = window.SOADraftRecovery?.loadSnapshot(getDraftStorage(), {
      workspace: activeWorkspaceSlug(),
      platform,
      episode,
    });
    if (!snap) {
      hideRecoveryBanner(platform);
      return showToast("本地暂存草稿已失效");
    }
    applyStudioEditorState(platform, snap.data);
    hideRecoveryBanner(platform);
    state.studioDirty[platform] = true;
    updateStudioDirtyBadge(true);
    showToast("🔄 已恢复本地暂存草稿，请确认后保存");
    return;
  }
  const discardBtn = event.target.closest(".btn-recovery-discard");
  if (discardBtn) {
    const platform = discardBtn.dataset.platform;
    const episode = discardBtn.dataset.episode || "current";
    clearStudioAutosave(platform, platform === "douyin" ? episode : null);
    showToast("🗑 已丢弃本地暂存草稿");
  }
});
function flushAllPendingAutosaves() {
  for (const platform of Object.keys(state.studioDirty)) {
    if (state.studioDirty[platform]) flushStudioAutosave(platform);
  }
}
window.addEventListener("pagehide", flushAllPendingAutosaves);
window.addEventListener("beforeunload", (event) => {
  flushAllPendingAutosaves();
  if (hasStudioChanges()) { event.preventDefault(); event.returnValue = ""; }
});
document.addEventListener("keydown", (event) => {
  if (!(event.metaKey || event.ctrlKey) || event.key.toLowerCase() !== "s" || state.view !== "studio") return;
  event.preventDefault();
  const id = { x: "btn-x-save", xiaohongshu: "btn-xhs-save", douyin: "btn-dy-save" }[state.studio];
  document.getElementById(id)?.click();
});

// Render Overview
function renderOverview() {
  const d = state.overview;
  if (!d) return;

  const isDemo = Boolean(state.setupStatus?.demo_mode || d.demo_mode);
  document.getElementById("demo-badge").classList.toggle("hidden", !isDemo);
  document.getElementById("live-badge").classList.toggle("hidden", isDemo);

  const profSel = document.getElementById("demo-profile-select");
  if (profSel) {
    const profiles = d.demo_profiles || [];
    const showSel = isDemo && Array.isArray(profiles) && profiles.length > 0;
    profSel.classList.toggle("hidden", !showSel);
    if (showSel) {
      profSel.innerHTML = profiles
        .map((p) => `<option value="${esc(p.id)}">场景：${esc(p.label)}</option>`)
        .join("");
      profSel.value = d.demo_profile || "default";
    }
  }

  const xSnap = d.snapshots.x || {};
  const xhs = d.xhs_latest || {};
  const formats = d.attribution?.formats || [];
  const dyFmt = formats.find((f) => f.platform === "douyin" && f.format_id === "v3_short_video") || formats.find((f) => f.platform === "douyin") || {};

  document.getElementById("kpi-grid").innerHTML = `
    <div class="kpi-card">
      <div class="kpi-label">已追踪内容单元</div>
      <div class="kpi-value">${d.total_items}</div>
      <div class="kpi-sub">X + 小红书 + 抖音统一归因库</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">小红书近 7 天曝光 / CTR</div>
      <div class="kpi-value">${xhs.impressions_7d || 0}</div>
      <div class="kpi-sub">浏览 ${xhs.views_7d || 0} · 封面点击率 ${esc(xhs.cover_ctr_7d || "-")}</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">抖音最高单条播放</div>
      <div class="kpi-value">${dyFmt.max_views || 0}</div>
      <div class="kpi-sub">v3 均播 ${dyFmt.avg_views || 0} · 均藏 ${dyFmt.avg_saves || 0}</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">X 蓝V 账号健康状态</div>
      <div class="kpi-value">${xSnap.followers ?? "-"} 粉</div>
      <div class="kpi-sub">${esc((xSnap.health_status || "Read-Only").slice(0, 46))}</div>
    </div>
  `;

  renderTrendChart();
  renderAttributionChart();

  const cd = d.attribution?.active_cooldowns?.xiaohongshu || {};
  const doc = d.doctor || {};
  document.getElementById("platform-safety-cards").innerHTML = `
    <div class="safety-item">
      <div class="safety-top">
        <span>X (Twitter)</span>
        <span class="badge badge-ok">${esc(d.policies?.x?.write_mode || "readonly_draft")}</span>
      </div>
      <div class="safety-desc">浏览器严格零写入；触发 /account/access 自动熔断并输出手机草稿包。</div>
    </div>
    <div class="safety-item">
      <div class="safety-top">
        <span>小红书 (Xiaohongshu)</span>
        <span class="badge badge-info">${esc(d.policies?.xiaohongshu?.write_mode || "browser_publish")}</span>
      </div>
      <div class="safety-desc">
        近期冷却版式：<code>${esc((cd.last_2_formats || []).join(", ") || "无")}</code> ·
        信息图封禁：<strong>${cd.light_infographic_blocked ? "是 (1/5 上限)" : "否"}</strong>
      </div>
    </div>
    <div class="safety-item">
      <div class="safety-top">
        <span>抖音 (Douyin)</span>
        <span class="badge badge-ok">${esc(d.policies?.douyin?.write_mode || "cli_publish")}</span>
      </div>
      <div class="safety-desc">
        Edge-TTS：${doc.douyin_venv ? "✅" : "❌"} · Remotion：${doc.remotion ? "✅" : "❌"} · ffprobe：${doc.ffprobe ? "✅" : "❌"}
      </div>
    </div>
  `;

  const tbody = document.getElementById("top-items-body");
  const rows = d.top_items || [];
  tbody.innerHTML = rows.length
    ? rows.slice(0, 10).map((r) => `
        <tr>
          <td><span class="badge">${esc(r.platform)}</span></td>
          <td>${esc((r.title || r.external_id || "").slice(0, 46))}</td>
          <td><code>${esc(r.format_id || "-")}</code></td>
          <td><strong>${r.views}</strong></td>
          <td>${r.likes}</td>
          <td>${r.comments}</td>
          <td>${r.saves}</td>
        </tr>
      `).join("")
    : `<tr><td colspan="7" class="text-muted">暂无数据，点击右上角「同步三平台数据」。</td></tr>`;
}

function renderTrendChart() {
  const tr = state.overview?.trend || {};
  const series = tr.series || [];
  const badge = document.getElementById("trend-delta-badge");
  const wrap = document.getElementById("trend-svg-wrap");
  if (!badge || !wrap) return;

  if (tr.delta_pct !== null && tr.delta_pct !== undefined) {
    const sign = tr.delta_pct >= 0 ? "+" : "";
    badge.textContent = `近7天环比 ${sign}${tr.delta_pct}%`;
    badge.className = `badge ${tr.delta_pct >= 0 ? "badge-ok" : "badge-warn"}`;
  } else {
    badge.textContent = `近7天 ${tr.recent_7d_views ?? 0} 浏览`;
    badge.className = "badge badge-info";
  }

  if (!series.length) {
    wrap.innerHTML = `<div class="empty-state">暂无近 14 天互动数据</div>`;
    return;
  }

  const w = 640;
  const h = 112;
  const padX = 10;
  const padY = 12;
  const maxViews = Math.max(1, ...series.map((p) => Number(p.views) || 0));
  const stepX = series.length > 1 ? (w - padX * 2) / (series.length - 1) : 0;

  const pts = series.map((p, idx) => {
    const val = Number(p.views) || 0;
    const x = Math.round((padX + idx * stepX) * 10) / 10;
    const y = Math.round((h - padY - (val / maxViews) * (h - padY * 2)) * 10) / 10;
    return { x, y, ...p };
  });

  const linePoints = pts.map((p) => `${p.x},${p.y}`).join(" ");
  const areaPath = `M ${pts[0].x},${h - padY} L ${pts.map((p) => `${p.x},${p.y}`).join(" L ")} L ${pts[pts.length - 1].x},${h - padY} Z`;
  const circles = pts.map((p) => `
    <circle cx="${p.x}" cy="${p.y}" r="3.2" fill="var(--primary)">
      <title>${esc(p.date)} | 浏览 ${p.views} · 赞 ${p.likes} · 条数 ${p.items}</title>
    </circle>
  `).join("");

  const peakViews = Math.max(...series.map((p) => Number(p.views) || 0));
  const totalViews = series.reduce((acc, p) => acc + (Number(p.views) || 0), 0);
  wrap.innerHTML = `
    <svg class="trend-svg" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" role="img" aria-label="14天互动趋势">
      <defs>
        <linearGradient id="trendGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="var(--primary)" stop-opacity="0.34" />
          <stop offset="100%" stop-color="var(--primary)" stop-opacity="0.02" />
        </linearGradient>
      </defs>
      <path d="${areaPath}" fill="url(#trendGrad)" />
      <polyline fill="none" stroke="var(--primary)" stroke-width="2.2" points="${linePoints}" />
      ${circles}
    </svg>
    <div class="trend-axis">
      <span>${esc(series[0].date)}</span>
      <span>14天累计 ${totalViews} 浏览 · 单日峰值 ${peakViews}</span>
      <span>${esc(series[series.length - 1].date)}</span>
    </div>
  `;
}

function renderAttributionChart() {
  const allFormats = state.overview?.attribution?.formats || [];
  const filtered = state.attrPlat === "all" ? allFormats : allFormats.filter((f) => f.platform === state.attrPlat);
  const maxVal = Math.max(1, ...filtered.map((f) => Number(f.avg_views) || 0));

  document.getElementById("attribution-chart").innerHTML = filtered.length
    ? filtered.map((f) => {
        const pct = Math.max(4, Math.round(((Number(f.avg_views) || 0) / maxVal) * 100));
        return `
          <div class="bar-row">
            <div class="bar-label" title="${esc(f.platform)} / ${esc(f.format_id)}">
              <span class="badge">${esc(f.platform)}</span>
              <strong>${esc(f.format_id)}</strong>
              <span class="text-muted">(n=${f.item_count})</span>
            </div>
            <div class="bar-track"><div class="bar-fill" style="width:${pct}%"></div></div>
            <div class="bar-val">${f.avg_views} <span class="text-muted">/ ${f.max_views}</span></div>
          </div>
        `;
      }).join("")
    : `<div class="empty-state">当前筛选下暂无归因数据</div>`;
}

document.getElementById("attr-filter-pills").addEventListener("click", (e) => {
  const pill = e.target.closest(".pill");
  if (!pill) return;
  state.attrPlat = pill.dataset.plat;
  document.querySelectorAll("#attr-filter-pills .pill").forEach((p) => p.classList.toggle("active", p === pill));
  renderAttributionChart();
});

// Studio & Drafts
document.getElementById("studio-tabs").addEventListener("click", (e) => {
  const tab = e.target.closest(".subtab");
  if (!tab) return;
  if (tab.dataset.studio !== state.studio && state.studioDirty[state.studio] && !window.confirm("当前工坊有未保存修改，仍要切换吗？")) return;
  state.studio = tab.dataset.studio;
  document.querySelectorAll("#studio-tabs .subtab").forEach((t) => t.classList.toggle("active", t === tab));
  document.querySelectorAll(".studio-pane").forEach((p) => p.classList.toggle("hidden", p.id !== `studio-${state.studio}`));
  renderApprovalBar();
});

function mediaSrc(url) {
  if (!url) return "";
  return url.startsWith("data:") ? url : `${url}?t=${Date.now()}`;
}

function renderDrafts() {
  const d = state.drafts;
  if (!d) return;

  // 1. X Studio
  const xd = d.x.draft || {};
  document.getElementById("x-draft-status").textContent = xd.status || "draft";
  if (!state.studioDirty.x) {
    document.getElementById("x-edit-main").value = xd.main_post || "";
    document.getElementById("x-edit-headline").value = xd.card_headline || "";
    document.getElementById("x-edit-style").value = xd.card_style || "terminal_dark";
    document.getElementById("x-edit-note").value = xd.desk_note || xd.cn_note || "";
    document.getElementById("x-edit-metrics").value = JSON.stringify(xd.card_metrics || [], null, 2);
    refreshRecoveryBanner("x");
  }
  renderSkinSwatches();
  renderDraftHistorySelect("x-history-select", d.x.history || []);

  const xImg = document.getElementById("x-card-img");
  const xEmpty = document.getElementById("x-card-empty");
  if (d.x.card_url) {
    xImg.src = mediaSrc(d.x.card_url);
    xImg.classList.remove("hidden");
    xEmpty.classList.add("hidden");
  } else {
    xImg.classList.add("hidden");
    xEmpty.classList.remove("hidden");
  }
  document.getElementById("x-drafts-pre").textContent = d.x.drafts_md || "暂无 daily_drafts.md 草稿";

  // 2. Xiaohongshu Studio
  const xhsD = d.xiaohongshu.draft || {};
  document.getElementById("xhs-draft-status").textContent = xhsD.status || "draft";
  if (!state.studioDirty.xiaohongshu) {
    document.getElementById("xhs-edit-format").value = xhsD.format_id || "life_comic";
    document.getElementById("xhs-edit-title").value = xhsD.title || "";
    document.getElementById("xhs-edit-body").value = xhsD.body || "";
    document.getElementById("xhs-edit-tags").value = (xhsD.hashtags || []).join(" ");
    document.getElementById("xhs-edit-slides").value = (xhsD.slides || []).join("\n");
    refreshRecoveryBanner("xiaohongshu");
  }
  updateXhsTitleCounter();
  renderDraftHistorySelect("xhs-history-select", d.xiaohongshu.history || []);

  const cd = d.xiaohongshu.cooldowns || {};
  document.getElementById("xhs-cooldown-banner").innerHTML =
    `<strong>当前版式冷却保护：</strong>最近 2 篇禁复用的版式为 <code>${esc((cd.last_2_formats || []).join(" / ") || "无")}</code>；信息图上限(1/5)：<strong>${cd.light_infographic_blocked ? "冷却中" : "可用"}</strong>；7天内使用过「把XX发给ai」：<strong>${cd.ba_pattern_used_last_7d ? "是" : "否"}</strong>。`;

  const cards = d.xiaohongshu.card_urls || [];
  document.getElementById("xhs-gallery").innerHTML = cards.length
    ? cards.map((u, idx) => `
        <div class="gallery-card">
          <img src="${mediaSrc(u)}" alt="Card ${idx + 1}" />
          <div class="gallery-cap">${u.startsWith("data:") ? `demo_card_0${idx + 1}.svg` : esc(u.split("/").pop())}</div>
        </div>
      `).join("")
    : `<div class="empty-state">暂无 card_*.png，点击「一键生成卡片 PNG」即时渲染</div>`;

  const notes = d.xiaohongshu.notes || [];
  document.getElementById("xhs-notes-body").innerHTML = notes.map((n) => `
    <tr>
      <td>${esc(n.title)}</td>
      <td><code>${esc(n.format_id || "-")}</code></td>
      <td>${esc(n.published_at || "-")}</td>
      <td>${esc(n.status || "-")}</td>
      <td><strong>${n.views ?? 0}</strong></td>
      <td>${n.likes ?? 0} / ${n.comments ?? 0} / ${n.saves ?? 0}</td>
    </tr>
  `).join("");

  // 3. Douyin Studio
  const eps = d.douyin.episodes || [];
  const sel = document.getElementById("douyin-ep-select");
  sel.innerHTML = eps.length
    ? eps.map((ep) => `<option value="${esc(ep.id)}">${esc(ep.id)} · ${esc((ep.title || "").slice(0, 22))}</option>`).join("")
    : `<option value="">暂无期次（点击「新建一期」）</option>`;
  if (eps.length) {
    if (!state.selectedEp || !eps.some((e) => e.id === state.selectedEp)) {
      state.selectedEp = (eps.find((e) => e.video_url) || eps[0]).id;
    }
    sel.value = state.selectedEp;
    if (!state.studioDirty.douyin) renderDouyinEpisode(state.selectedEp);
  } else {
    state.selectedEp = null;
    if (!state.studioDirty.douyin) clearDouyinEpisodeView();
  }
}

function renderDraftHistorySelect(selectId, history) {
  const sel = document.getElementById(selectId);
  if (!sel) return;
  if (!history || !history.length) {
    sel.innerHTML = `<option value="">暂无历史快照（保存/分发时自动备份）</option>`;
    return;
  }
  sel.innerHTML = history
    .map((h) => {
      const ts = (h.saved_at || "").replace("T", " ").slice(5, 16);
      return `<option value="${esc(h.version_id)}">${esc(ts)} · ${esc((h.label || h.version_id).slice(0, 26))}</option>`;
    })
    .join("");
}

function clearDouyinEpisodeView() {
  const videoEl = document.getElementById("dy-video-player");
  videoEl.removeAttribute("src");
  videoEl.classList.add("hidden");
  document.getElementById("dy-video-empty").classList.remove("hidden");
  document.getElementById("dy-cover-img").classList.add("hidden");
  document.getElementById("dy-preview-img").classList.add("hidden");
  document.getElementById("dy-edit-title").value = "";
  document.getElementById("dy-edit-cover1").value = "";
  document.getElementById("dy-edit-cover2").value = "";
  document.getElementById("dy-edit-voice").value = "zh-CN-XiaoxiaoNeural";
  document.getElementById("dy-edit-rate").value = "+28%";
  document.getElementById("dy-edit-theme").value = "dark";
  document.getElementById("dy-compare-enabled").checked = false;
  toggleCompareFields();
  document.getElementById("dy-beats-list").innerHTML = `<div class="empty-state">当前工作区暂无抖音脚本，点击上方「＋ 新建一期」创建</div>`;
  updateDouyinDurationEstimate();
  hideRecoveryBanner("douyin");
}

function updateXhsTitleCounter() {
  const len = (document.getElementById("xhs-edit-title").value || "").length;
  const el = document.getElementById("xhs-title-len");
  el.textContent = `${len} / 20`;
  el.className = `badge ${len > 20 ? "badge-err" : "badge-ok"}`;
}
document.getElementById("xhs-edit-title").addEventListener("input", updateXhsTitleCounter);

const DOUYIN_LAYOUTS = [
  ["cards", "cards · 卡片列表"],
  ["comparison", "comparison · 双栏对比"],
  ["news_quotes", "news_quotes · 热点引述"],
  ["metrics", "metrics · 核心指标"],
  ["grid2x2", "grid2x2 · 四宫格"],
  ["hero_terminal", "hero_terminal · 终端特写"],
  ["hero_cta", "hero_cta · 结尾站队"],
];

function renderBeatItemHtml(b, idx) {
  const curLayout = b.layout || "cards";
  const opts = DOUYIN_LAYOUTS.map(
    ([val, label]) => `<option value="${val}" ${val === curLayout ? "selected" : ""}>${label}</option>`
  ).join("");
  const extraOption = DOUYIN_LAYOUTS.some(([val]) => val === curLayout)
    ? ""
    : `<option value="${esc(curLayout)}" selected>${esc(curLayout)}</option>`;
  return `
    <div class="beat-item" data-beat-idx="${idx}">
      <div class="beat-head" style="align-items:center; gap:8px;">
        <span>幕 ${esc(b.id || String(idx + 1).padStart(2, "0"))}</span>
        <div class="btn-row">
          <select class="select-input dy-beat-layout" style="width:auto; padding:3px 8px; font-size:11px;">${opts}${extraOption}</select>
          <button type="button" class="btn btn-ghost dy-beat-up" style="padding:3px 6px; font-size:11px;" title="上移本幕">↑</button>
          <button type="button" class="btn btn-ghost dy-beat-down" style="padding:3px 6px; font-size:11px;" title="下移本幕">↓</button>
          <button type="button" class="btn btn-ghost dy-beat-del" style="padding:3px 7px; font-size:11px;" title="删除本幕">🗑</button>
        </div>
      </div>
      <input class="text-input dy-beat-headline" value="${esc(b.headline || "")}" placeholder="本幕大字标题" />
      <textarea class="textarea-input dy-beat-narration" rows="2" placeholder="本幕口播与字幕文案">${esc(b.narration || b.subtitle || "")}</textarea>
    </div>
  `;
}

function updateDouyinDurationEstimate() {
  const badge = document.getElementById("dy-duration-est");
  if (!badge) return;
  const items = [...document.querySelectorAll("#dy-beats-list .dy-beat-narration")];
  const chars = items.reduce((acc, el) => acc + (el.value || "").trim().length, 0);
  const rateRaw = document.getElementById("dy-edit-rate")?.value || "+28%";
  const ratePct = Number(rateRaw.replace("%", "").replace("+", "")) || 28;
  const cps = 4.05 * (1 + ratePct / 100);
  const est = items.length ? Math.round((chars / cps + items.length * 0.45) * 10) / 10 : 0;
  badge.textContent = `预计时长：${est}s · ${items.length}幕（${rateRaw} · 目标 30-45s）`;
  badge.className = `badge ${est >= 25 && est <= 48 ? "badge-ok" : "badge-warn"}`;
}

function toggleCompareFields() {
  const enabled = document.getElementById("dy-compare-enabled").checked;
  document.getElementById("dy-compare-fields").classList.toggle("hidden", !enabled);
}
document.getElementById("dy-compare-enabled").addEventListener("change", toggleCompareFields);
document.getElementById("dy-edit-rate").addEventListener("change", updateDouyinDurationEstimate);

function renderDouyinEpisode(epId) {
  const ep = (state.drafts?.douyin?.episodes || []).find((e) => e.id === epId);
  if (!ep) return;
  const videoEl = document.getElementById("dy-video-player");
  const videoEmpty = document.getElementById("dy-video-empty");
  if (ep.video_url) {
    videoEl.src = `${ep.video_url}?t=${Date.now()}`;
    videoEl.classList.remove("hidden");
    videoEmpty.classList.add("hidden");
  } else {
    videoEl.removeAttribute("src");
    videoEl.classList.add("hidden");
    videoEmpty.classList.remove("hidden");
  }

  const cov = document.getElementById("dy-cover-img");
  cov.src = mediaSrc(ep.cover_url);
  cov.classList.toggle("hidden", !ep.cover_url);

  const prev = document.getElementById("dy-preview-img");
  prev.src = mediaSrc(ep.preview_url);
  prev.classList.toggle("hidden", !ep.preview_url);

  document.getElementById("dy-edit-title").value = ep.title || "";
  document.getElementById("dy-edit-cover1").value = ep.cover?.title_line1 || "";
  document.getElementById("dy-edit-cover2").value = ep.cover?.title_line2 || "";
  document.getElementById("dy-edit-voice").value = ep.voice || "zh-CN-XiaoxiaoNeural";
  document.getElementById("dy-edit-rate").value = ep.rate || "+28%";
  document.getElementById("dy-edit-theme").value = ep.theme || ep.cover?.theme || "dark";

  const cmp = ep.cover?.compare;
  document.getElementById("dy-compare-enabled").checked = Boolean(cmp);
  document.getElementById("dy-cmp-before-lbl").value = cmp?.before_label || "";
  document.getElementById("dy-cmp-before-val").value = cmp?.before_value || "";
  document.getElementById("dy-cmp-after-lbl").value = cmp?.after_label || "";
  document.getElementById("dy-cmp-after-val").value = cmp?.after_value || "";
  toggleCompareFields();

  document.getElementById("dy-beats-list").innerHTML = (ep.beats || []).map((b, idx) => renderBeatItemHtml(b, idx)).join("") || `<div class="empty-state">无分镜数据</div>`;
  updateDouyinDurationEstimate();
  refreshRecoveryBanner("douyin", epId);
  renderApprovalBar();
}

document.getElementById("dy-beats-list").addEventListener("input", (e) => {
  if (e.target.classList.contains("dy-beat-narration")) {
    updateDouyinDurationEstimate();
  }
});

function renumberDouyinBeats() {
  const list = document.getElementById("dy-beats-list");
  [...list.querySelectorAll(".beat-item")].forEach((el, i) => {
    el.dataset.beatIdx = String(i);
    el.querySelector(".beat-head span").textContent = `幕 ${String(i + 1).padStart(2, "0")}`;
  });
  updateDouyinDurationEstimate();
}

document.getElementById("dy-beats-list").addEventListener("click", (e) => {
  const list = document.getElementById("dy-beats-list");
  const up = e.target.closest(".dy-beat-up");
  if (up) {
    const item = up.closest(".beat-item");
    if (item && item.previousElementSibling?.classList.contains("beat-item")) {
      list.insertBefore(item, item.previousElementSibling);
      renumberDouyinBeats();
    }
    return;
  }
  const down = e.target.closest(".dy-beat-down");
  if (down) {
    const item = down.closest(".beat-item");
    if (item && item.nextElementSibling?.classList.contains("beat-item")) {
      list.insertBefore(item.nextElementSibling, item);
      renumberDouyinBeats();
    }
    return;
  }
  const del = e.target.closest(".dy-beat-del");
  if (!del) return;
  if (list.querySelectorAll(".beat-item").length <= 1) {
    return showToast("至少保留 1 幕脚本");
  }
  del.closest(".beat-item").remove();
  renumberDouyinBeats();
});

document.getElementById("btn-dy-add-beat").addEventListener("click", () => {
  const list = document.getElementById("dy-beats-list");
  const empty = list.querySelector(".empty-state");
  if (empty) empty.remove();
  const nextIdx = list.querySelectorAll(".beat-item").length;
  const newBeat = {
    id: String(nextIdx + 1).padStart(2, "0"),
    section: `幕 ${nextIdx + 1}`,
    layout: "cards",
    headline: "",
    narration: "",
  };
  list.insertAdjacentHTML("beforeend", renderBeatItemHtml(newBeat, nextIdx));
  updateDouyinDurationEstimate();
});

document.getElementById("douyin-ep-select").addEventListener("change", (e) => {
  if (state.studioDirty.douyin && !window.confirm("当前抖音脚本有未保存修改，切换期次会丢弃这些修改。继续吗？")) {
    e.target.value = state.selectedEp || "";
    return;
  }
  markStudioSaved("douyin");
  state.selectedEp = e.target.value;
  renderDouyinEpisode(state.selectedEp);
});

function collectXDraftForm() {
  let metrics = [];
  try {
    metrics = JSON.parse(document.getElementById("x-edit-metrics").value || "[]");
  } catch {
    throw new Error("卡片指标 JSON 格式有误，请检查括号与引号");
  }
  const existing = state.drafts?.x?.draft || {};
  return {
    ...existing,
    main_post: document.getElementById("x-edit-main").value.trim(),
    card_headline: document.getElementById("x-edit-headline").value.trim(),
    card_style: document.getElementById("x-edit-style").value || "terminal_dark",
    desk_note: document.getElementById("x-edit-note").value.trim(),
    cn_note: document.getElementById("x-edit-note").value.trim(),
    card_metrics: Array.isArray(metrics) ? metrics : [],
  };
}

function collectXhsDraftForm() {
  const tagsRaw = document.getElementById("xhs-edit-tags").value.trim();
  const hashtags = tagsRaw ? tagsRaw.split(/\s+/).filter(Boolean) : [];
  const slides = document.getElementById("xhs-edit-slides").value.split("\n").map((s) => s.trim()).filter(Boolean);
  return {
    format_id: document.getElementById("xhs-edit-format").value,
    title: document.getElementById("xhs-edit-title").value.trim(),
    body: document.getElementById("xhs-edit-body").value.trim(),
    hashtags,
    slides,
    status: state.drafts?.xiaohongshu?.draft?.status || "draft",
  };
}

function collectDouyinForm() {
  const ep = (state.drafts?.douyin?.episodes || []).find((e) => e.id === state.selectedEp);
  const origBeats = ep?.beats || [];
  const beats = [...document.querySelectorAll("#dy-beats-list .beat-item")].map((el, idx) => {
    const numId = String(idx + 1).padStart(2, "0");
    const orig = origBeats[idx] || { id: numId, section: `幕 ${numId}` };
    const nar = el.querySelector(".dy-beat-narration").value.trim();
    const layout = el.querySelector(".dy-beat-layout")?.value || orig.layout || "cards";
    return {
      ...orig,
      id: numId,
      section: `幕 ${numId}`,
      layout,
      headline: el.querySelector(".dy-beat-headline").value.trim(),
      narration: nar,
      subtitle: nar,
    };
  });
  const selectedTheme = document.getElementById("dy-edit-theme").value || "dark";
  const cmpEnabled = document.getElementById("dy-compare-enabled").checked;
  const coverObj = {
    ...(ep?.cover || {}),
    theme: selectedTheme,
    title_line1: document.getElementById("dy-edit-cover1").value.trim(),
    title_line2: document.getElementById("dy-edit-cover2").value.trim(),
    compare: cmpEnabled
      ? {
          before_label: document.getElementById("dy-cmp-before-lbl").value.trim(),
          before_value: document.getElementById("dy-cmp-before-val").value.trim(),
          after_label: document.getElementById("dy-cmp-after-lbl").value.trim(),
          after_value: document.getElementById("dy-cmp-after-val").value.trim(),
        }
      : null,
  };
  return {
    title: document.getElementById("dy-edit-title").value.trim(),
    voice: document.getElementById("dy-edit-voice").value,
    rate: document.getElementById("dy-edit-rate").value || "+28%",
    theme: selectedTheme,
    cover: coverObj,
    beats,
  };
}

// X Studio Actions
async function refreshXLivePreview(autoEnable = false) {
  const wrap = document.getElementById("x-live-wrap");
  if (!autoEnable && wrap.classList.contains("hidden")) return;
  const res = await api("/api/studio/preview-html", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ platform: "x", draft: collectXDraftForm() }),
  });
  wrap.classList.remove("hidden");
  document.getElementById("x-card-img").classList.add("hidden");
  document.getElementById("x-card-empty").classList.add("hidden");
  const iframe = document.getElementById("x-live-iframe");
  iframe.srcdoc = res.html || "";
  const scale = (wrap.clientWidth || 500) / 1200;
  iframe.style.transform = `scale(${scale})`;
}

document.getElementById("btn-x-live-preview").addEventListener("click", async () => {
  try {
    await refreshXLivePreview(true);
    showToast("👁 已生成零延时 X 卡片 HTML 预览（支持切换皮肤实时对比）");
  } catch (err) {
    showToast(`预览失败：${err.message}`);
  }
});

document.getElementById("btn-x-save").addEventListener("click", async () => {
  try {
    const draft = collectXDraftForm();
    await api("/api/studio/x/draft", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(draft) });
    state.drafts.x.draft = draft;
    markStudioSaved("x");
    await loadAll();
    showToast("✅ 已保存 X 草稿并同步 daily_drafts.md");
  } catch (err) {
    showToast(`⚠️ ${err.message}`);
  }
});

document.getElementById("btn-x-render").addEventListener("click", async () => {
  const btn = document.getElementById("btn-x-render");
  btn.disabled = true;
  btn.textContent = "渲染中...";
  try {
    await api("/api/studio/x/render", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(collectXDraftForm()) });
    document.getElementById("x-live-wrap").classList.add("hidden");
    markStudioSaved("x");
    await loadAll();
    showToast("✅ 已渲染最新 1200×675@2x X 数据卡片");
  } catch (err) {
    showToast(`⚠️ 渲染失败：${err.message}`);
  } finally {
    btn.disabled = false;
    btn.textContent = "🎨 渲染卡片 PNG";
  }
});

document.getElementById("btn-x-copy").addEventListener("click", async () => {
  const text = document.getElementById("x-edit-main").value.trim() || state.drafts?.x?.drafts_md || "";
  if (!text) return showToast("暂无草稿可复制");
  try {
    await copyToClipboard(text);
    showToast("✅ 已复制纯英文主贴到剪贴板");
  } catch (err) {
    showToast(`复制失败：${err.message}`);
  }
});

document.getElementById("btn-x-check").addEventListener("click", async () => {
  try {
    const headline = document.getElementById("x-edit-headline").value.trim();
    const mainBody = document.getElementById("x-edit-main").value.trim();
    const res = await api("/api/compliance/check", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ platform: "x", title: headline, body: mainBody }),
    });
    const el = document.getElementById("x-compliance-banner");
    el.classList.remove("hidden", "banner-ok", "banner-err");
    el.classList.add(res.passed ? "banner-ok" : "banner-err");
    el.textContent = res.passed ? "✅ 主贴文案通过 X 纯英文无标签合规校验！" : `❌ 校验未通过：${res.errors.join("；")}`;
  } catch (err) {
    showToast(`校验失败：${err.message}`);
  }
});

document.getElementById("btn-x-autofix")?.addEventListener("click", async () => {
  try {
    const headline = document.getElementById("x-edit-headline").value.trim();
    const mainBody = document.getElementById("x-edit-main").value.trim();
    const res = await api("/api/compliance/autofix", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ platform: "x", title: headline, body: mainBody, is_reply: false }),
    });
    document.getElementById("x-edit-headline").value = res.title || "";
    document.getElementById("x-edit-main").value = res.body || "";
    markStudioDirty("x");
    const comp = res.compliance || { passed: false, errors: [] };
    const el = document.getElementById("x-compliance-banner");
    el.classList.remove("hidden", "banner-ok", "banner-err");
    el.classList.add(comp.passed ? "banner-ok" : "banner-err");
    el.textContent = comp.passed
      ? `✅ 已一键净化并通过 X 合规校验${res.changes?.length ? `（${res.changes.join("；")}）` : ""}`
      : `⚠️ 已净化部分规则，剩余错误：${(comp.errors || []).join("；")}`;
    showToast("✨ 已运行 X 文案一键净化");
  } catch (err) {
    showToast(`净化失败：${err.message}`);
  }
});

document.getElementById("btn-x-push").addEventListener("click", async () => {
  const body = document.getElementById("x-edit-main").value.trim() || state.drafts?.x?.drafts_md || "";
  if (!body) return showToast("暂无草稿可推送");
  try {
    const res = await api("/api/notify/send", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title: "[social-ops-agent] X 草稿推送", body, dry_run: false }),
    });
    await refreshNotifyAudit();
    showPushOutcomeToast(res);
  } catch (err) {
    showToast(`推送失败：${err.message}`);
  }
});

document.getElementById("btn-x-mark").addEventListener("click", async () => {
  try {
    const mainBody = document.getElementById("x-edit-main").value.trim();
    const headline = document.getElementById("x-edit-headline").value.trim();
    await api("/api/studio/mark-published", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ platform: "x", title: headline || mainBody.slice(0, 60), format_id: "main_post" }),
    });
    await loadAll();
    showToast("✅ 已记录 X 发布并同步至 state.db 归因库");
  } catch (err) {
    showToast(`标记失败：${err.message}`);
  }
});

function renderDraftDiffPanel(panelId, platform, data) {
  const panel = document.getElementById(panelId);
  if (!panel) return;
  const fields = data.fields || [];
  const rowsHtml = fields.map((f) => `
    <div class="diff-field ${f.changed ? "is-changed" : ""}">
      <div class="diff-field-title">
        <span>${esc(f.label)}</span>
        <span class="badge ${f.changed ? "badge-warn" : "badge-ok"}">${f.changed ? "有变更" : "一致"}</span>
      </div>
      <div class="diff-cols">
        <div class="diff-col diff-col-old">
          <div class="diff-col-tag">历史快照 (${esc((data.saved_at || "").replace("T", " ").slice(5, 16) || data.version_id)})</div>
          <div>${esc(f.old || "（空）")}</div>
        </div>
        <div class="diff-col diff-col-cur">
          <div class="diff-col-tag">当前编辑内容</div>
          <div>${esc(f.current || "（空）")}</div>
        </div>
      </div>
    </div>
  `).join("");

  panel.innerHTML = `
    <div class="diff-head">
      <div>
        <strong>🔍 版本差异对比：</strong><code>${esc(data.version_id)}</code>
        <span class="badge ${data.changed_count ? "badge-warn" : "badge-ok"}">${data.changed_count ? `${data.changed_count} 项字段不同` : "与当前完全一致"}</span>
      </div>
      <div class="btn-row">
        <button type="button" class="btn btn-primary diff-act-rollback" data-plat="${esc(platform)}" data-vid="${esc(data.version_id)}" style="padding:4px 10px; font-size:11px;">⏪ 确认回滚到此版本</button>
        <button type="button" class="btn btn-ghost diff-act-close" style="padding:4px 8px; font-size:11px;">✕ 收起</button>
      </div>
    </div>
    ${rowsHtml}
  `;
  panel.classList.remove("hidden");
}

document.getElementById("btn-x-diff")?.addEventListener("click", async () => {
  const versionId = document.getElementById("x-history-select")?.value || "";
  if (!versionId) return showToast("暂无可对比的 X 历史快照");
  try {
    const res = await api("/api/studio/x/diff", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ version_id: versionId, current_draft: collectXDraftForm() }),
    });
    renderDraftDiffPanel("x-diff-panel", "x", res);
  } catch (err) {
    showToast(`对比失败：${err.message}`);
  }
});

document.getElementById("btn-x-rollback")?.addEventListener("click", async () => {
  const versionId = document.getElementById("x-history-select")?.value || "";
  if (!versionId) return showToast("暂无可回滚的 X 草稿历史版本");
  try {
    await api("/api/studio/x/rollback", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ version_id: versionId }),
    });
    document.getElementById("x-diff-panel")?.classList.add("hidden");
    markStudioSaved("x");
    await loadAll();
    showToast(`⏪ 已回滚 X 草稿至 ${versionId}`);
  } catch (err) {
    showToast(`回滚失败：${err.message}`);
  }
});

// Xiaohongshu Studio Actions
async function refreshXhsLivePreview(autoEnable = false) {
  const gal = document.getElementById("xhs-live-gallery");
  if (!autoEnable && gal.classList.contains("hidden")) return;
  const res = await api("/api/studio/preview-html", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ platform: "xiaohongshu", draft: collectXhsDraftForm() }),
  });
  gal.classList.remove("hidden");
  document.getElementById("xhs-gallery").classList.add("hidden");
  gal.innerHTML = (res.slides_html || []).map((_, idx) => `
    <div class="live-xhs-card">
      <iframe class="live-iframe-xhs" sandbox="allow-same-origin" data-xhs-slide="${idx}" title="XHS Slide ${idx + 1}"></iframe>
    </div>
  `).join("");
  const cards = [...gal.querySelectorAll(".live-xhs-card")];
  cards.forEach((card, idx) => {
    const iframe = card.querySelector("iframe");
    iframe.srcdoc = res.slides_html[idx] || "";
    const scale = (card.clientWidth || 240) / 900;
    iframe.style.transform = `scale(${scale})`;
  });
}

document.getElementById("btn-xhs-live-preview").addEventListener("click", async () => {
  try {
    await refreshXhsLivePreview(true);
    showToast("👁 已生成零延时小红书 HTML 图组预览");
  } catch (err) {
    showToast(`预览失败：${err.message}`);
  }
});

document.getElementById("btn-xhs-save").addEventListener("click", async () => {
  try {
    const draft = collectXhsDraftForm();
    await api("/api/studio/xiaohongshu/draft", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(draft) });
    state.drafts.xiaohongshu.draft = draft;
    markStudioSaved("xiaohongshu");
    await loadAll();
    showToast("✅ 已保存小红书图文草稿（已自动留存历史快照）");
  } catch (err) {
    showToast(`保存失败：${err.message}`);
  }
});

document.getElementById("btn-xhs-render").addEventListener("click", async () => {
  const btn = document.getElementById("btn-xhs-render");
  btn.disabled = true;
  btn.textContent = "生成卡片中...";
  try {
    const res = await api("/api/studio/xiaohongshu/render", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(collectXhsDraftForm()),
    });
    document.getElementById("xhs-live-gallery").classList.add("hidden");
    document.getElementById("xhs-gallery").classList.remove("hidden");
    markStudioSaved("xiaohongshu");
    await loadAll();
    showToast(`✅ 已渲染 ${res.count} 张 900×1200@2x 卡片`);
  } catch (err) {
    showToast(`⚠️ 渲染失败：${err.message}`);
  } finally {
    btn.disabled = false;
    btn.textContent = "🎨 一键生成卡片 PNG";
  }
});

document.getElementById("btn-xhs-check").addEventListener("click", async () => {
  try {
    const f = collectXhsDraftForm();
    const res = await api("/api/compliance/check", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ platform: "xiaohongshu", title: f.title, body: f.body, format_id: f.format_id }),
    });
    const el = document.getElementById("xhs-compliance-banner");
    el.classList.remove("hidden", "banner-ok", "banner-err");
    el.classList.add(res.passed ? "banner-ok" : "banner-err");
    const warns = res.warnings?.length ? `（提示：${res.warnings.join("；")}）` : "";
    el.textContent = res.passed ? `✅ 通过小红书黑话与冷却校验！${warns}` : `❌ 校验未通过：${res.errors.join("；")}${warns}`;
  } catch (err) {
    showToast(`校验失败：${err.message}`);
  }
});

document.getElementById("btn-xhs-autofix")?.addEventListener("click", async () => {
  try {
    const f = collectXhsDraftForm();
    const res = await api("/api/compliance/autofix", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ platform: "xiaohongshu", title: f.title, body: f.body, format_id: f.format_id }),
    });
    document.getElementById("xhs-edit-title").value = res.title || "";
    document.getElementById("xhs-edit-body").value = res.body || "";
    markStudioDirty("xiaohongshu");
    updateXhsTitleCounter();
    const comp = res.compliance || { passed: false, errors: [], warnings: [] };
    const el = document.getElementById("xhs-compliance-banner");
    el.classList.remove("hidden", "banner-ok", "banner-err");
    el.classList.add(comp.passed ? "banner-ok" : "banner-err");
    const warns = comp.warnings?.length ? `（提示：${comp.warnings.join("；")}）` : "";
    el.textContent = comp.passed
      ? `✅ 已一键净化并通过小红书校验！${res.changes?.length ? `（${res.changes.join("；")}）` : ""}${warns}`
      : `⚠️ 已净化黑话/感叹号，剩余错误：${(comp.errors || []).join("；")}${warns}`;
    showToast("✨ 已运行小红书一键净化");
  } catch (err) {
    showToast(`净化失败：${err.message}`);
  }
});

document.getElementById("btn-xhs-copy").addEventListener("click", async () => {
  try {
    const f = collectXhsDraftForm();
    const text = `${f.title}\n\n${f.body}\n\n${f.hashtags.join(" ")}`.trim();
    await copyToClipboard(text);
    showToast("✅ 已复制小红书标题与正文");
  } catch (err) {
    showToast(`复制失败：${err.message}`);
  }
});

document.getElementById("btn-xhs-push").addEventListener("click", async () => {
  try {
    const f = collectXhsDraftForm();
    const text = `【版式】${f.format_id}\n【标题】${f.title}\n\n${f.body}\n\n${f.hashtags.join(" ")}`;
    const res = await api("/api/notify/send", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title: `[social-ops-agent] 小红书图文就绪：${f.title}`, body: text, dry_run: false }),
    });
    await refreshNotifyAudit();
    showPushOutcomeToast(res);
  } catch (err) {
    showToast(`推送失败：${err.message}`);
  }
});

document.getElementById("btn-xhs-mark").addEventListener("click", async () => {
  try {
    const f = collectXhsDraftForm();
    await api("/api/studio/mark-published", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ platform: "xiaohongshu", title: f.title, format_id: f.format_id }),
    });
    await loadAll();
    showToast("✅ 已记录小红书发布并更新版式冷却状态");
  } catch (err) {
    showToast(`标记失败：${err.message}`);
  }
});

document.getElementById("btn-xhs-diff")?.addEventListener("click", async () => {
  const versionId = document.getElementById("xhs-history-select")?.value || "";
  if (!versionId) return showToast("暂无可对比的小红书历史快照");
  try {
    const res = await api("/api/studio/xiaohongshu/diff", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ version_id: versionId, current_draft: collectXhsDraftForm() }),
    });
    renderDraftDiffPanel("xhs-diff-panel", "xiaohongshu", res);
  } catch (err) {
    showToast(`对比失败：${err.message}`);
  }
});

document.getElementById("btn-xhs-rollback")?.addEventListener("click", async () => {
  const versionId = document.getElementById("xhs-history-select")?.value || "";
  if (!versionId) return showToast("暂无可回滚的小红书草稿历史版本");
  try {
    await api("/api/studio/xiaohongshu/rollback", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ version_id: versionId }),
    });
    document.getElementById("xhs-diff-panel")?.classList.add("hidden");
    markStudioSaved("xiaohongshu");
    await loadAll();
    showToast(`⏪ 已回滚小红书草稿至 ${versionId}`);
  } catch (err) {
    showToast(`回滚失败：${err.message}`);
  }
});

document.addEventListener("click", async (e) => {
  const closeBtn = e.target.closest(".diff-act-close");
  if (closeBtn) {
    closeBtn.closest(".diff-panel")?.classList.add("hidden");
    return;
  }
  const rbBtn = e.target.closest(".diff-act-rollback");
  if (!rbBtn) return;
  const plat = rbBtn.dataset.plat;
  const vid = rbBtn.dataset.vid;
  try {
    await api(`/api/studio/${plat}/rollback`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ version_id: vid }),
    });
    rbBtn.closest(".diff-panel")?.classList.add("hidden");
    markStudioSaved(plat);
    await loadAll();
    showToast(`⏪ 已回滚 ${plat} 草稿至 ${vid}`);
  } catch (err) {
    showToast(`回滚失败：${err.message}`);
  }
});

// Douyin Studio Actions
document.getElementById("btn-dy-new").addEventListener("click", async () => {
  if (state.studioDirty.douyin && !window.confirm("当前抖音脚本有未保存修改，新建期次会丢弃这些修改。继续吗？")) return;
  try {
    const res = await api("/api/studio/douyin/new-episode", { method: "POST" });
    markStudioSaved("douyin");
    state.selectedEp = res.episode_id;
    await loadAll();
    showToast(`✅ 已新建期次 ${res.episode_id}`);
  } catch (err) {
    showToast(`新建失败：${err.message}`);
  }
});

document.getElementById("btn-dy-save").addEventListener("click", async () => {
  if (!state.selectedEp) return showToast("请先新建或选择一期脚本");
  try {
    await api(`/api/studio/douyin/episode/${encodeURIComponent(state.selectedEp)}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(collectDouyinForm()),
    });
    markStudioSaved("douyin");
    await loadAll();
    showToast(`✅ 已保存 ${state.selectedEp} 脚本`);
  } catch (err) {
    showToast(`保存失败：${err.message}`);
  }
});

function pollDouyinRenderJob(jobId) {
  const btn = document.getElementById("btn-dy-render");
  const statusEl = document.getElementById("dy-render-status");
  btn.disabled = true;
  statusEl.className = "banner banner-info";
  statusEl.classList.remove("hidden");
  statusEl.textContent = "⏳ 正在启动 Edge-TTS 与 Remotion 渲染任务...";

  const poll = setInterval(async () => {
    try {
      const j = await api(`/api/jobs/${encodeURIComponent(jobId)}`);
      statusEl.textContent = `⏳ ${j.episode_id}：${j.step}`;
      if (j.status === "done" || j.status === "error") {
        clearInterval(poll);
        btn.disabled = false;
        if (j.status === "done") {
          statusEl.className = "banner banner-ok";
          statusEl.textContent = `✅ ${j.episode_id} 配音与 Remotion 成片渲染完成！`;
          await loadAll();
        } else {
          statusEl.className = "banner banner-err";
          statusEl.textContent = `❌ 渲染失败：${j.step}`;
        }
      }
    } catch (err) {
      clearInterval(poll);
      btn.disabled = false;
      statusEl.textContent = `⚠️ 状态轮询异常：${err.message}`;
    }
  }, 2000);
}

document.getElementById("btn-dy-render").addEventListener("click", async () => {
  if (!state.selectedEp) return showToast("请先新建或选择一期脚本");
  try {
    await api(`/api/studio/douyin/episode/${encodeURIComponent(state.selectedEp)}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(collectDouyinForm()),
    });
    const jobRes = await api("/api/studio/douyin/render", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        episode_id: state.selectedEp,
        voice: document.getElementById("dy-edit-voice").value,
        rate: document.getElementById("dy-edit-rate").value || "+28%",
      }),
    });
    pollDouyinRenderJob(jobRes.job_id);
  } catch (err) {
    showToast(`启动渲染失败：${err.message}`);
  }
});

document.getElementById("btn-dy-check").addEventListener("click", async () => {
  if (!state.selectedEp) return showToast("请先新建或选择一期脚本");
  try {
    const f = collectDouyinForm();
    const combinedBody = [
      f.cover?.title_line1 || "",
      f.cover?.title_line2 || "",
      ...(f.beats || []).map((b) => `${b.headline || ""}\n${b.narration || ""}`),
    ].join("\n");
    const res = await api("/api/compliance/check", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ platform: "douyin", title: f.title, body: combinedBody }),
    });
    const el = document.getElementById("dy-compliance-banner");
    el.classList.remove("hidden", "banner-ok", "banner-err");
    el.classList.add(res.passed ? "banner-ok" : "banner-err");
    const warns = res.warnings?.length ? `（提示：${res.warnings.join("；")}）` : "";
    el.textContent = res.passed ? `✅ ${state.selectedEp} 通过抖音禁词扫描！${warns}` : `❌ 检测到风险词：${res.errors.join("；")}${warns}`;
  } catch (err) {
    showToast(`扫描失败：${err.message}`);
  }
});

document.getElementById("btn-dy-autofix")?.addEventListener("click", async () => {
  if (!state.selectedEp) return showToast("请先新建或选择一期脚本");
  try {
    const titleInput = document.getElementById("dy-edit-title");
    const resTitle = await api("/api/compliance/autofix", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ platform: "douyin", title: titleInput.value.trim(), body: "" }),
    });
    titleInput.value = resTitle.title || "";
    const changes = [...(resTitle.changes || [])];

    for (const el of [...document.querySelectorAll("#dy-beats-list .beat-item")]) {
      const hEl = el.querySelector(".dy-beat-headline");
      const nEl = el.querySelector(".dy-beat-narration");
      if (hEl && hEl.value.trim()) {
        const rh = await api("/api/compliance/autofix", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ platform: "douyin", title: titleInput.value, body: hEl.value.trim() }),
        });
        hEl.value = rh.body || "";
      }
      if (nEl && nEl.value.trim()) {
        const rn = await api("/api/compliance/autofix", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ platform: "douyin", title: titleInput.value, body: nEl.value.trim() }),
        });
        nEl.value = rn.body || "";
        (rn.changes || []).forEach((c) => {
          if (!c.startsWith("Appended required hashtags") && !changes.includes(c)) changes.push(c);
        });
      }
    }
    markStudioDirty("douyin");
    updateDouyinDurationEstimate();
    const banner = document.getElementById("dy-compliance-banner");
    banner.classList.remove("hidden", "banner-ok", "banner-err");
    banner.classList.add("banner-ok");
    banner.textContent = `✅ 已一键净化抖音标题与分镜口播${changes.length ? `（${changes.join("；")}）` : ""}，别忘了点击「保存脚本」`;
    showToast("✨ 已运行抖音脚本一键净化");
  } catch (err) {
    showToast(`净化失败：${err.message}`);
  }
});

document.getElementById("btn-dy-copy").addEventListener("click", async () => {
  try {
    const f = collectDouyinForm();
    const text = `${f.title}\n\n` + f.beats.map((b) => `[${b.id}] ${b.narration}`).join("\n");
    await copyToClipboard(text);
    showToast("✅ 已复制抖音标题与口播脚本");
  } catch (err) {
    showToast(`复制失败：${err.message}`);
  }
});

document.getElementById("btn-dy-push").addEventListener("click", async () => {
  try {
    const f = collectDouyinForm();
    const body = `【期次】${state.selectedEp}\n【标题】${f.title}\n\n` + f.beats.map((b) => `[${b.id}] ${b.headline}: ${b.narration}`).join("\n");
    const res = await api("/api/notify/send", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title: `[social-ops-agent] 抖音成片脚本：${state.selectedEp}`, body, dry_run: false }),
    });
    await refreshNotifyAudit();
    showPushOutcomeToast(res);
  } catch (err) {
    showToast(`推送失败：${err.message}`);
  }
});

document.getElementById("btn-dy-mark").addEventListener("click", async () => {
  if (!state.selectedEp) return showToast("请先新建或选择一期脚本");
  try {
    const f = collectDouyinForm();
    await api("/api/studio/mark-published", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ platform: "douyin", external_id: state.selectedEp, title: f.title, format_id: "v3_short_video" }),
    });
    await loadAll();
    showToast(`✅ 已记录 ${state.selectedEp} 至抖音归因库`);
  } catch (err) {
    showToast(`标记失败：${err.message}`);
  }
});

// Hot-Topic Inspiration Bar (embedded inside Creator Studio)
function renderHotTopics() {
  const d = state.hotTopics;
  if (!d) return;
  const aiCount = (d.ai_tech_hot_topics || []).length;
  const metaEl = document.getElementById("radar-meta");
  if (metaEl) {
    metaEl.textContent = `最近更新：${d.fetched_at || "未抓取"} · 行业热词 ${aiCount} 条`;
  }
  const list = state.radarMode === "ai" ? (d.ai_tech_hot_topics || []) : (d.mass_general_top_hot || []);
  const q = state.radarQuery.trim().toLowerCase();
  const filtered = q
    ? list.filter((it) => `${it.title} ${(it.matched_keywords || []).join(" ")}`.toLowerCase().includes(q))
    : list;
  const visible = state.radarExpanded ? filtered : filtered.slice(0, 6);

  const expBtn = document.getElementById("btn-radar-expand");
  if (expBtn) {
    expBtn.classList.toggle("hidden", filtered.length <= 6);
    expBtn.textContent = state.radarExpanded ? "收起" : `展开全部 (${filtered.length})`;
  }

  document.getElementById("radar-list").innerHTML = visible.length
    ? visible.map((it) => `
        <button type="button" class="cr-radar-chip" data-topic="${esc(it.title)}" title="${esc(it.title)}">
          <span class="cr-radar-chip-src">${esc(it.source)} #${it.rank}</span>
          <span class="cr-radar-chip-text">${esc(it.title)}</span>
        </button>
      `).join("")
    : `<div class="text-muted" style="font-size:12px;">暂无匹配热点，可直接输入自定义选题或点击刷新</div>`;
}

document.getElementById("radar-list").addEventListener("click", (e) => {
  const chip = e.target.closest(".cr-radar-chip");
  if (!chip) return;
  const input = document.getElementById("cr-topic");
  input.value = chip.dataset.topic || "";
  input.focus();
  showToast(`✨ 已填入选题：${(chip.dataset.topic || "").slice(0, 24)}`);
});

document.getElementById("btn-radar-expand")?.addEventListener("click", () => {
  state.radarExpanded = !state.radarExpanded;
  renderHotTopics();
});

document.getElementById("radar-mode-pills").addEventListener("click", (e) => {
  const p = e.target.closest(".pill");
  if (!p) return;
  state.radarMode = p.dataset.mode;
  document.querySelectorAll("#radar-mode-pills .pill").forEach((x) => x.classList.toggle("active", x === p));
  renderHotTopics();
});

document.getElementById("radar-search").addEventListener("input", (e) => {
  state.radarQuery = e.target.value;
  renderHotTopics();
});

document.getElementById("btn-radar-refresh").addEventListener("click", async () => {
  const btn = document.getElementById("btn-radar-refresh");
  btn.disabled = true;
  btn.textContent = "刷新中...";
  try {
    const res = await api("/api/hot-topics/refresh", { method: "POST" });
    state.hotTopics = res.data;
    renderHotTopics();
    showToast("✅ 全网热点已刷新");
  } catch (err) {
    showToast(`刷新失败：${err.message}`);
  } finally {
    btn.disabled = false;
    btn.textContent = "↻ 刷新";
  }
});

// Guardrails Lab
document.querySelectorAll(".demo-preset").forEach((btn) => {
  btn.addEventListener("click", () => {
    const p = btn.dataset.preset;
    if (p === "xhs-bad") {
      document.getElementById("gl-platform").value = "xiaohongshu";
      document.getElementById("gl-format").value = "light_infographic";
      document.getElementById("gl-title").value = "55收藏！我把出片写成Skill和MCP！";
      document.getElementById("gl-body").value = "本质上来说这是保姆级教程。";
      document.getElementById("gl-handle").value = "";
      document.getElementById("gl-is-reply").checked = false;
    } else if (p === "dy-bad") {
      document.getElementById("gl-platform").value = "douyin";
      document.getElementById("gl-format").value = "v3_short_video";
      document.getElementById("gl-title").value = "9.9元源码！去小红书加微信评论区扣1领资料";
      document.getElementById("gl-body").value = "你觉得呢？欢迎评论区聊聊。";
      document.getElementById("gl-handle").value = "";
    } else {
      document.getElementById("gl-platform").value = "x";
      document.getElementById("gl-format").value = "";
      document.getElementById("gl-title").value = "";
      document.getElementById("gl-body").value = "real yields above 3% make high-beta leverage fragile into wednesday's print.";
      document.getElementById("gl-handle").value = "@oxgeek";
      document.getElementById("gl-is-reply").checked = false;
    }
  });
});

document.getElementById("btn-gl-run").addEventListener("click", async () => {
  try {
    const payload = {
      platform: document.getElementById("gl-platform").value,
      format_id: document.getElementById("gl-format").value.trim(),
      title: document.getElementById("gl-title").value.trim(),
      body: document.getElementById("gl-body").value.trim(),
      target_handle: document.getElementById("gl-handle").value.trim(),
      is_reply: document.getElementById("gl-is-reply").checked,
    };
    const res = await api("/api/compliance/check", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const box = document.getElementById("gl-result");
    box.classList.remove("hidden", "banner-ok", "banner-err");
    box.classList.add(res.passed ? "banner-ok" : "banner-err");
    const lines = [];
    lines.push(res.passed ? "✅ 质检通过 (PASS)" : "❌ 质检未通过 (BLOCKED)");
    (res.errors || []).forEach((e) => lines.push(`• 错误: ${e}`));
    (res.warnings || []).forEach((w) => lines.push(`• 提示: ${w}`));
    box.innerHTML = lines.map((l) => `<div>${esc(l)}</div>`).join("");
  } catch (err) {
    showToast(`质检失败：${err.message}`);
  }
});

document.getElementById("btn-gl-autofix").addEventListener("click", async () => {
  try {
    const payload = {
      platform: document.getElementById("gl-platform").value,
      format_id: document.getElementById("gl-format").value.trim(),
      title: document.getElementById("gl-title").value.trim(),
      body: document.getElementById("gl-body").value.trim(),
      target_handle: document.getElementById("gl-handle").value.trim(),
      is_reply: document.getElementById("gl-is-reply").checked,
    };
    const res = await api("/api/compliance/autofix", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    document.getElementById("gl-title").value = res.title || "";
    document.getElementById("gl-body").value = res.body || "";
    const comp = res.compliance || { passed: false, errors: [], warnings: [] };
    const box = document.getElementById("gl-result");
    box.classList.remove("hidden", "banner-ok", "banner-err");
    box.classList.add(comp.passed ? "banner-ok" : "banner-err");
    const lines = [];
    lines.push(comp.passed ? "✅ 已一键净化并通过质检！" : "⚠️ 已自动清理部分违规项，请查看剩余提示：");
    (res.changes || []).forEach((c) => lines.push(`• 已修复: ${c}`));
    (comp.errors || []).forEach((e) => lines.push(`• 剩余错误: ${e}`));
    (comp.warnings || []).forEach((w) => lines.push(`• 提示: ${w}`));
    box.innerHTML = lines.map((l) => `<div>${esc(l)}</div>`).join("");
    showToast("✨ 已运行一键合规净化");
  } catch (err) {
    showToast(`净化失败：${err.message}`);
  }
});

// Policies & Notifications
function renderPolicyForm() {
  const plat = document.getElementById("pol-platform").value;
  const pol = state.policies?.[plat];
  if (!pol) return;
  document.getElementById("pol-banned-phrases").value = (pol.banned_phrases || []).join("\n");
  const extraLabel = document.getElementById("pol-extra-label");
  const extraArea = document.getElementById("pol-extra-list");
  if (plat === "xiaohongshu") {
    extraLabel.textContent = "禁用的开发黑话 (banned_jargon)";
    extraArea.value = (pol.banned_jargon || []).join("\n");
    extraArea.disabled = false;
  } else if (plat === "x") {
    extraLabel.textContent = "禁回复机器人大号 (banned_reply_accounts)";
    extraArea.value = (pol.banned_reply_accounts || []).join("\n");
    extraArea.disabled = false;
  } else {
    extraLabel.textContent = "官方强制扶持话题 (required_hashtags)";
    extraArea.value = (pol.required_hashtags || []).join("\n");
    extraArea.disabled = false;
  }
  document.getElementById("pol-max-posts").value = pol.max_daily_posts ?? 1;
  document.getElementById("pol-cooldown").value = pol.format_cooldown_window ?? 0;
  document.getElementById("pol-mode-label").textContent = `执行模式：${pol.write_mode}`;
}

document.getElementById("pol-platform").addEventListener("change", renderPolicyForm);

document.getElementById("btn-pol-save").addEventListener("click", async () => {
  try {
    const plat = document.getElementById("pol-platform").value;
    const cur = structuredClone(state.policies[plat]);
    const splitLines = (id) => document.getElementById(id).value.split("\n").map((s) => s.trim()).filter(Boolean);
    cur.banned_phrases = splitLines("pol-banned-phrases");
    if (plat === "xiaohongshu") cur.banned_jargon = splitLines("pol-extra-list");
    else if (plat === "x") cur.banned_reply_accounts = splitLines("pol-extra-list");
    else cur.required_hashtags = splitLines("pol-extra-list");
    cur.max_daily_posts = Number(document.getElementById("pol-max-posts").value || 0);
    cur.format_cooldown_window = Number(document.getElementById("pol-cooldown").value || 0);

    const res = await api(`/api/policies/${plat}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(cur),
    });
    state.policies[plat] = res.policy;
    showToast(`✅ 已保存 ${plat} 策略至 policy.json`);
  } catch (err) {
    showToast(`保存策略失败：${err.message}`);
  }
});

function renderSetupStatus() {
  const s = state.setupStatus;
  if (!s) return;
  const badge = document.getElementById("setup-config-badge");
  if (s.demo_mode) {
    badge.className = "badge badge-warn";
    badge.textContent = "DEMO 只读演示态";
  } else if (s.accounts_local_exists) {
    badge.className = "badge badge-ok";
    badge.textContent = "accounts.local.yaml 已就绪";
  } else {
    badge.className = "badge badge-warn";
    badge.textContent = "待初始化 accounts.local.yaml";
  }

  const items = [
    ["本地配置", s.accounts_local_exists, "已存在", "待生成"],
    ["无头 Chrome", s.chrome_ready, "可出图", "未找到"],
    ["Remotion 引擎", s.remotion_ready, "已安装", "未安装"],
    ["Edge-TTS 配音", s.douyin_venv_ready, "就绪", "未就绪"],
    ["本地浏览器 CLI", s.ego_browser_ready, "已就绪", "未安装"],
    ["抖音开放 CLI", s.douyin_cli_ready, "已就绪", "未安装"],
    ["推送渠道", s.notify_configured, "已配置", "未配置"],
    ["创作引擎", s.llm_configured, "BYOK+订阅", "仅订阅 $0"],
  ];
  const readinessHtml = (s.readiness || []).map((r) => `
    <div class="setup-pill" title="${esc(r.hint || "")}">
      <div class="setup-pill-title">${esc(r.label)} · <code>${esc(r.account || "-")}</code></div>
      <div class="setup-pill-state ${r.ready ? "text-ok" : "text-warn"}">${r.ready ? "✅ 发布环境就绪" : "⚠ " + esc(r.hint || "待检查")}</div>
    </div>
  `).join("");
  document.getElementById("setup-pills").innerHTML = items.map(([label, ok, yesTxt, noTxt]) => `
    <div class="setup-pill">
      <div class="setup-pill-title">${label}</div>
      <div class="setup-pill-state ${ok ? "text-ok" : "text-warn"}">${ok ? "✅ " + yesTxt : "○ " + noTxt}</div>
    </div>
  `).join("") + readinessHtml;

  const acc = s.accounts || {};
  document.getElementById("acc-browser-profile").value = acc.browser_profile || "Profile 2";
  document.getElementById("acc-x-handle").value = acc.x_handle || "";
  document.getElementById("acc-xhs-name").value = acc.xhs_name || "";
  document.getElementById("acc-douyin-name").value = acc.douyin_name || "";
}

document.getElementById("btn-acc-save").addEventListener("click", async () => {
  try {
    const res = await api("/api/accounts/config", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        browser_profile: document.getElementById("acc-browser-profile").value.trim(),
        x_handle: document.getElementById("acc-x-handle").value.trim(),
        xhs_name: document.getElementById("acc-xhs-name").value.trim(),
        douyin_name: document.getElementById("acc-douyin-name").value.trim(),
      }),
    });
    state.setupStatus = res.setup;
    renderSetupStatus();
    showToast("✅ 账号配置已保存到 config/accounts.local.yaml");
  } catch (err) {
    showToast(`保存失败：${err.message}`);
  }
});

function renderNotifyStatus(status) {
  state.notifyStatus = status;
  const ch = status.channels || {};
  document.getElementById("not-enabled").checked = Boolean(status.enabled);
  const setMaskedPh = (id, info, fallback) => {
    const el = document.getElementById(id);
    if (!el) return;
    el.placeholder = info?.masked?.length
      ? `已配置 ${info.masked.join(", ")}（留空保持不变）`
      : fallback;
  };
  setMaskedPh("not-feishu-url", ch.feishu, "https://open.feishu.cn/open-apis/bot/v2/hook/...");
  setMaskedPh("not-wework-url", ch.wework, "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=...");
  setMaskedPh("not-tg-token", ch.telegram, "123456:ABC...");
  setMaskedPh("not-tg-chat", ch.telegram, "-100123456789");
  setMaskedPh("not-ding-url", ch.dingtalk, "https://oapi.dingtalk.com/robot/send?access_token=...");

  const list = [
    ["feishu", "Feishu / Lark", ch.feishu],
    ["wework", "企业微信 WeWork", ch.wework],
    ["telegram", "Telegram Bot", ch.telegram],
    ["dingtalk", "钉钉 DingTalk", ch.dingtalk],
  ];
  document.getElementById("notify-channels").innerHTML = list.map(([key, label, info]) => `
    <div class="channel-card">
      <div class="safety-top">
        <span>${label}</span>
        <span class="badge ${info?.configured ? "badge-ok" : "badge-warn"}">${info?.configured ? `已配置 (${info.count})` : "未配置"}</span>
      </div>
      <div class="safety-desc">
        ${info?.masked?.length ? `脱敏尾号：<code>${esc(info.masked.join(", "))}</code>` : "可直接在下方填写或通过环境变量注入"}
      </div>
      <div class="btn-row" style="margin-top:8px;">
        <button type="button" class="btn btn-ghost not-ch-test" data-ch="${key}" style="padding:3px 8px; font-size:11px;">⚡ 单测连通</button>
        ${info?.configured ? `<button type="button" class="btn btn-ghost not-ch-clear" data-ch="${key}" style="padding:3px 8px; font-size:11px;" title="清除该渠道已保存密钥">🧹 清除</button>` : ""}
      </div>
    </div>
  `).join("");

  const histEl = document.getElementById("notify-history-list");
  if (histEl) {
    const hist = status.history || [];
    histEl.innerHTML = hist.length
      ? hist.map((h) => {
          const stCls = h.status === "ok" ? "badge-ok" : h.status === "dry_run" ? "badge-info" : "badge-err";
          return `
            <div class="task-row">
              <div>
                <span class="badge">${esc(h.channel)}</span>
                <strong>${esc(h.title)}</strong>
                <span class="text-muted"> · ${esc((h.sent_at || "").replace("T", " ").slice(0, 19))}</span>
              </div>
              <span class="badge ${stCls}">${esc(h.status)}${h.detail ? ` (${esc(h.detail)})` : ""}</span>
            </div>
          `;
        }).join("")
      : `<div class="empty-state">暂无推送审计记录，点击上方测试按钮或从创作台推送后将自动记录</div>`;
  }
}

document.getElementById("notify-channels")?.addEventListener("click", async (e) => {
  const testBtn = e.target.closest(".not-ch-test");
  if (testBtn) {
    const ch = testBtn.dataset.ch;
    testBtn.disabled = true;
    testBtn.textContent = "检测中...";
    try {
      const res = await api("/api/notify/test-channel", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ channel: ch, dry_run: false }),
      });
      const pre = document.getElementById("not-output");
      if (pre) {
        pre.classList.remove("hidden");
        pre.textContent = JSON.stringify(res, null, 2);
      }
      await refreshNotifyAudit();
      if (res.skipped_disabled) {
        showToast("⚠️ 推送开关已关闭：请先勾选启用多渠道推送通知并保存");
      } else if (res.ok) {
        const ms = res.results?.[0]?.latency_ms;
        showToast(`✅ ${ch} 连通正常${ms !== undefined ? ` (${ms}ms)` : ""}`);
      } else {
        const errTxt = res.results?.[0]?.error || res.results?.[0]?.response || "未配置或请求失败";
        showToast(`⚠️ ${ch} 检测未通过：${errTxt}`);
      }
    } catch (err) {
      showToast(`检测失败：${err.message}`);
    } finally {
      testBtn.disabled = false;
      testBtn.textContent = "⚡ 单测连通";
    }
    return;
  }

  const clearBtn = e.target.closest(".not-ch-clear");
  if (clearBtn) {
    const ch = clearBtn.dataset.ch;
    if (!window.confirm(`确定清除 ${ch} 已保存的 Webhook / Token 吗？`)) return;
    try {
      const res = await api("/api/notify/config", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ clear_channels: [ch] }),
      });
      renderNotifyStatus(res.status);
      const setupRes = await api("/api/setup/status");
      state.setupStatus = setupRes;
      renderSetupStatus();
      showToast(`🧹 已清除 ${ch} 推送密钥`);
    } catch (err) {
      showToast(`清除失败：${err.message}`);
    }
  }
});

document.getElementById("btn-not-save").addEventListener("click", async () => {
  try {
    const res = await api("/api/notify/config", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        enabled: document.getElementById("not-enabled").checked,
        feishu_webhook: document.getElementById("not-feishu-url").value.trim(),
        wework_webhook: document.getElementById("not-wework-url").value.trim(),
        telegram_bot_token: document.getElementById("not-tg-token").value.trim(),
        telegram_chat_id: document.getElementById("not-tg-chat").value.trim(),
        dingtalk_webhook: document.getElementById("not-ding-url").value.trim(),
      }),
    });
    ["not-feishu-url", "not-wework-url", "not-tg-token", "not-tg-chat", "not-ding-url"].forEach((id) => {
      document.getElementById(id).value = "";
    });
    renderNotifyStatus(res.status);
    const setupRes = await api("/api/setup/status");
    state.setupStatus = setupRes;
    renderSetupStatus();
    showToast("✅ 推送配置已安全写入 accounts.local.yaml");
  } catch (err) {
    showToast(`保存失败：${err.message}`);
  }
});

async function sendTestNotification(dryRun) {
  try {
    const res = await api("/api/notify/send", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        title: document.getElementById("not-title").value.trim(),
        body: document.getElementById("not-body").value.trim(),
        dry_run: dryRun,
      }),
    });
    const pre = document.getElementById("not-output");
    pre.classList.remove("hidden");
    pre.textContent = JSON.stringify(res, null, 2);
    await refreshNotifyAudit();
    if (dryRun) {
      showToast("Dry-Run 预览已生成");
    } else if (res.skipped_disabled) {
      showToast("⚠️ 推送开关已关闭：请勾选上方「启用 Webhook 通知开关」并保存");
    } else {
      showToast("推送请求已发出");
    }
  } catch (err) {
    showToast(`推送失败：${err.message}`);
  }
}

document.getElementById("btn-not-dry").addEventListener("click", () => sendTestNotification(true));
document.getElementById("btn-not-send").addEventListener("click", () => sendTestNotification(false));

// Dual-Engine Creator Studio
function renderLlmStatus() {
  const s = state.llmStatus;
  if (!s) return;
  const badge = document.getElementById("llm-status-badge");
  const crBadge = document.getElementById("creator-llm-badge");
  if (s.configured) {
    badge.className = "badge badge-ok";
    badge.textContent = `已配置 (${s.provider_preset} · ${s.model})`;
    crBadge.className = "badge badge-ok";
    crBadge.textContent = `双引擎就绪：订阅 $0 + BYOK (${s.model})`;
  } else {
    badge.className = "badge badge-warn";
    badge.textContent = "未配置 Key";
    crBadge.className = "badge badge-warn";
    crBadge.textContent = "BYOK 未配置（可用订阅模式 $0）";
  }
  document.getElementById("llm-preset").value = s.provider_preset || "deepseek";
  document.getElementById("llm-model").value = s.model || "";
  document.getElementById("llm-base-url").value = s.base_url || "";
  document.getElementById("llm-masked-note").textContent = s.masked_key
    ? `当前已存 Key：${s.masked_key}${s.env_override ? "（环境变量优先）" : ""}`
    : "未保存 API Key";
  const clearLlmBtn = document.getElementById("btn-llm-clear");
  if (clearLlmBtn) {
    clearLlmBtn.classList.toggle("hidden", !s.configured || Boolean(s.env_override));
  }
  if (!state.creatorEngineAutoSet) {
    state.creatorEngine = s.configured && !state.overview?.demo_mode ? "api" : "brief";
    state.creatorEngineAutoSet = true;
  }
  updateCreatorModeUI();
}

function updateCreatorModeUI() {
  const mode = state.creatorEngine === "api" ? "api" : "brief";
  document.querySelectorAll("#cr-mode-pills .pill").forEach((el) => {
    el.classList.toggle("active", el.dataset.engine === mode);
  });
  const btn = document.getElementById("btn-cr-run");
  if (btn && !btn.disabled) {
    btn.textContent = mode === "api" ? "⚡ API 一键生成三端内容" : "🤖 生成订阅制任务单 ($0)";
  }
}

document.getElementById("cr-mode-pills")?.addEventListener("click", (e) => {
  const pill = e.target.closest(".pill");
  if (!pill) return;
  state.creatorEngine = pill.dataset.engine === "api" ? "api" : "brief";
  updateCreatorModeUI();
});

document.getElementById("llm-preset").addEventListener("change", (e) => {
  const preset = state.llmStatus?.presets?.[e.target.value];
  if (!preset) return;
  if (preset.base_url) document.getElementById("llm-base-url").value = preset.base_url;
  if (preset.model) document.getElementById("llm-model").value = preset.model;
});

document.getElementById("btn-llm-clear")?.addEventListener("click", async () => {
  if (!window.confirm("确定清除本地保存的 BYOK API Key 并切回零成本订阅模式吗？")) return;
  try {
    const res = await api("/api/llm/config", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        provider_preset: document.getElementById("llm-preset").value,
        base_url: document.getElementById("llm-base-url").value.trim(),
        model: document.getElementById("llm-model").value.trim(),
        clear_key: true,
      }),
    });
    state.llmStatus = res.status;
    state.creatorEngine = "brief";
    renderLlmStatus();
    const setupRes = await api("/api/setup/status");
    state.setupStatus = setupRes;
    renderSetupStatus();
    showToast("🧹 已清除 BYOK API Key（保留 $0 订阅制模式）");
  } catch (err) {
    showToast(`清除失败：${err.message}`);
  }
});

document.getElementById("btn-llm-save").addEventListener("click", async () => {
  try {
    const res = await api("/api/llm/config", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        provider_preset: document.getElementById("llm-preset").value,
        base_url: document.getElementById("llm-base-url").value.trim(),
        model: document.getElementById("llm-model").value.trim(),
        api_key: document.getElementById("llm-api-key").value.trim(),
      }),
    });
    state.llmStatus = res.status;
    document.getElementById("llm-api-key").value = "";
    renderLlmStatus();
    showToast("✅ 模型配置已保存到 accounts.local.yaml");
  } catch (err) {
    showToast(`保存模型配置失败：${err.message}`);
  }
});

function getSelectedCreatorPlatforms() {
  return [...document.querySelectorAll(".cr-plat:checked")].map((el) => el.value);
}

function updateCreatorStepper(task) {
  const steps = document.querySelectorAll("#cr-stepper .cr-step");
  if (!steps.length) return;
  const hasTask = Boolean(task);
  const hasBundle = Boolean(task && task.bundle);
  steps.forEach((el) => {
    const idx = Number(el.dataset.step);
    el.classList.remove("active", "done");
    if (!hasTask) {
      if (idx === 1) el.classList.add("active");
    } else if (!hasBundle) {
      if (idx === 1) el.classList.add("done");
      if (idx === 2) el.classList.add("active");
    } else {
      if (idx <= 2) el.classList.add("done");
      if (idx === 3) el.classList.add("active");
    }
  });
}

function renderCreatorTask(task) {
  state.currentTask = task;
  updateCreatorStepper(task);
  if (!task) {
    document.getElementById("cr-brief-card").classList.add("hidden");
    document.getElementById("cr-results-wrap").classList.add("hidden");
    document.getElementById("cr-task-id").textContent = "";
    document.getElementById("cr-brief-pre").textContent = "";
    document.getElementById("cr-import-json").value = "";
    return;
  }
  document.getElementById("cr-brief-card").classList.remove("hidden");
  document.getElementById("cr-task-id").textContent = task.task_id;
  document.getElementById("cr-brief-pre").textContent = task.prompt_md || "";
  document.getElementById("cr-import-json").value = task.bundle ? JSON.stringify(task.bundle, null, 2) : "";

  const briefDetails = document.getElementById("cr-brief-details");
  if (briefDetails) {
    briefDetails.open = !Boolean(task.bundle);
  }

  const wrap = document.getElementById("cr-results-wrap");
  if (!task.bundle) {
    wrap.classList.add("hidden");
    return;
  }
  wrap.classList.remove("hidden");
  const comp = task.compliance || { all_passed: false, platforms: {} };
  document.getElementById("cr-results-meta").textContent = `任务 ${task.task_id} · 模式 ${task.mode} · 整体合规：${comp.all_passed ? "✅ 全部通过" : "⚠️ 存在待修正项"}`;

  const autofixBtn = document.getElementById("btn-cr-autofix");
  if (autofixBtn) {
    autofixBtn.className = comp.all_passed ? "btn btn-secondary" : "btn btn-primary";
    autofixBtn.textContent = comp.all_passed ? "✨ 合规复查与净化" : "✨ 一键合规净化三端（建议先点）";
  }

  const cards = [];
  if (task.bundle.x) {
    const x = task.bundle.x;
    const c = comp.platforms?.x || { passed: true, errors: [] };
    cards.push(`
      <div class="creator-card">
        <div class="safety-top">
          <span>X (Twitter)</span>
          <span class="badge ${c.passed ? "badge-ok" : "badge-err"}">${c.passed ? "合规通过" : "拦截"}</span>
        </div>
        <div class="text-muted">卡片标题：${esc(x.card_headline || "-")}</div>
        <div class="creator-card-body">${esc(x.main_post || "")}</div>
        <div class="text-muted">同行回复角度：${esc(x.reply_angle || "-")}</div>
        ${(c.errors || []).map((e) => `<div class="badge badge-err">${esc(e)}</div>`).join("")}
      </div>
    `);
  }
  if (task.bundle.xiaohongshu) {
    const r = task.bundle.xiaohongshu;
    const c = comp.platforms?.xiaohongshu || { passed: true, errors: [] };
    cards.push(`
      <div class="creator-card">
        <div class="safety-top">
          <span>小红书 · <code>${esc(r.format_id || "")}</code></span>
          <span class="badge ${c.passed ? "badge-ok" : "badge-err"}">${c.passed ? "合规通过" : "拦截"}</span>
        </div>
        <strong>${esc(r.title || "")}</strong>
        <div class="creator-card-body">${esc(r.body || "")}\n\n${esc((r.hashtags || []).join(" "))}</div>
        <div class="text-muted">画面大纲：${esc((r.slide_outline || []).join(" → "))}</div>
        ${(c.errors || []).map((e) => `<div class="badge badge-err">${esc(e)}</div>`).join("")}
      </div>
    `);
  }
  if (task.bundle.douyin) {
    const dy = task.bundle.douyin;
    const c = comp.platforms?.douyin || { passed: true, errors: [] };
    const beatsText = (dy.beats || []).map((b) => `[${b.id}] ${b.headline || ""}: ${b.narration || ""}`).join("\n");
    cards.push(`
      <div class="creator-card">
        <div class="safety-top">
          <span>抖音 · ${esc(dy.voice || "TTS")}</span>
          <span class="badge ${c.passed ? "badge-ok" : "badge-err"}">${c.passed ? "合规通过" : "拦截"}</span>
        </div>
        <strong>${esc(dy.title || "")}</strong>
        <div class="text-muted">2秒钩子：${esc(dy.hook_2s || "-")}</div>
        <div class="creator-card-body">${esc(beatsText || "")}\n\n结尾站队：${esc(dy.debate_cta || "")}</div>
        ${(c.errors || []).map((e) => `<div class="badge badge-err">${esc(e)}</div>`).join("")}
      </div>
    `);
  }
  document.getElementById("cr-results-grid").innerHTML = cards.join("");
}

function renderTasksList() {
  const list = state.tasks || [];
  const countEl = document.getElementById("cr-tasks-count");
  if (countEl) countEl.textContent = String(list.length);
  document.getElementById("cr-tasks-list").innerHTML = list.length
    ? list.map((t) => `
        <div class="task-row" data-tid="${esc(t.task_id)}">
          <div>
            <strong>${esc(t.topic || t.task_id)}</strong>
            <span class="text-muted"> · ${esc(t.task_id)} · ${esc(t.mode)}</span>
          </div>
          <div class="btn-row">
            <span class="badge ${t.bundle ? (t.compliance?.all_passed ? "badge-ok" : "badge-warn") : "badge-info"}">
              ${t.bundle ? (t.compliance?.all_passed ? "已生成且全通过" : "已生成待修") : "待回传 JSON"}
            </span>
            <button type="button" class="btn btn-ghost task-del-btn" data-tid="${esc(t.task_id)}" style="padding:3px 7px; font-size:11px;" title="删除此历史任务">🗑</button>
          </div>
        </div>
      `).join("")
    : `<div class="empty-state">暂无创作任务，在上方输入热点即可开始</div>`;
}

document.getElementById("btn-cr-toggle-history")?.addEventListener("click", () => {
  document.getElementById("cr-history-drawer")?.classList.toggle("hidden");
});

document.getElementById("cr-tasks-list").addEventListener("click", async (e) => {
  const delBtn = e.target.closest(".task-del-btn");
  if (delBtn) {
    e.stopPropagation();
    const tid = delBtn.dataset.tid;
    if (!tid || !window.confirm(`确定删除创作任务「${tid}」吗？`)) return;
    try {
      await api("/api/tasks/delete", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ task_id: tid }),
      });
      if (state.currentTask?.task_id === tid) {
        state.currentTask = null;
      }
      state.tasks = (await api("/api/tasks")).tasks || [];
      renderTasksList();
      if (!state.currentTask) {
        renderCreatorTask(state.tasks[0] || null);
      }
      showToast(`🗑 已删除任务 ${tid}`);
    } catch (err) {
      showToast(`删除失败：${err.message}`);
    }
    return;
  }
  const row = e.target.closest(".task-row");
  if (!row) return;
  const t = (state.tasks || []).find((x) => x.task_id === row.dataset.tid);
  if (t) {
    document.getElementById("cr-topic").value = t.topic || "";
    document.getElementById("cr-angle").value = t.angle || "";
    renderCreatorTask(t);
    document.getElementById("cr-history-drawer")?.classList.add("hidden");
  }
});

document.getElementById("btn-cr-run").addEventListener("click", async () => {
  const topic = document.getElementById("cr-topic").value.trim();
  if (!topic) return showToast("请先输入核心热点主题");
  const angle = document.getElementById("cr-angle").value.trim();
  const platforms = getSelectedCreatorPlatforms();
  if (state.creatorEngine === "api") {
    const btn = document.getElementById("btn-cr-run");
    btn.disabled = true;
    btn.textContent = "模型生成与质检中...";
    try {
      const task = await api("/api/router/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ topic, angle, platforms, auto_repair: true }),
      });
      renderCreatorTask(task);
      state.tasks = (await api("/api/tasks")).tasks || [];
      renderTasksList();
      showToast("✅ BYOK API 已生成三平台方案");
    } catch (err) {
      showToast(`⚠️ ${err.message}`);
    } finally {
      btn.disabled = false;
      updateCreatorModeUI();
    }
    return;
  }

  try {
    const task = await api("/api/router/brief", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ topic, angle, platforms }),
    });
    renderCreatorTask(task);
    state.tasks = (await api("/api/tasks")).tasks || [];
    renderTasksList();
    showToast("✅ 已生成零成本订阅制任务单，请复制发给 Agent");
  } catch (err) {
    showToast(`生成失败：${err.message}`);
  }
});

document.getElementById("btn-cr-copy-brief").addEventListener("click", async () => {
  const text = state.currentTask?.prompt_md || "";
  if (!text) return showToast("请先生成任务单");
  try {
    await copyToClipboard(text);
    showToast("✅ 已复制完整任务单，可直接发给 Antigravity / Claude");
  } catch (err) {
    showToast(`复制失败：${err.message}`);
  }
});

document.getElementById("btn-cr-import").addEventListener("click", async () => {
  const taskId = state.currentTask?.task_id;
  const raw = document.getElementById("cr-import-json").value.trim();
  if (!taskId || !raw) return showToast("请先粘贴 Agent 返回的 JSON");
  try {
    const task = await api("/api/router/import-result", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ task_id: taskId, raw_json: raw }),
    });
    renderCreatorTask(task);
    state.tasks = (await api("/api/tasks")).tasks || [];
    renderTasksList();
    showToast(task.compliance?.all_passed ? "✅ 三平台全部通过合规质检" : "⚠️ 已渲染结果，请查看红色拦截提示");
  } catch (err) {
    showToast(`解析失败：${err.message}`);
  }
});

document.getElementById("btn-cr-autofix")?.addEventListener("click", async () => {
  const taskId = state.currentTask?.task_id;
  if (!taskId) return showToast("请先创建或导入生成任务");
  try {
    const res = await api("/api/router/autofix-task", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ task_id: taskId }),
    });
    renderCreatorTask(res.task || res);
    showToast(res.compliance?.all_passed ? "✨ 已自动净化三端文案，合规全部通过" : "✨ 已净化敏感词，请复核剩余长度或规则提示");
  } catch (err) {
    showToast(`净化失败：${err.message}`);
  }
});

document.getElementById("btn-cr-apply-presets")?.addEventListener("click", async () => {
  const taskId = state.currentTask?.task_id;
  if (!taskId) return showToast("请先创建或导入生成任务");
  const xPreset = document.getElementById("cr-x-preset")?.value || "";
  const xhsPreset = document.getElementById("cr-xhs-preset")?.value || "";
  if (!xPreset && !xhsPreset) return showToast("请先至少选择一个 X 或小红书品牌预设");
  try {
    const task = await api("/api/router/apply-presets", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ task_id: taskId, x_preset: xPreset, xhs_preset: xhsPreset }),
    });
    renderCreatorTask(task);
    showToast("🎨 已将品牌预设绑定到当前三端文案");
  } catch (err) {
    showToast(`套用预设失败：${err.message}`);
  }
});

document.getElementById("btn-cr-schedule-all")?.addEventListener("click", async () => {
  const taskId = state.currentTask?.task_id;
  if (!taskId) return showToast("请先创建或导入生成任务");
  const schedInput = document.getElementById("cr-schedule-date");
  const schedDate = (schedInput?.value || new Date().toISOString().slice(0, 10)).trim();
  try {
    const res = await api("/api/router/schedule-task", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ task_id: taskId, scheduled_date: schedDate }),
    });
    await loadCalendar();
    showToast(`📅 已将 ${(res.created || []).length} 条内容排期到 ${res.scheduled_date}`);
  } catch (err) {
    showToast(`排期失败：${err.message}`);
  }
});

document.getElementById("btn-cr-dispatch-render").addEventListener("click", async () => {
  if (!state.currentTask?.task_id) return;
  const btn = document.getElementById("btn-cr-dispatch-render");
  btn.disabled = true;
  btn.textContent = "⏳ 正在分发并渲染三端视觉资产...";
  try {
    const res = await api("/api/router/dispatch-all", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        task_id: state.currentTask.task_id,
        x_preset: document.getElementById("cr-x-preset")?.value || "",
        xhs_preset: document.getElementById("cr-xhs-preset")?.value || "",
        auto_render: true,
        render_douyin: true,
      }),
    });
    if (res.dispatched?.douyin_episode) {
      state.selectedEp = res.dispatched.douyin_episode;
    }
    await loadAll();
    switchView("studio");
    if (res.rendered?.douyin_job_id) {
      pollDouyinRenderJob(res.rendered.douyin_job_id);
    }
    showToast(`🎨 X/小红书已出图，抖音 ${res.dispatched?.douyin_episode || ""} 后台出片中`);
  } catch (err) {
    showToast(`⚠️ 自动出图/出片失败：${err.message}`);
  } finally {
    btn.disabled = false;
    btn.textContent = "🎨 导入工坊并自动出图/出片";
  }
});

document.getElementById("btn-cr-dispatch-all").addEventListener("click", async () => {
  if (!state.currentTask?.task_id) return;
  try {
    const res = await api("/api/router/dispatch-all", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        task_id: state.currentTask.task_id,
        x_preset: document.getElementById("cr-x-preset")?.value || "",
        xhs_preset: document.getElementById("cr-xhs-preset")?.value || "",
      }),
    });
    if (res.dispatched?.douyin_episode) {
      state.selectedEp = res.dispatched.douyin_episode;
    }
    await loadAll();
    switchView("studio");
    showToast(`🚀 已导入三平台审阅工坊（抖音新期次 ${res.dispatched?.douyin_episode || "-"}）`);
  } catch (err) {
    showToast(`⚠️ 导入失败：${err.message}`);
  }
});

document.getElementById("btn-cr-apply-x").addEventListener("click", async () => {
  if (!state.currentTask?.task_id) return;
  try {
    await api("/api/router/apply-x-draft", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ task_id: state.currentTask.task_id }),
    });
    await loadAll();
    showToast("✅ 已写入 runtime/x/daily_drafts.md");
  } catch (err) {
    showToast(`写入失败：${err.message}`);
  }
});

document.getElementById("btn-cr-push").addEventListener("click", async () => {
  if (!state.currentTask?.bundle) return showToast("请先生成或导入三平台成品");
  const body = JSON.stringify(state.currentTask.bundle, null, 2);
  try {
    const res = await api("/api/notify/send", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        title: `[social-ops-agent] 一鱼三吃成品：${state.currentTask.topic}`,
        body,
        dry_run: false,
      }),
    });
    await refreshNotifyAudit();
    showPushOutcomeToast(res);
  } catch (err) {
    showToast(`推送失败：${err.message}`);
  }
});

// Calendar & Export
async function loadCalendar() {
  const qs = new URLSearchParams({ month: state.calMonth });
  if (state.calPlat !== "all") qs.set("platform", state.calPlat);
  state.calendar = await api(`/api/calendar?${qs.toString()}`);
  renderCalendar();
}

function shiftCalMonth(delta) {
  const [y, m] = state.calMonth.split("-").map(Number);
  const dt = new Date(y, m - 1 + delta, 1);
  state.calMonth = `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}`;
  loadCalendar().catch((err) => showToast(err.message));
}

function renderCalendar() {
  const data = state.calendar || { month: state.calMonth, items: [] };
  const items = data.items || [];
  document.getElementById("cal-month-label").textContent = state.calMonth;

  const [yr, mo] = state.calMonth.split("-").map(Number);
  const daysInMonth = new Date(yr, mo, 0).getDate();
  const platSuffix = state.calPlat !== "all" ? `&platform=${encodeURIComponent(state.calPlat)}` : "";
  const monthOnlyEl = document.getElementById("cal-export-month-only");
  const dateSuffix = monthOnlyEl && monthOnlyEl.checked
    ? `&start=${state.calMonth}-01&end=${state.calMonth}-${String(daysInMonth).padStart(2, "0")}`
    : "";
  document.getElementById("btn-export-md").href = `/api/export/report?format=md${platSuffix}${dateSuffix}`;
  document.getElementById("btn-export-csv").href = `/api/export/report?format=csv${platSuffix}${dateSuffix}`;

  const byDate = {};
  items.forEach((it) => {
    const dk = it.date_key || "";
    if (!dk) return;
    byDate[dk] = byDate[dk] || [];
    byDate[dk].push(it);
  });

  const first = new Date(yr, mo - 1, 1);
  const lead = (first.getDay() + 6) % 7;
  const totalCells = Math.ceil((lead + daysInMonth) / 7) * 7;
  const todayStr = new Date().toISOString().slice(0, 10);

  const dows = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
    .map((d) => `<div class="cal-dow">${d}</div>`)
    .join("");

  const cells = [];
  for (let i = 0; i < totalCells; i++) {
    const dayOffset = i - lead + 1;
    const cellDate = new Date(yr, mo - 1, dayOffset);
    const dk = `${cellDate.getFullYear()}-${String(cellDate.getMonth() + 1).padStart(2, "0")}-${String(cellDate.getDate()).padStart(2, "0")}`;
    const isOutside = cellDate.getMonth() !== mo - 1;
    const isToday = dk === todayStr;
    const dayItems = byDate[dk] || [];
    const chips = dayItems.slice(0, 3).map((it) => {
      const isOverdue = it.status === "scheduled" && dk < todayStr;
      return `
      <div class="cal-chip chip-${esc(it.platform)}${isOverdue ? " is-overdue" : ""}" data-id="${it.id}" title="${esc(it.title)} (${esc(it.status)}${isOverdue ? " · 已逾期" : ""}) — 点击编辑">
        <span class="cal-dot dot-${esc(it.status || "draft")}"></span>${isOverdue ? "⚠ " : ""}${esc(it.title)}
      </div>
    `;
    }).join("") + (dayItems.length > 3 ? `<div class="text-muted" style="font-size:10px;">+${dayItems.length - 3} 更多</div>` : "");
    cells.push(`
      <div class="cal-cell${isOutside ? " is-outside" : ""}${isToday ? " is-today" : ""}" data-date="${dk}" title="点击添加 ${dk} 排期">
        <div class="cal-day-num"><span>${cellDate.getDate()}</span><span>${dayItems.length ? `${dayItems.length}条` : ""}</span></div>
        ${chips}
      </div>
    `);
  }
  const monthGrid = document.getElementById("cal-grid");
  const weekGrid = document.getElementById("cal-week-grid");
  const agendaWrap = document.getElementById("cal-agenda-wrap");
  monthGrid.innerHTML = dows + cells.join("");

  // Week View (7 days from Monday of current/offset week)
  const refNow = new Date();
  const mondayShift = (refNow.getDay() + 6) % 7;
  const weekStart = new Date(refNow.getFullYear(), refNow.getMonth(), refNow.getDate() - mondayShift + (state.calWeekOffset || 0) * 7);
  const weekDays = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"];
  const weekCols = [];
  for (let d = 0; d < 7; d++) {
    const dt = new Date(weekStart.getFullYear(), weekStart.getMonth(), weekStart.getDate() + d);
    const dk = `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}-${String(dt.getDate()).padStart(2, "0")}`;
    const dayItems = byDate[dk] || [];
    const chips = dayItems.map((it) => {
      const isOverdue = it.status === "scheduled" && dk < todayStr;
      return `<div class="cal-chip chip-${esc(it.platform)}${isOverdue ? " is-overdue" : ""}" data-id="${it.id}" style="margin-top:6px;">
        <span class="cal-dot dot-${esc(it.status || "draft")}"></span>${isOverdue ? "⚠ " : ""}${esc(it.title)}
      </div>`;
    }).join("") || `<div class="text-muted" style="font-size:11px;margin-top:10px;">点击新增排期</div>`;
    weekCols.push(`
      <div class="cal-week-col${dk === todayStr ? " is-today" : ""}" data-date="${dk}">
        <div class="cal-day-num"><strong>${weekDays[d]} ${dk.slice(5)}</strong><span>${dayItems.length ? `${dayItems.length}条` : ""}</span></div>
        ${chips}
      </div>
    `);
  }
  if (weekGrid) weekGrid.innerHTML = weekCols.join("");

  // Agenda View (Overdue -> Upcoming 7d -> Draft/Unassigned)
  if (agendaWrap) {
    const plus7 = new Date(refNow.getFullYear(), refNow.getMonth(), refNow.getDate() + 7).toISOString().slice(0, 10);
    const overdueItems = items.filter((it) => it.status === "scheduled" && it.date_key && it.date_key < todayStr);
    const nearItems = items.filter((it) => it.status === "scheduled" && it.date_key && it.date_key >= todayStr && it.date_key <= plus7);
    const draftItems = items.filter((it) => it.status === "draft" || !it.date_key);
    const renderAgendaGroup = (title, badgeCls, list, emptyMsg) => `
      <div class="cal-agenda-group">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
          <strong>${title}</strong>
          <span class="badge ${badgeCls}">${list.length} 条</span>
        </div>
        ${list.length ? list.map((it) => `
          <div class="cal-agenda-row">
            <div style="display:flex;align-items:center;gap:8px;">
              <input type="checkbox" class="cal-row-check" data-id="${it.id}" ${state.calSelectedIds.includes(Number(it.id)) ? "checked" : ""} />
              <span class="badge chip-${esc(it.platform)}">${esc(it.platform)}</span>
              <code>${esc(it.date_key || "未定日期")}</code>
              <strong>${esc(it.title || "")}</strong>
            </div>
            <div class="btn-row">
              <button class="btn btn-ghost cal-act-edit" data-id="${it.id}">✏️ 编辑</button>
              ${it.status !== "published" ? `<button class="btn btn-ghost cal-act-pub" data-id="${it.id}">✅ 已发布</button>` : ""}
            </div>
          </div>
        `).join("") : `<div class="text-muted" style="font-size:12px;">${emptyMsg}</div>`}
      </div>
    `;
    agendaWrap.innerHTML =
      renderAgendaGroup("🔴 已逾期排期（建议优先处理或批量顺延）", overdueItems.length ? "badge-err" : "badge-ok", overdueItems, "暂无逾期排期") +
      renderAgendaGroup("🟡 今日与未来 7 天执行清单", "badge-warn", nearItems, "未来 7 天暂无待发排期") +
      renderAgendaGroup("📝 草稿与未定日期条目", "badge-info", draftItems, "暂无未排期草稿");
  }

  monthGrid.classList.toggle("hidden", state.calView !== "month");
  weekGrid?.classList.toggle("hidden", state.calView !== "week");
  agendaWrap?.classList.toggle("hidden", state.calView !== "agenda");

  document.getElementById("cal-table-body").innerHTML = items.map((it) => {
    const isOverdue = it.status === "scheduled" && it.date_key && it.date_key < todayStr;
    const canSelect = it.status !== "published";
    const checked = state.calSelectedIds.includes(Number(it.id));
    return `
    <tr>
      <td>${canSelect ? `<input type="checkbox" class="cal-row-check" data-id="${it.id}" ${checked ? "checked" : ""} />` : ""}</td>
      <td>${esc(it.date_key || it.published_at || "-")} ${isOverdue ? '<span class="badge badge-err">逾期</span>' : ""}</td>
      <td><span class="badge chip-${esc(it.platform)}">${esc(it.platform)}</span></td>
      <td><span class="badge ${it.status === "published" ? "badge-ok" : it.status === "scheduled" ? "badge-warn" : ""}">${esc(it.status || "-")}</span></td>
      <td><code>${esc(it.format_id || "-")}</code></td>
      <td>${esc(it.title || "")}</td>
      <td>${it.views ?? 0} / ${it.likes ?? 0} / ${it.saves ?? 0}</td>
      <td>
        <div class="btn-row">
          <button class="btn btn-ghost cal-act-edit" data-id="${it.id}" title="在线改期或补录数据">✏️</button>
          ${it.status !== "published" ? `<button class="btn btn-ghost cal-act-pub" data-id="${it.id}">✅ 已发布</button>` : ""}
          <button class="btn btn-ghost cal-act-del" data-id="${it.id}">🗑</button>
        </div>
      </td>
    </tr>
  `;
  }).join("") || `<tr><td colspan="8" class="text-muted">本月暂无记录，可点击日历格或右上角「新增排期」添加</td></tr>`;
}

function openCalendarEditForm(itemId) {
  const it = (state.calendar?.items || []).find((x) => Number(x.id) === Number(itemId));
  if (!it) return;
  document.getElementById("cal-edit-id").value = String(it.id);
  document.getElementById("cal-edit-date").value = (it.date_key || "").slice(0, 10);
  document.getElementById("cal-edit-status").value = it.status || "scheduled";
  document.getElementById("cal-edit-format").value = it.format_id || "";
  document.getElementById("cal-edit-title").value = it.title || "";
  document.getElementById("cal-edit-views").value = it.views ?? 0;
  document.getElementById("cal-edit-likes").value = it.likes ?? 0;
  document.getElementById("cal-edit-comments").value = it.comments ?? 0;
  document.getElementById("cal-edit-saves").value = it.saves ?? 0;
  document.getElementById("cal-edit-meta").textContent = `正在编辑 #${it.id} · 平台 ${it.platform}`;
  const form = document.getElementById("cal-edit-form");
  form.classList.remove("hidden");
  form.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

document.getElementById("cal-grid").addEventListener("click", (e) => {
  const chip = e.target.closest(".cal-chip");
  if (chip && chip.dataset.id) {
    e.stopPropagation();
    openCalendarEditForm(chip.dataset.id);
    return;
  }
  const cell = e.target.closest(".cal-cell");
  if (cell && cell.dataset.date) {
    document.getElementById("cal-add-date").value = cell.dataset.date;
    document.getElementById("cal-add-form").classList.remove("hidden");
    document.getElementById("cal-add-title")?.focus();
  }
});

document.getElementById("btn-cal-edit-cancel")?.addEventListener("click", () => {
  document.getElementById("cal-edit-form")?.classList.add("hidden");
});

document.getElementById("btn-cal-edit-save")?.addEventListener("click", async () => {
  const id = Number(document.getElementById("cal-edit-id").value);
  if (!id) return;
  try {
    await api("/api/calendar/update", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        id,
        scheduled_date: document.getElementById("cal-edit-date").value,
        status: document.getElementById("cal-edit-status").value,
        format_id: document.getElementById("cal-edit-format").value.trim(),
        title: document.getElementById("cal-edit-title").value.trim(),
        views: Number(document.getElementById("cal-edit-views").value || 0),
        likes: Number(document.getElementById("cal-edit-likes").value || 0),
        comments: Number(document.getElementById("cal-edit-comments").value || 0),
        saves: Number(document.getElementById("cal-edit-saves").value || 0),
      }),
    });
    document.getElementById("cal-edit-form")?.classList.add("hidden");
    await loadAll();
    showToast("✅ 已更新排期与归因数据");
  } catch (err) {
    showToast(`更新失败：${err.message}`);
  }
});

document.getElementById("btn-cal-prev").addEventListener("click", () => {
  if (state.calView === "week") {
    state.calWeekOffset -= 1;
    renderCalendar();
  } else {
    shiftCalMonth(-1);
  }
});
document.getElementById("btn-cal-next").addEventListener("click", () => {
  if (state.calView === "week") {
    state.calWeekOffset += 1;
    renderCalendar();
  } else {
    shiftCalMonth(1);
  }
});

document.getElementById("cal-view-pills")?.addEventListener("click", (e) => {
  const pill = e.target.closest(".pill");
  if (!pill) return;
  state.calView = pill.dataset.calview || "month";
  document.querySelectorAll("#cal-view-pills .pill").forEach((p) => p.classList.toggle("active", p === pill));
  renderCalendar();
});

document.getElementById("cal-week-grid")?.addEventListener("click", (e) => {
  const chip = e.target.closest(".cal-chip");
  if (chip && chip.dataset.id) {
    openCalendarEditForm(Number(chip.dataset.id));
    return;
  }
  const col = e.target.closest(".cal-week-col");
  if (col && col.dataset.date) {
    document.getElementById("cal-add-date").value = col.dataset.date;
    document.getElementById("cal-add-form").classList.remove("hidden");
    document.getElementById("cal-add-title").focus();
  }
});

document.getElementById("cal-agenda-wrap")?.addEventListener("click", async (e) => {
  const editBtn = e.target.closest(".cal-act-edit");
  if (editBtn) return openCalendarEditForm(Number(editBtn.dataset.id));
  const pubBtn = e.target.closest(".cal-act-pub");
  if (pubBtn) {
    try {
      await api("/api/calendar/status", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id: Number(pubBtn.dataset.id), status: "published" }),
      });
      await loadAll();
      showToast("✅ 已更新为已发布");
    } catch (err) {
      showToast(`更新失败：${err.message}`);
    }
  }
});

document.addEventListener("change", (e) => {
  if (e.target.id === "cal-select-all") {
    const checked = e.target.checked;
    const eligible = (state.calendar?.items || []).filter((it) => it.status !== "published").map((it) => Number(it.id));
    state.calSelectedIds = checked ? eligible : [];
    renderCalendar();
    return;
  }
  if (e.target.classList?.contains("cal-row-check")) {
    const id = Number(e.target.dataset.id);
    if (e.target.checked) {
      if (!state.calSelectedIds.includes(id)) state.calSelectedIds.push(id);
    } else {
      state.calSelectedIds = state.calSelectedIds.filter((x) => x !== id);
    }
  }
});

document.getElementById("btn-cal-select-overdue")?.addEventListener("click", () => {
  const todayStr = new Date().toISOString().slice(0, 10);
  state.calSelectedIds = (state.calendar?.items || [])
    .filter((it) => it.status === "scheduled" && it.date_key && it.date_key < todayStr)
    .map((it) => Number(it.id));
  renderCalendar();
  showToast(state.calSelectedIds.length ? `已选中 ${state.calSelectedIds.length} 条逾期排期` : "当前月份无逾期排期");
});

document.getElementById("btn-cal-shift-preview")?.addEventListener("click", async () => {
  const delta = Number(document.getElementById("cal-shift-days")?.value || 0);
  if (!state.calSelectedIds.length) return showToast("请先勾选至少一条未发布排期（或点「选中逾期排期」）");
  if (!delta) return showToast("请输入非 0 的顺延天数（如 +1 或 +3）");
  try {
    const res = await api("/api/calendar/batch-shift", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ item_ids: state.calSelectedIds, delta_days: delta, dry_run: true }),
    });
    state.calShiftPreview = { item_ids: [...state.calSelectedIds], delta_days: delta, changes: res.changes || [] };
    const box = document.getElementById("cal-shift-preview");
    if (!box) return;
    const rowsHtml = (res.changes || [])
      .map((c) => `<li><strong>${esc(c.title)}</strong>（${esc(c.platform)}）：<code>${esc(c.before_date)}</code> → <code>${esc(c.after_date)}</code></li>`)
      .join("");
    box.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
        <strong>📅 批量改期预览（共 ${res.shifted_count} 条，偏移 ${delta > 0 ? "+" : ""}${delta} 天）</strong>
        <div class="btn-row">
          <button id="btn-cal-shift-confirm" class="btn btn-primary" type="button">✅ 确认执行顺延</button>
          <button id="btn-cal-shift-cancel" class="btn btn-ghost" type="button">取消</button>
        </div>
      </div>
      <ul style="margin:8px 0 0 18px;font-size:12px;">${rowsHtml || "<li>无符合条件的可顺延条目</li>"}</ul>
    `;
    box.classList.remove("hidden");
  } catch (err) {
    showToast(`预览失败：${err.message}`);
  }
});

document.getElementById("cal-shift-preview")?.addEventListener("click", async (e) => {
  if (e.target.closest("#btn-cal-shift-cancel")) {
    state.calShiftPreview = null;
    document.getElementById("cal-shift-preview")?.classList.add("hidden");
    return;
  }
  if (e.target.closest("#btn-cal-shift-confirm") && state.calShiftPreview) {
    try {
      const res = await api("/api/calendar/batch-shift", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          item_ids: state.calShiftPreview.item_ids,
          delta_days: state.calShiftPreview.delta_days,
          dry_run: false,
        }),
      });
      state.calShiftPreview = null;
      state.calSelectedIds = [];
      document.getElementById("cal-shift-preview")?.classList.add("hidden");
      await loadAll();
      showToast(`✅ 已批量顺延 ${res.shifted_count} 条排期`);
    } catch (err) {
      showToast(`执行失败：${err.message}`);
    }
  }
});
document.getElementById("cal-export-month-only")?.addEventListener("change", () => renderCalendar());
document.getElementById("cal-filter-pills").addEventListener("click", (e) => {
  const pill = e.target.closest(".pill");
  if (!pill) return;
  state.calPlat = pill.dataset.plat;
  document.querySelectorAll("#cal-filter-pills .pill").forEach((el) => el.classList.toggle("active", el === pill));
  loadCalendar().catch((err) => showToast(err.message));
});
document.getElementById("btn-cal-toggle-add").addEventListener("click", () => {
  const form = document.getElementById("cal-add-form");
  form.classList.toggle("hidden");
  if (!document.getElementById("cal-add-date").value) {
    document.getElementById("cal-add-date").value = new Date().toISOString().slice(0, 10);
  }
});

document.getElementById("btn-cal-toggle-import")?.addEventListener("click", () => {
  document.getElementById("cal-import-box")?.classList.toggle("hidden");
});

async function runCalendarCsvImport(dryRun) {
  const fileInput = document.getElementById("cal-import-file");
  const file = fileInput?.files?.[0];
  if (!file) return showToast("请先选择一个平台导出的 .csv 文件");
  const platform = document.getElementById("cal-import-plat")?.value || "auto";
  const previewEl = document.getElementById("cal-import-preview");
  try {
    const csvText = await file.text();
    const res = await api("/api/metrics/import", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ platform, csv_text: csvText, dry_run: dryRun }),
    });
    if (dryRun) {
      const sample = (res.sample_rows || [])
        .slice(0, 4)
        .map((r) => `<li>[${esc(r.published_at)}] <strong>${esc(r.title)}</strong> — 浏览 ${r.views} / 赞 ${r.likes} / 藏 ${r.saves}</li>`)
        .join("");
      if (previewEl) {
        previewEl.innerHTML = `<div>已识别平台：<strong>${esc(res.platform)}</strong> · 共解析 <strong>${res.row_count}</strong> 条记录：</div><ul style="margin:6px 0 0 18px;">${sample}</ul>`;
      }
      showToast(`🧪 CSV 解析通过（${res.platform} · ${res.row_count} 条）`);
    } else {
      fileInput.value = "";
      if (previewEl) previewEl.innerHTML = "";
      document.getElementById("cal-import-box")?.classList.add("hidden");
      await loadAll();
      showToast(`✅ 已回流 ${res.row_count} 条战报（更新 ${res.updated_count} / 新增 ${res.inserted_count}）`);
    }
  } catch (err) {
    showToast(`导入失败：${err.message}`);
  }
}

document.getElementById("btn-cal-import-preview")?.addEventListener("click", () => runCalendarCsvImport(true));
document.getElementById("btn-cal-import-apply")?.addEventListener("click", () => runCalendarCsvImport(false));
document.getElementById("btn-cal-add-save").addEventListener("click", async () => {
  try {
    await api("/api/calendar/schedule", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        platform: document.getElementById("cal-add-platform").value,
        scheduled_date: document.getElementById("cal-add-date").value,
        format_id: document.getElementById("cal-add-format").value.trim(),
        title: document.getElementById("cal-add-title").value.trim(),
      }),
    });
    document.getElementById("cal-add-title").value = "";
    document.getElementById("cal-add-form").classList.add("hidden");
    await loadCalendar();
    showToast("✅ 已加入本月排期日历");
  } catch (err) {
    showToast(`添加失败：${err.message}`);
  }
});
document.getElementById("cal-table-body").addEventListener("click", async (e) => {
  const editBtn = e.target.closest(".cal-act-edit");
  if (editBtn) {
    openCalendarEditForm(editBtn.dataset.id);
    return;
  }
  const pubBtn = e.target.closest(".cal-act-pub");
  const delBtn = e.target.closest(".cal-act-del");
  try {
    if (pubBtn) {
      await api("/api/calendar/status", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id: Number(pubBtn.dataset.id), status: "published" }),
      });
      await loadCalendar();
      showToast("✅ 已标记为 published");
    } else if (delBtn) {
      await api("/api/calendar/delete", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id: Number(delBtn.dataset.id) }),
      });
      await loadCalendar();
      showToast("🗑 已删除该条排期记录");
    }
  } catch (err) {
    showToast(`操作失败：${err.message}`);
  }
});

// Workspaces & Visual Skin Swatches
function renderWorkspaces() {
  const ws = state.workspaces;
  if (!ws) return;
  const sel = document.getElementById("ws-select");
  sel.innerHTML = (ws.workspaces || []).map(
    (w) => `<option value="${esc(w.slug)}">${esc(w.name)} (${esc(w.slug)})</option>`
  ).join("");
  sel.value = ws.active || "default";
  const delBtn = document.getElementById("btn-ws-delete");
  if (delBtn) delBtn.classList.toggle("hidden", (ws.active || "default") === "default");
  const expBtn = document.getElementById("btn-ws-export");
  if (expBtn) expBtn.href = `/api/workspaces/export?slug=${encodeURIComponent(ws.active || "default")}`;
}

function renderWorkspaceSummary() {
  const box = document.getElementById("workspace-summary");
  const rows = state.workspaceSummary?.workspaces || [];
  if (!box) return;
  if (!rows.length) {
    box.innerHTML = '<div class="empty-state">暂无工作区数据</div>';
    return;
  }
  const activeSlug = state.workspaceSummary?.active || "default";
  const demoNote = state.workspaceSummary?.demo_sample
    ? '<div class="text-muted" style="margin-bottom:8px;">演示样例计数仅对应当前演示品牌，其余工作区为示例空数据。</div>'
    : "";
  box.innerHTML = `${demoNote}<table><thead><tr><th>品牌工作区</th><th>内容 / 草稿</th><th>排期（即将 / 逾期）</th><th>待审 / 待发</th><th>最近活跃</th><th>健康度与快捷处理</th></tr></thead><tbody>${rows
    .map((w) => {
      const isCur = w.slug === activeSlug;
      const overdue = Number(w.overdue_count || 0);
      const upcoming = Number(w.upcoming_count || 0);
      const lastAct = w.last_activity ? String(w.last_activity).replace("T", " ").slice(5, 16) : "—";
      const warns = Array.isArray(w.warnings) ? w.warnings : [];
      const healthHtml = warns.length
        ? `<div class="btn-row" style="gap:4px;">${warns
            .map(
              (wn) =>
                `<button type="button" class="btn btn-ghost btn-ws-health-jump" style="padding:2px 8px;font-size:11px;" data-slug="${esc(w.slug)}" data-view="${esc(wn.target_view || "overview")}">${esc(wn.label)}</button>`
            )
            .join("")}</div>`
        : '<span class="badge badge-ok">健康</span>';
      return `<tr>
        <td><strong>${esc(w.name || w.slug)}</strong> ${isCur ? '<span class="badge badge-ok">当前</span>' : ""}<div class="text-muted">${esc(w.slug)}</div></td>
        <td>${Number(w.content_count || 0)} <span class="text-muted">/ ${Number(w.draft_count || 0)} 草稿</span></td>
        <td>${upcoming} ${overdue > 0 ? `<span class="badge badge-err">${overdue} 逾期</span>` : '<span class="text-muted">/ 0 逾期</span>'}</td>
        <td>${Number(w.pending_approvals || 0)} <span class="text-muted">/ ${Number(w.pending_publish_jobs || 0)}</span></td>
        <td><span class="text-muted">${esc(lastAct)}</span></td>
        <td>${healthHtml}</td>
      </tr>`;
    })
    .join("")}</tbody></table>`;
}

document.getElementById("workspace-summary")?.addEventListener("click", async (e) => {
  const btn = e.target.closest(".btn-ws-health-jump");
  if (!btn) return;
  const slug = btn.dataset.slug;
  const targetView = btn.dataset.view || "overview";
  const activeSlug = state.workspaces?.active || "default";
  if (slug && slug !== activeSlug && !isDemoMode()) {
    if (hasStudioChanges() && !window.confirm("工坊有未保存修改，切换工作区会丢弃这些修改。继续吗？")) return;
    try {
      await api("/api/workspaces/switch", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ slug }),
      });
      discardStudioChanges();
      state.selectedEp = null;
      state.currentTask = null;
      await loadAll();
    } catch (err) {
      return showToast(`切换工作区失败：${err.message}`);
    }
  }
  switchView(targetView);
});

document.getElementById("btn-ws-delete").addEventListener("click", async () => {
  const active = state.workspaces?.active || "default";
  if (active === "default") return;
  if (!window.confirm(`确定要永久删除工作区「${active}」及其本地草稿和数据库吗？\n建议先点击「导出脱敏备份 ZIP」。`)) {
    return;
  }
  if (hasStudioChanges() && !window.confirm("工坊有未保存修改，删除工作区会丢弃这些修改。仍要继续吗？")) return;
  try {
    await api("/api/workspaces/delete", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ slug: active }),
    });
    window.SOADraftRecovery?.purgeWorkspaceSnapshots(getDraftStorage(), active);
    discardStudioChanges();
    state.selectedEp = null;
    state.currentTask = null;
    await loadAll();
    showToast(`🗑 已删除工作区 ${active} 并切回 default`);
  } catch (err) {
    showToast(`删除失败：${err.message}`);
  }
});

function renderSkinSwatches() {
  const t = state.templates;
  if (!t) return;
  const xCur = document.getElementById("x-edit-style").value || "terminal_dark";
  document.getElementById("x-skin-swatches").innerHTML = (t.x || []).map((s) => `
    <button type="button" class="skin-chip ${s.id === xCur ? "active" : ""}" data-skin-plat="x" data-skin-id="${esc(s.id)}">
      <span class="skin-dot" style="background:${esc(s.bg)}; border-color:${esc(s.accent)};"></span>
      <span>${esc(s.label)}</span>
    </button>
  `).join("");

  const xhsCur = document.getElementById("xhs-edit-format").value || "life_comic";
  document.getElementById("xhs-skin-swatches").innerHTML = (t.xiaohongshu || []).map((s) => `
    <button type="button" class="skin-chip ${s.id === xhsCur ? "active" : ""}" data-skin-plat="xiaohongshu" data-skin-id="${esc(s.id)}">
      <span class="skin-dot" style="background:${esc(s.bg)}; border-color:${esc(s.accent)};"></span>
      <span>${esc(s.label)}</span>
    </button>
  `).join("");
}

document.addEventListener("click", (e) => {
  const chip = e.target.closest(".skin-chip");
  if (!chip) return;
  const plat = chip.dataset.skinPlat;
  const id = chip.dataset.skinId;
  if (plat === "x") {
    document.getElementById("x-edit-style").value = id;
    markStudioDirty("x");
    refreshXLivePreview(false).catch(() => {});
  } else if (plat === "xiaohongshu") {
    document.getElementById("xhs-edit-format").value = id;
    markStudioDirty("xiaohongshu");
    refreshXhsLivePreview(false).catch(() => {});
  }
  renderSkinSwatches();
});

document.getElementById("x-edit-style").addEventListener("change", () => {
  renderSkinSwatches();
  refreshXLivePreview(false).catch(() => {});
});
document.getElementById("xhs-edit-format").addEventListener("change", () => {
  renderSkinSwatches();
  refreshXhsLivePreview(false).catch(() => {});
});

document.getElementById("ws-select").addEventListener("change", async (e) => {
  const slug = e.target.value;
  if (hasStudioChanges() && !window.confirm("工坊有尚未保存的修改，切换工作区会丢弃这些修改。继续切换吗？")) { renderWorkspaces(); return; }
  try {
    await api("/api/workspaces/switch", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ slug }),
    });
    discardStudioChanges();
    state.selectedEp = null;
    state.currentTask = null;
    await loadAll();
    showToast(`✅ 已切换至工作区：${slug}`);
  } catch (err) {
    renderWorkspaces();
    showToast(`切换失败：${err.message}`);
  }
});

document.getElementById("btn-ws-new").addEventListener("click", () => {
  document.getElementById("ws-create-box").classList.toggle("hidden");
  document.getElementById("ws-import-box")?.classList.add("hidden");
});

document.getElementById("btn-ws-import-toggle")?.addEventListener("click", () => {
  document.getElementById("ws-import-box")?.classList.toggle("hidden");
  document.getElementById("ws-create-box")?.classList.add("hidden");
});

document.getElementById("btn-ws-import-run")?.addEventListener("click", async () => {
  const fileInput = document.getElementById("ws-import-file");
  const file = fileInput?.files?.[0];
  if (!file) return showToast("请先选择一个脱敏工作区备份 .zip 文件");
  if (hasStudioChanges() && !window.confirm("工坊有未保存修改，恢复备份并切换工作区会丢弃这些修改。继续吗？")) return;
  const slug = document.getElementById("ws-import-slug")?.value.trim() || "";
  const overwrite = Boolean(document.getElementById("ws-import-overwrite")?.checked);
  const btn = document.getElementById("btn-ws-import-run");
  btn.disabled = true;
  btn.textContent = "恢复中...";
  try {
    const dataUrl = await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result || ""));
      reader.onerror = () => reject(new Error("读取本地 ZIP 文件失败"));
      reader.readAsDataURL(file);
    });
    const res = await api("/api/workspaces/import", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ zip_base64: dataUrl, slug, overwrite }),
    });
    discardStudioChanges();
    fileInput.value = "";
    if (document.getElementById("ws-import-slug")) document.getElementById("ws-import-slug").value = "";
    if (document.getElementById("ws-import-overwrite")) document.getElementById("ws-import-overwrite").checked = false;
    document.getElementById("ws-import-box")?.classList.add("hidden");
    state.selectedEp = null;
    state.currentTask = null;
    await loadAll();
    showToast(`✅ 已恢复 ${res.restored_count} 个文件并切换至工作区：${res.slug}`);
  } catch (err) {
    showToast(`恢复失败：${err.message}`);
  } finally {
    btn.disabled = false;
    btn.textContent = "确认恢复并切换";
  }
});

document.getElementById("btn-ws-create").addEventListener("click", async () => {
  const slug = document.getElementById("ws-new-slug").value.trim();
  const name = document.getElementById("ws-new-name").value.trim();
  if (!slug) return showToast("请输入工作区英文标识 (slug)");
  if (hasStudioChanges() && !window.confirm("工坊有未保存修改，创建并切换工作区会丢弃这些修改。继续吗？")) return;
  try {
    await api("/api/workspaces", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ slug, name: name || slug }),
    });
    discardStudioChanges();
    document.getElementById("ws-new-slug").value = "";
    document.getElementById("ws-new-name").value = "";
    document.getElementById("ws-create-box").classList.add("hidden");
    state.selectedEp = null;
    state.currentTask = null;
    await loadAll();
    showToast(`✅ 已创建并切换到新工作区：${slug}`);
  } catch (err) {
    showToast(`创建失败：${err.message}`);
  }
});

// Sync button
document.getElementById("btn-sync").addEventListener("click", async () => {
  try {
    await api("/api/sync", { method: "POST" });
    await loadAll();
    showToast("✅ 已从 runtime/ 同步最新数据到 state.db");
  } catch (err) {
    showToast(`同步失败：${err.message}`);
  }
});

// Brand Style Presets
function renderPresets() {
  const all = state.presets || [];
  const fillSelect = (id, plat, allowBlank = false) => {
    const sel = document.getElementById(id);
    if (!sel) return;
    const rows = all.filter((p) => p.platform === plat);
    if (allowBlank) {
      sel.innerHTML = `<option value="">（保持原风格）</option>` + rows.map((p) => `<option value="${esc(p.name)}">${esc(p.name)}</option>`).join("");
      return;
    }
    sel.innerHTML = rows.length
      ? rows.map((p) => `<option value="${esc(p.name)}">${esc(p.name)}</option>`).join("")
      : `<option value="">暂无保存预设</option>`;
  };
  fillSelect("x-preset-select", "x");
  fillSelect("xhs-preset-select", "xiaohongshu");
  fillSelect("cr-x-preset", "x", true);
  fillSelect("cr-xhs-preset", "xiaohongshu", true);
  const schedInput = document.getElementById("cr-schedule-date");
  if (schedInput && !schedInput.value) {
    schedInput.value = new Date().toISOString().slice(0, 10);
  }
}

document.getElementById("btn-x-preset-save")?.addEventListener("click", async () => {
  const name = window.prompt("输入 X 品牌预设名称：", "Macro Editorial") || "";
  if (!name.trim()) return;
  try {
    const res = await api("/api/presets", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: name.trim(),
        platform: "x",
        config: {
          card_style: document.getElementById("x-edit-style").value || "terminal_dark",
          desk_note: document.getElementById("x-edit-note").value.trim(),
        },
      }),
    });
    state.presets = res.presets || [];
    renderPresets();
    showToast(`💾 已保存 X 预设：${name.trim()}`);
  } catch (err) {
    showToast(`保存失败：${err.message}`);
  }
});

document.getElementById("btn-x-preset-apply")?.addEventListener("click", () => {
  const name = document.getElementById("x-preset-select").value;
  const hit = (state.presets || []).find((p) => p.platform === "x" && p.name === name);
  if (!hit) return showToast("请先选择一个有效预设");
  if (hit.config?.card_style) document.getElementById("x-edit-style").value = hit.config.card_style;
  if (hit.config?.desk_note) document.getElementById("x-edit-note").value = hit.config.desk_note;
  markStudioDirty("x");
  renderSkinSwatches();
  refreshXLivePreview(false).catch(() => {});
  showToast(`✅ 已套用 X 预设：${name}`);
});

document.getElementById("btn-x-preset-delete")?.addEventListener("click", async () => {
  const name = document.getElementById("x-preset-select")?.value || "";
  if (!name) return showToast("请先选择要删除的 X 品牌预设");
  if (!window.confirm(`确定删除 X 品牌预设「${name}」吗？`)) return;
  try {
    const res = await api("/api/presets/delete", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, platform: "x" }),
    });
    state.presets = res.presets || [];
    renderPresets();
    showToast(`🗑 已删除 X 预设：${name}`);
  } catch (err) {
    showToast(`删除预设失败：${err.message}`);
  }
});

document.getElementById("btn-xhs-preset-save")?.addEventListener("click", async () => {
  const name = window.prompt("输入小红书品牌预设名称：", "生活感暗黑复盘") || "";
  if (!name.trim()) return;
  try {
    const res = await api("/api/presets", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: name.trim(),
        platform: "xiaohongshu",
        config: {
          format_id: document.getElementById("xhs-edit-format").value || "life_comic",
          hashtags: document.getElementById("xhs-edit-tags").value.trim(),
        },
      }),
    });
    state.presets = res.presets || [];
    renderPresets();
    showToast(`💾 已保存小红书预设：${name.trim()}`);
  } catch (err) {
    showToast(`保存失败：${err.message}`);
  }
});

document.getElementById("btn-xhs-preset-apply")?.addEventListener("click", () => {
  const name = document.getElementById("xhs-preset-select").value;
  const hit = (state.presets || []).find((p) => p.platform === "xiaohongshu" && p.name === name);
  if (!hit) return showToast("请先选择一个有效预设");
  if (hit.config?.format_id) document.getElementById("xhs-edit-format").value = hit.config.format_id;
  if (hit.config?.hashtags) document.getElementById("xhs-edit-tags").value = hit.config.hashtags;
  markStudioDirty("xiaohongshu");
  renderSkinSwatches();
  refreshXhsLivePreview(false).catch(() => {});
  showToast(`✅ 已套用小红书预设：${name}`);
});

document.getElementById("btn-xhs-preset-delete")?.addEventListener("click", async () => {
  const name = document.getElementById("xhs-preset-select")?.value || "";
  if (!name) return showToast("请先选择要删除的小红书品牌预设");
  if (!window.confirm(`确定删除小红书品牌预设「${name}」吗？`)) return;
  try {
    const res = await api("/api/presets/delete", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, platform: "xiaohongshu" }),
    });
    state.presets = res.presets || [];
    renderPresets();
    showToast(`🗑 已删除小红书预设：${name}`);
  } catch (err) {
    showToast(`删除预设失败：${err.message}`);
  }
});

async function loadAll() {
  const calQs = new URLSearchParams({ month: state.calMonth });
  if (state.calPlat !== "all") calQs.set("platform", state.calPlat);
  const [health, overview, drafts, hotTopics, policies, notifyStatus, llmStatus, setupStatus, tasksData, calData, wsData, wsSummary, browserStatus, publishStatus, schedulerStatus, approvalsData, brandKitData, assetsData, pluginsData, renderQueueData, overseasStatusData, rbacUsersData, licenseStatus, auditData, tplData, presetsData] = await Promise.all([
    api("/health").catch(() => ({})),
    api("/api/overview"),
    api("/api/drafts"),
    api("/api/hot-topics"),
    api("/api/policies"),
    api("/api/notify/status"),
    api("/api/llm/status"),
    api("/api/setup/status"),
    api("/api/tasks"),
    api(`/api/calendar?${calQs.toString()}`),
    api("/api/workspaces"),
    api("/api/workspaces/summary").catch(() => ({ workspaces: [] })),
    api("/api/browser/status").catch(() => ({ available: false, active: false })),
    api("/api/publish/status").catch(() => ({ jobs: [], counts: {} })),
    api("/api/scheduler/status").catch(() => ({ enabled: false })),
    api("/api/approvals").catch(() => ({ approvals: [] })),
    api("/api/brand-kit").catch(() => ({ configured: false })),
    api("/api/assets").catch(() => ({ assets: [] })),
    api("/api/plugins").catch(() => ({ enabled: [], plugins: [] })),
    api("/api/render/jobs").catch(() => ({ max_workers: 1, active_workers: 0, queued_in_memory: 0, jobs: [] })),
    api("/api/publish/overseas/status").catch(() => ({})),
    api("/api/auth/users").catch(() => ({ auth_enabled: false, users: [], restricted: true })),
    api("/api/license/status").catch(() => ({ edition: "community", valid: true })),
    api("/api/audit/logs").catch(() => ({ logs: [] })),
    api("/api/templates"),
    api("/api/presets"),
  ]);
  if (health?.version) {
    const verEl = document.getElementById("sidebar-version-text");
    if (verEl) verEl.textContent = `Offline Brain v${health.version} 就绪`;
  }
  state.overview = overview;
  state.drafts = drafts;
  state.hotTopics = hotTopics;
  state.policies = policies;
  state.llmStatus = llmStatus;
  state.setupStatus = setupStatus;
  state.tasks = tasksData.tasks || [];
  state.calendar = calData;
  state.workspaces = wsData;
  state.workspaceSummary = wsSummary;
  state.browserStatus = browserStatus;
  state.publishStatus = publishStatus;
  state.schedulerStatus = schedulerStatus;
  state.approvals = approvalsData.approvals || [];
  state.brandKit = brandKitData;
  state.assets = assetsData.assets || [];
  state.pluginsData = pluginsData;
  state.renderQueue = renderQueueData;
  state.overseasStatus = overseasStatusData;
  state.rbacUsers = rbacUsersData;
  state.licenseStatus = licenseStatus;
  state.auditLogs = auditData.logs || [];
  state.templates = tplData;
  state.presets = presetsData.presets || [];

  renderWorkspaces();
  renderWorkspaceSummary();
  renderBrowserStatus();
  renderPublishStatus();
  renderSchedulerStatus();
  renderApprovalBar();
  renderBrandKit();
  renderMediaAssets();
  renderRenderQueueStatus();
  renderOverseasPlugins();
  renderOverseasPublisherPanel();
  renderRbacUsers();
  renderLicenseAndAudit();
  renderOverview();
  renderDrafts();
  renderSkinSwatches();
  renderPresets();
  renderCalendar();
  renderHotTopics();
  renderPolicyForm();
  renderSetupStatus();
  renderNotifyStatus(notifyStatus);
  renderLlmStatus();
  renderTasksList();
  if (!state.currentTask && state.tasks.length) {
    renderCreatorTask(state.tasks[0]);
  } else if (!state.tasks.length) {
    renderCreatorTask(null);
  }
}

document.getElementById("demo-profile-select")?.addEventListener("change", async (e) => {
  const profile = e.target.value;
  try {
    const res = await api("/api/demo/profile", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ profile }),
    });
    state.selectedEp = null;
    state.currentTask = null;
    await loadAll();
    const hit = (res.demo_profiles || []).find((p) => p.id === res.demo_profile);
    showToast(`🎭 已切换演示场景：${hit ? hit.label : profile}`);
  } catch (err) {
    showToast(`切换演示场景失败：${err.message}`);
  }
});

// Auth, RBAC, White-Label Branding & Draft Approvals
function applyBranding(b) {
  if (!b) return;
  state.branding = b;
  const name = b.brand_name || "Social Ops Agent";
  const tagline = b.brand_tagline || "Multi-Platform Workbench";
  document.title = `${name} · ${tagline}`;
  const nameEl = document.getElementById("brand-name-text");
  const subEl = document.getElementById("brand-sub-text");
  const markEl = document.getElementById("brand-mark");
  if (nameEl) nameEl.textContent = name;
  if (subEl) subEl.textContent = tagline;
  if (markEl) {
    if (b.logo_url) {
      markEl.innerHTML = `<img src="${esc(b.logo_url)}" alt="${esc(name)}" style="width:100%;height:100%;object-fit:cover;border-radius:inherit;" />`;
    } else {
      markEl.textContent = name.slice(0, 2).toUpperCase();
    }
  }
  if (b.accent_color) {
    document.documentElement.style.setProperty("--primary", b.accent_color);
  }
  const setVal = (id, v) => {
    const el = document.getElementById(id);
    if (el) el.value = v || "";
  };
  setVal("wl-brand-name", b.brand_name);
  setVal("wl-brand-tagline", b.brand_tagline);
  setVal("wl-brand-accent", b.accent_color);
  setVal("wl-brand-logo", b.logo_url);
  setVal("wl-brand-footer", b.report_footer);
}

function renderAuthUI() {
  const st = state.authStatus || { enabled: false, authenticated: true, user: { username: "local", role: "admin" } };
  const overlay = document.getElementById("auth-login-overlay");
  const pill = document.getElementById("auth-user-pill");
  const logoutBtn = document.getElementById("btn-auth-logout");
  if (overlay) overlay.classList.toggle("hidden", !st.enabled || st.authenticated);
  if (pill && logoutBtn) {
    const showUser = Boolean(st.enabled && st.authenticated && st.user);
    pill.classList.toggle("hidden", !showUser);
    logoutBtn.classList.toggle("hidden", !showUser);
    if (showUser) {
      const roleLabels = { admin: "管理员", operator: "运营", viewer: "只读客户" };
      pill.textContent = `👤 ${st.user.username} · ${roleLabels[st.user.role] || st.user.role}`;
    }
  }
}

function renderApprovalBar() {
  const plat = state.studio || "x";
  const targetKey = plat === "douyin" ? (state.selectedEp || "current") : "current";
  const rec = (state.approvals || []).find((a) => a.platform === plat && a.target_key === targetKey);
  const badge = document.getElementById("approval-status-badge");
  const meta = document.getElementById("approval-meta-text");
  if (!badge || !meta) return;
  const statusMap = {
    draft: ["草稿 (draft)", "badge-info"],
    in_review: ["待审核 (in_review)", "badge-warn"],
    approved: ["已通过 (approved)", "badge-ok"],
    rejected: ["已驳回 (rejected)", "badge-err"],
  };
  const [label, cls] = statusMap[rec?.status || "draft"] || statusMap.draft;
  badge.textContent = label;
  badge.className = `badge ${cls}`;
  const parts = [];
  if (rec?.submitted_by) parts.push(`提交人：${rec.submitted_by}`);
  if (rec?.reviewed_by) parts.push(`审核人：${rec.reviewed_by}`);
  if (rec?.comment) parts.push(`意见：${rec.comment}`);
  meta.textContent = parts.join(" · ");

  const role = state.authStatus?.user?.role || "admin";
  const canSubmit = role === "admin" || role === "operator";
  const canDecide = role === "admin";
  document.getElementById("btn-approval-submit")?.classList.toggle("hidden", !canSubmit);
  document.getElementById("btn-approval-approve")?.classList.toggle("hidden", !canDecide);
  document.getElementById("btn-approval-reject")?.classList.toggle("hidden", !canDecide);
}

function activeStudioTitle() {
  if (state.studio === "x") return document.getElementById("x-edit-headline")?.value.trim() || "X Draft";
  if (state.studio === "xiaohongshu") return document.getElementById("xhs-edit-title")?.value.trim() || "XHS Draft";
  return document.getElementById("dy-edit-title")?.value.trim() || state.selectedEp || "Douyin Draft";
}

document.getElementById("btn-approval-submit")?.addEventListener("click", async () => {
  const plat = state.studio || "x";
  const targetKey = plat === "douyin" ? (state.selectedEp || "current") : "current";
  const comment = window.prompt("可选：给审核主管的备注（留空直接提交）：", "") ?? null;
  if (comment === null) return;
  try {
    await api("/api/approvals/submit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ platform: plat, target_key: targetKey, title: activeStudioTitle(), comment: comment.trim() }),
    });
    const res = await api("/api/approvals");
    state.approvals = res.approvals || [];
    renderApprovalBar();
    showToast("📨 已提交主管审核");
  } catch (err) {
    showToast(`提交失败：${err.message}`);
  }
});

async function decideApproval(decision) {
  const plat = state.studio || "x";
  const targetKey = plat === "douyin" ? (state.selectedEp || "current") : "current";
  const promptMsg = decision === "approved" ? "可选：填写审核通过备注：" : "请填写驳回修改意见：";
  const comment = window.prompt(promptMsg, "") ?? null;
  if (comment === null) return;
  try {
    await api("/api/approvals/decide", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ platform: plat, target_key: targetKey, title: activeStudioTitle(), decision, comment: comment.trim() }),
    });
    const res = await api("/api/approvals");
    state.approvals = res.approvals || [];
    renderApprovalBar();
    showToast(decision === "approved" ? "✅ 已审核通过" : "↩ 已驳回修改");
  } catch (err) {
    showToast(`审核失败：${err.message}`);
  }
}
document.getElementById("btn-approval-approve")?.addEventListener("click", () => decideApproval("approved"));
document.getElementById("btn-approval-reject")?.addEventListener("click", () => decideApproval("rejected"));

document.getElementById("btn-wl-save")?.addEventListener("click", async () => {
  try {
    const res = await api("/api/branding", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        brand_name: document.getElementById("wl-brand-name")?.value || "",
        brand_tagline: document.getElementById("wl-brand-tagline")?.value || "",
        accent_color: document.getElementById("wl-brand-accent")?.value || "",
        logo_url: document.getElementById("wl-brand-logo")?.value || "",
        report_footer: document.getElementById("wl-brand-footer")?.value || "",
      }),
    });
    applyBranding(res);
    showToast("🎨 已更新白标品牌配置");
  } catch (err) {
    showToast(`保存失败：${err.message}`);
  }
});

function renderBrandKit() {
  const bk = state.brandKit || {};
  const badge = document.getElementById("bk-status-badge");
  if (badge) {
    badge.textContent = bk.configured ? "已配置 · 自动注入创作台" : "未配置";
    badge.className = `badge ${bk.configured ? "badge-ok" : "badge-warn"}`;
  }
  const setVal = (id, v) => {
    const el = document.getElementById(id);
    if (el) el.value = v || "";
  };
  setVal("bk-brand-name", bk.brand_name);
  setVal("bk-industry", bk.industry);
  setVal("bk-audience", bk.target_audience);
  setVal("bk-cta", bk.default_cta);
  setVal("bk-voice", bk.brand_voice);
  setVal("bk-facts", bk.product_facts);
  setVal("bk-forbidden", bk.forbidden_claims);
}

document.getElementById("btn-bk-save")?.addEventListener("click", async () => {
  try {
    const res = await api("/api/brand-kit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        brand_name: document.getElementById("bk-brand-name")?.value || "",
        industry: document.getElementById("bk-industry")?.value || "",
        target_audience: document.getElementById("bk-audience")?.value || "",
        default_cta: document.getElementById("bk-cta")?.value || "",
        brand_voice: document.getElementById("bk-voice")?.value || "",
        product_facts: document.getElementById("bk-facts")?.value || "",
        forbidden_claims: document.getElementById("bk-forbidden")?.value || "",
      }),
    });
    state.brandKit = res;
    renderBrandKit();
    state.workspaceSummary = await api("/api/workspaces/summary").catch(() => state.workspaceSummary);
    renderWorkspaceSummary();
    showToast("🏷️ 已保存当前工作区 Brand Kit");
  } catch (err) {
    showToast(`保存失败：${err.message}`);
  }
});

document.getElementById("auth-login-form")?.addEventListener("submit", async (e) => {
  e.preventDefault();
  const errEl = document.getElementById("auth-login-error");
  errEl?.classList.add("hidden");
  try {
    const res = await api("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        username: document.getElementById("auth-username")?.value.trim() || "",
        password: document.getElementById("auth-password")?.value || "",
      }),
    });
    state.authStatus = { enabled: Boolean(res.enabled), authenticated: true, user: res.user };
    renderAuthUI();
    await loadAll();
    showToast(`👋 欢迎回来，${res.user?.username || ""}`);
  } catch (err) {
    if (errEl) {
      errEl.textContent = err.message || "登录失败";
      errEl.classList.remove("hidden");
    }
  }
});

document.getElementById("btn-auth-logout")?.addEventListener("click", async () => {
  await api("/api/auth/logout", { method: "POST" }).catch(() => {});
  state.authStatus = { enabled: true, authenticated: false, user: null };
  renderAuthUI();
  showToast("已退出登录");
});

async function bootstrapApp() {
  initTheme();
  const [brandCfg, authSt] = await Promise.all([
    api("/api/branding").catch(() => null),
    api("/api/auth/status").catch(() => ({ enabled: false, authenticated: true, user: { username: "local", role: "admin" } })),
  ]);
  applyBranding(brandCfg);
  state.authStatus = authSt;
  renderAuthUI();
  if (!authSt.enabled || authSt.authenticated) {
    await loadAll();
  }
}

bootstrapApp().catch((err) => showToast(`加载失败：${err.message}`));

// Server Publishing Queue & Channel Config
function renderPublishStatus() {
  const ps = state.publishStatus || {};
  const xApi = ps.x_api_v2 || {};
  const counts = ps.counts || {};
  const jobs = ps.jobs || [];

  const qBadge = document.getElementById("pub-queue-badge");
  if (qBadge) {
    const pending = Number(counts.queued || 0) + Number(counts.awaiting_confirm || 0);
    qBadge.textContent = `${pending} 待处理 · ${Number(counts.published || 0)} 已发`;
    qBadge.className = `badge ${pending > 0 ? "badge-warn" : "badge-info"}`;
  }

  const xBadge = document.getElementById("pub-x-badge");
  const xNote = document.getElementById("pub-x-masked-note");
  const xClear = document.getElementById("btn-pub-x-clear");
  if (xBadge) {
    xBadge.textContent = xApi.configured ? `X API v2 已就绪 (${xApi.source || "local"})` : "未配置 X API";
    xBadge.className = `badge ${xApi.configured ? "badge-ok" : "badge-warn"}`;
  }
  if (xNote) {
    xNote.textContent = xApi.configured
      ? `API Key: ${xApi.api_key_masked || "-"} · Access Token: ${xApi.access_token_masked || "-"} · 浏览器交接目录: ${ps.browser_handoff?.container_mount_root || "/home/seluser/handoff"}`
      : `浏览器交接目录: ${ps.browser_handoff?.container_mount_root || "/home/seluser/handoff"} · Edge Worker Token: ${ps.edge_worker?.token_required ? "已启用" : "未设置（仅限内网）"}`;
  }
  if (xClear) xClear.classList.toggle("hidden", !xApi.configured || xApi.source === "env" || xApi.source === "demo");

  const tbody = document.getElementById("publish-jobs-body");
  if (!tbody) return;
  if (!jobs.length) {
    tbody.innerHTML = `<tr><td colspan="5" class="empty-state">暂无发布队列任务，可在上方任意工坊点击「🚀 入发布队列」</td></tr>`;
    return;
  }
  const statusBadgeMap = {
    queued: "badge-info",
    preparing: "badge-warn",
    awaiting_confirm: "badge-warn",
    published: "badge-ok",
    failed: "badge-err",
    cancelled: "",
  };
  const modeLabelMap = {
    x_api_v2: "X API v2",
    browser_handoff: "浏览器交接",
    edge_worker: "Edge Worker",
  };
  tbody.innerHTML = jobs
    .map((j) => {
      const stCls = statusBadgeMap[j.status] || "";
      const detail = j.external_url
        ? `<a href="${esc(j.external_url)}" target="_blank" rel="noopener noreferrer">${esc(j.external_url)}</a>`
        : j.handoff_dir
          ? `<code title="${esc(j.handoff_dir)}">${esc(j.handoff_dir)}</code>`
          : j.error_message
            ? `<span class="text-muted">${esc(j.error_message)}</span>`
            : `<span class="text-muted">${esc((j.created_at || "").replace("T", " ").slice(5, 16))}</span>`;
      const canExec = j.status === "queued" || j.status === "failed";
      const canConfirm = j.status === "awaiting_confirm" || j.status === "preparing" || j.status === "queued";
      const canCancel = j.status !== "published" && j.status !== "cancelled";
      return `
        <tr>
          <td><strong>${esc((j.title || j.id).slice(0, 44))}</strong><div class="text-muted"><code>${esc(j.id)}</code></div></td>
          <td><span class="badge">${esc(j.platform)}</span> <span class="text-muted">${esc(modeLabelMap[j.mode] || j.mode)}</span></td>
          <td><span class="badge ${stCls}">${esc(j.status)}</span></td>
          <td>${detail}</td>
          <td>
            <div class="btn-row">
              ${canExec ? `<button type="button" class="btn btn-ghost btn-pub-dryrun" data-job-id="${esc(j.id)}">🧪 演练</button>` : ""}
              ${canExec ? `<button type="button" class="btn btn-secondary btn-pub-exec" data-job-id="${esc(j.id)}">▶ 执行</button>` : ""}
              ${canConfirm ? `<button type="button" class="btn btn-primary btn-pub-confirm" data-job-id="${esc(j.id)}">✅ 确认已发</button>` : ""}
              ${canCancel ? `<button type="button" class="btn btn-ghost btn-pub-cancel" data-job-id="${esc(j.id)}">✕</button>` : ""}
            </div>
          </td>
        </tr>
      `;
    })
    .join("");
}

async function enqueueStudioPublish(platform) {
  if (state.studioDirty[platform]) {
    showToast("请先保存当前工坊草稿，再加入发布队列");
    return;
  }
  const selMode = document.getElementById("pub-mode-select")?.value || "auto";
  const mode = selMode === "auto" ? (platform === "x" ? "x_api_v2" : "browser_handoff") : selMode;
  try {
    const res = await api("/api/publish/enqueue", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        platform,
        mode,
        episode_id: platform === "douyin" ? state.selectedEp : undefined,
        execute_now: mode === "browser_handoff",
      }),
    });
    state.publishStatus = await api("/api/publish/status");
    renderPublishStatus();
    if (mode === "browser_handoff" && res.handoff_dir) {
      showToast(`✅ 已打包素材到 ${res.handoff_dir}，可在「服务器浏览器」确认发布`);
    } else {
      showToast(`✅ 已加入发布队列 (${res.job?.id || platform})`);
    }
  } catch (err) {
    showToast(`入队失败：${err.message}`);
  }
}

document.getElementById("btn-x-enqueue")?.addEventListener("click", () => enqueueStudioPublish("x"));
document.getElementById("btn-xhs-enqueue")?.addEventListener("click", () => enqueueStudioPublish("xiaohongshu"));
document.getElementById("btn-dy-enqueue")?.addEventListener("click", () => enqueueStudioPublish("douyin"));

document.getElementById("btn-pub-refresh")?.addEventListener("click", async () => {
  try {
    state.publishStatus = await api("/api/publish/status");
    renderPublishStatus();
    showToast("已刷新发布队列");
  } catch (err) {
    showToast(`刷新失败：${err.message}`);
  }
});

document.getElementById("publish-jobs-body")?.addEventListener("click", async (e) => {
  const dryBtn = e.target.closest(".btn-pub-dryrun");
  const execBtn = e.target.closest(".btn-pub-exec");
  const confirmBtn = e.target.closest(".btn-pub-confirm");
  const cancelBtn = e.target.closest(".btn-pub-cancel");
  const btn = dryBtn || execBtn || confirmBtn || cancelBtn;
  if (!btn) return;
  const jobId = btn.dataset.jobId;
  try {
    if (dryBtn || execBtn) {
      const dryRun = Boolean(dryBtn);
      const res = await api("/api/publish/execute", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ job_id: jobId, dry_run: dryRun }),
      });
      state.publishStatus = await api("/api/publish/status");
      renderPublishStatus();
      if (dryRun) {
        showToast(res.ok ? `🧪 演练通过（合规无误，通道配置：${res.configured === false ? "未填密钥" : "就绪"}）` : `⚠️ ${res.error || "演练失败"}`);
      } else {
        await loadAll();
        showToast(res.external_url ? `✅ 已发布：${res.external_url}` : res.handoff_dir ? `✅ 素材已交接至 ${res.handoff_dir}` : "✅ 发布任务已执行");
      }
    } else if (confirmBtn) {
      const extUrl = window.prompt("可选：粘贴已发布的帖子链接（留空直接入库）：", "") ?? null;
      if (extUrl === null) return;
      await api("/api/publish/confirm", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ job_id: jobId, external_url: extUrl.trim() }),
      });
      await loadAll();
      showToast("✅ 已确认发布并同步写入归因库");
    } else if (cancelBtn) {
      await api("/api/publish/cancel", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ job_id: jobId }),
      });
      state.publishStatus = await api("/api/publish/status");
      renderPublishStatus();
      showToast("已取消该发布任务");
    }
  } catch (err) {
    state.publishStatus = await api("/api/publish/status").catch(() => state.publishStatus);
    renderPublishStatus();
    showToast(`操作失败：${err.message}`);
  }
});

document.getElementById("btn-pub-x-save")?.addEventListener("click", async () => {
  try {
    const res = await api("/api/publish/config", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        api_key: document.getElementById("pub-x-api-key")?.value || "",
        api_secret: document.getElementById("pub-x-api-secret")?.value || "",
        access_token: document.getElementById("pub-x-access-token")?.value || "",
        access_token_secret: document.getElementById("pub-x-access-secret")?.value || "",
      }),
    });
    ["pub-x-api-key", "pub-x-api-secret", "pub-x-access-token", "pub-x-access-secret"].forEach((id) => {
      const el = document.getElementById(id);
      if (el) el.value = "";
    });
    state.publishStatus = res;
    renderPublishStatus();
    showToast("✅ 已安全保存 X API v2 发布凭据");
  } catch (err) {
    showToast(`保存失败：${err.message}`);
  }
});

document.getElementById("btn-pub-x-clear")?.addEventListener("click", async () => {
  if (!window.confirm("确定清除当前工作区保存的 X API v2 发布凭据吗？")) return;
  try {
    const res = await api("/api/publish/config", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ clear_x_api: true }),
    });
    state.publishStatus = res;
    renderPublishStatus();
    showToast("🧹 已清除 X API v2 凭据");
  } catch (err) {
    showToast(`清除失败：${err.message}`);
  }
});

function renderSchedulerStatus() {
  const st = state.schedulerStatus || {};
  const badge = document.getElementById("sched-status-badge");
  const meta = document.getElementById("sched-meta-text");
  if (badge) {
    badge.textContent = st.daemon_running ? `后台巡检中 (${st.interval_seconds || 300}s)` : "按需触发 / Cron";
    badge.className = `badge ${st.daemon_running ? "badge-ok" : "badge-info"}`;
  }
  if (meta) {
    const last = st.last_tick?.ran_at ? `上次巡检 ${String(st.last_tick.ran_at).replace("T", " ").slice(5, 16)}` : "尚未运行";
    meta.textContent = `到期任务 ${Number(st.due_jobs_count || 0)} 条 · 逾期排期 ${Number(st.overdue_calendar_count || 0)} 条 · ${last}`;
  }
}

async function triggerSchedulerTick(dryRun) {
  try {
    const res = await api("/api/scheduler/tick", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ dry_run: dryRun }),
    });
    state.schedulerStatus = await api("/api/scheduler/status").catch(() => state.schedulerStatus);
    renderSchedulerStatus();
    if (!dryRun) await loadAll();
    showToast(
      `${dryRun ? "🧪 调度演练" : "▶ 巡检完成"}：到期任务 ${res.due_jobs_found} 条，逾期排期 ${res.overdue_calendar_count} 条`
    );
  } catch (err) {
    showToast(`调度执行失败：${err.message}`);
  }
}

document.getElementById("btn-sched-dryrun")?.addEventListener("click", () => triggerSchedulerTick(true));
document.getElementById("btn-sched-tick")?.addEventListener("click", () => triggerSchedulerTick(false));

// Media Asset Library & Overseas Platform Plugins
function renderMediaAssets() {
  const list = state.assets || [];
  const badge = document.getElementById("assets-count-badge");
  const grid = document.getElementById("assets-grid");
  if (badge) badge.textContent = `${list.length} 个素材`;
  if (!grid) return;
  if (!list.length) {
    grid.innerHTML = `<div class="empty-state">当前工作区暂无上传素材，可点击右上角「⬆ 上传素材」添加产品图或 B-roll</div>`;
    return;
  }
  grid.innerHTML = list
    .map((a) => {
      const kb = Math.max(1, Math.round((Number(a.size_bytes) || 0) / 1024));
      const preview = a.url
        ? a.kind === "video"
          ? `<video src="${esc(a.url)}" style="width:100%;height:140px;object-fit:cover;border-radius:8px;" muted preload="metadata"></video>`
          : `<img src="${esc(a.url)}" alt="${esc(a.original_name)}" style="width:100%;height:140px;object-fit:cover;border-radius:8px;" />`
        : `<div class="empty-state" style="padding:24px 8px;">${a.kind === "video" ? "🎬 视频素材" : "🖼️ 图片素材"}</div>`;
      const tagsHtml = (a.tags || []).map((t) => `<span class="badge">${esc(t)}</span>`).join(" ");
      return `
        <div class="gallery-card" style="padding:10px;display:flex;flex-direction:column;gap:6px;">
          ${preview}
          <div style="font-size:12px;font-weight:600;word-break:break-all;">${esc(a.original_name || a.filename)}</div>
          <div class="text-muted" style="font-size:11px;">${esc(a.kind)} · ${kb} KB ${tagsHtml}</div>
          <div class="btn-row" style="margin-top:auto;">
            ${a.url ? `<button type="button" class="btn btn-ghost btn-asset-copy" data-url="${esc(a.url)}" style="font-size:11px;padding:3px 8px;">📋 复制路径</button>` : ""}
            <button type="button" class="btn btn-ghost btn-asset-del" data-id="${esc(a.id)}" style="font-size:11px;padding:3px 8px;">🗑</button>
          </div>
        </div>
      `;
    })
    .join("");
}

document.getElementById("btn-asset-upload")?.addEventListener("click", async () => {
  const fileEl = document.getElementById("asset-upload-file");
  const file = fileEl?.files?.[0];
  if (!file) return showToast("请先选择要上传的图片或视频素材");
  const tags = document.getElementById("asset-upload-tags")?.value || "";
  const btn = document.getElementById("btn-asset-upload");
  btn.disabled = true;
  btn.textContent = "上传中...";
  try {
    const dataUrl = await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result || ""));
      reader.onerror = () => reject(new Error("读取本地文件失败"));
      reader.readAsDataURL(file);
    });
    await api("/api/assets/upload", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ filename: file.name, data_base64: dataUrl, tags }),
    });
    fileEl.value = "";
    if (document.getElementById("asset-upload-tags")) document.getElementById("asset-upload-tags").value = "";
    const res = await api("/api/assets");
    state.assets = res.assets || [];
    renderMediaAssets();
    showToast(`✅ 已上传素材：${file.name}`);
  } catch (err) {
    showToast(`上传失败：${err.message}`);
  } finally {
    btn.disabled = false;
    btn.textContent = "⬆ 上传素材";
  }
});

document.getElementById("assets-grid")?.addEventListener("click", async (e) => {
  const copyBtn = e.target.closest(".btn-asset-copy");
  if (copyBtn) {
    try {
      await copyToClipboard(copyBtn.dataset.url || "");
      showToast("✅ 已复制素材路径");
    } catch (err) {
      showToast(`复制失败：${err.message}`);
    }
    return;
  }
  const delBtn = e.target.closest(".btn-asset-del");
  if (!delBtn) return;
  if (!window.confirm("确定删除该工作区素材吗？")) return;
  try {
    await api("/api/assets/delete", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: delBtn.dataset.id }),
    });
    const res = await api("/api/assets");
    state.assets = res.assets || [];
    renderMediaAssets();
    showToast("🗑 已删除素材");
  } catch (err) {
    showToast(`删除失败：${err.message}`);
  }
});

function renderOverseasPlugins() {
  const list = state.pluginsData?.plugins || [];
  const enabledCount = (state.pluginsData?.enabled || []).length;
  const badge = document.getElementById("plugins-count-badge");
  const box = document.getElementById("overseas-plugins-list");
  if (badge) {
    badge.textContent = `${enabledCount} / ${list.length} 已启用`;
    badge.className = `badge ${enabledCount > 0 ? "badge-ok" : "badge-info"}`;
  }
  if (!box) return;
  box.innerHTML = list
    .map(
      (p) => `
      <div class="channel-card">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
          <strong>${esc(p.name)}</strong>
          <label class="checkbox-inline">
            <input type="checkbox" class="plugin-toggle-cb" data-plugin-id="${esc(p.id)}" ${p.enabled ? "checked" : ""} />
            ${p.enabled ? "已启用" : "未启用"}
          </label>
        </div>
        <div class="text-muted" style="font-size:11px;margin-top:6px;">区域：${esc(p.region)} · 规格：${esc(p.format)}</div>
        <div class="text-muted" style="font-size:11px;margin-top:4px;">官方接口：${esc(p.official_api)}</div>
        <div class="text-muted" style="font-size:11px;margin-top:4px;">复用引擎：${esc(p.reuses_engine)}</div>
      </div>
    `
    )
    .join("");
}

document.getElementById("overseas-plugins-list")?.addEventListener("change", async (e) => {
  const cb = e.target.closest(".plugin-toggle-cb");
  if (!cb) return;
  try {
    state.pluginsData = await api("/api/plugins/toggle", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: cb.dataset.pluginId, enabled: cb.checked }),
    });
    renderOverseasPlugins();
    showToast(`${cb.checked ? "✅ 已启用" : "已停用"} ${cb.dataset.pluginId} 插件`);
  } catch (err) {
    cb.checked = !cb.checked;
    showToast(`切换失败：${err.message}`);
  }
});

function renderLicenseAndAudit() {
  const lic = state.licenseStatus || { edition: "community", license_type: "AGPL-3.0" };
  const badge = document.getElementById("lic-edition-badge");
  const note = document.getElementById("lic-meta-note");
  if (badge) {
    badge.textContent = lic.commercial ? `${String(lic.edition || "pro").toUpperCase()} 商业授权` : `Community (${lic.license_type || "AGPL-3.0"})`;
    badge.className = `badge ${lic.commercial ? "badge-ok" : "badge-info"}`;
  }
  if (note) {
    note.textContent = lic.commercial
      ? `授权对象：${lic.licensee || "-"} · 有效期至：${lic.expires_at || "-"} · 工作区配额：${lic.workspace_count ?? "-"}/${lic.max_workspaces ?? "-"} · Key：${lic.key_masked || "-"}`
      : "当前运行在开源社区版（AGPL-3.0）。如需商用闭源交付、白标买断或机构授权，可在此粘贴离线商业 License Key。";
  }

  const tbody = document.getElementById("audit-logs-body");
  if (!tbody) return;
  const logs = state.auditLogs || [];
  tbody.innerHTML = logs.length
    ? logs
        .map(
          (l) => `
          <tr>
            <td><span class="text-muted">${esc((l.created_at || "").replace("T", " ").slice(5, 16))}</span></td>
            <td><strong>${esc(l.actor)}</strong> <span class="badge">${esc(l.role)}</span></td>
            <td><code>${esc(l.action)}</code></td>
            <td>${esc(l.target || "-")}</td>
            <td>${esc(l.detail || "-")}</td>
          </tr>
        `
        )
        .join("")
    : `<tr><td colspan="5" class="text-muted">暂无团队操作审计记录</td></tr>`;
}

document.getElementById("btn-lic-activate")?.addEventListener("click", async () => {
  const input = document.getElementById("lic-key-input");
  const key = input?.value.trim() || "";
  if (!key) return showToast("请先粘贴离线签名商业 License Key");
  try {
    const res = await api("/api/license/activate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ license_key: key }),
    });
    if (input) input.value = "";
    state.licenseStatus = res;
    const auditRes = await api("/api/audit/logs").catch(() => ({ logs: state.auditLogs }));
    state.auditLogs = auditRes.logs || [];
    renderLicenseAndAudit();
    showToast(`🔑 已激活 ${res.edition} 商业授权（${res.licensee}）`);
  } catch (err) {
    showToast(`授权激活失败：${err.message}`);
  }
});

let renderQueuePollTimer = null;

function formatBytesShort(bytes) {
  const n = Number(bytes || 0);
  if (n >= 1024 * 1024) return `${(n / (1024 * 1024)).toFixed(2)} MB`;
  if (n >= 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${n} B`;
}

function renderRenderQueueStatus() {
  const data = state.renderQueue || {};
  const badge = document.getElementById("render-pool-badge");
  const note = document.getElementById("render-storage-note");
  const tbody = document.getElementById("render-jobs-body");
  const active = Number(data.active_workers || 0);
  const maxW = Number(data.max_workers || 1);
  const queued = Number(data.queued_in_memory || 0);

  if (badge) {
    badge.textContent = queued > 0 ? `${active}/${maxW} 渲染中 · ${queued} 排队` : `${active}/${maxW} 渲染中`;
    badge.className = `badge ${active > 0 || queued > 0 ? "badge-warn" : "badge-info"}`;
  }
  if (note) {
    const st = data.storage || {};
    if (st.total_mb != null) {
      note.textContent = `并发上限 SOA_RENDER_WORKERS=${maxW} · runtime 总占用 ${st.total_mb} MB（SQLite ${formatBytesShort(st.db_bytes)} · 素材库 ${formatBytesShort(st.assets_bytes)} · 浏览器交接 ${formatBytesShort(st.handoff_bytes)}）`;
    }
  }
  if (!tbody) return;
  const jobs = data.jobs || [];
  if (!jobs.length) {
    tbody.innerHTML = `<tr><td colspan="5" class="text-muted">暂无异步渲染记录；点击「⚡ 当前工坊入异步队列」即可将 X / 小红书 / 抖音渲染交给有界工作池后台执行</td></tr>`;
    return;
  }
  const statusBadge = {
    queued: "badge-info",
    running: "badge-warn",
    done: "badge-ok",
    error: "badge-err",
  };
  tbody.innerHTML = jobs
    .map((j) => {
      const cls = statusBadge[j.status] || "badge-info";
      const detail = j.status === "error" ? (j.error_message || j.step || "失败") : (j.step || j.status);
      const ts = (j.finished_at || j.started_at || j.created_at || "").replace("T", " ").slice(5, 19);
      return `
        <tr>
          <td><code>${esc(j.id)}</code></td>
          <td><strong>${esc(j.platform)}</strong> <span class="badge">${esc(j.kind)}</span></td>
          <td><span class="badge ${cls}">${esc(j.status)}</span></td>
          <td style="max-width:340px;word-break:break-word;">${esc(detail)}</td>
          <td><span class="text-muted">${esc(ts || "-")}</span></td>
        </tr>
      `;
    })
    .join("");
}

async function refreshRenderQueue({ pollIfActive = false } = {}) {
  try {
    state.renderQueue = await api("/api/render/jobs");
    renderRenderQueueStatus();
    const hasPending = (state.renderQueue?.jobs || []).some((j) => j.status === "queued" || j.status === "running");
    if (pollIfActive && hasPending) {
      clearTimeout(renderQueuePollTimer);
      renderQueuePollTimer = setTimeout(() => refreshRenderQueue({ pollIfActive: true }), 2000);
    } else if (pollIfActive && !hasPending) {
      await loadAll().catch(() => {});
    }
  } catch (err) {
    showToast(`刷新渲染队列失败：${err.message}`);
  }
}

document.getElementById("btn-render-refresh")?.addEventListener("click", () => refreshRenderQueue());

document.getElementById("btn-render-enqueue-active")?.addEventListener("click", async () => {
  const plat = state.studio || "x";
  let kind = "x_card";
  let draft = {};
  try {
    if (plat === "x") {
      kind = "x_card";
      draft = collectXDraftForm();
    } else if (plat === "xiaohongshu") {
      kind = "xhs_cards";
      draft = collectXhsDraftForm();
    } else if (plat === "douyin") {
      kind = "douyin_video";
      if (!state.selectedEp) return showToast("请先选择一期抖音脚本");
      draft = {
        episode_id: state.selectedEp,
        voice: document.getElementById("dy-edit-voice")?.value || "zh-CN-XiaoxiaoNeural",
        rate: document.getElementById("dy-edit-rate")?.value || "+28%",
      };
    }
  } catch (err) {
    return showToast(`草稿解析失败：${err.message}`);
  }
  try {
    const res = await api("/api/render/enqueue", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ platform: plat, kind, draft }),
    });
    showToast(`⚡ 已入异步渲染池：${res.job?.id || kind}`);
    await refreshRenderQueue({ pollIfActive: true });
  } catch (err) {
    showToast(`入渲染队列失败：${err.message}`);
  }
});

function renderOverseasPublisherPanel() {
  const box = document.getElementById("overseas-auth-pills");
  const st = state.overseasStatus || {};
  if (box) {
    const entries = [
      { key: "tiktok", label: "TikTok" },
      { key: "instagram", label: "Instagram" },
      { key: "youtube_shorts", label: "YouTube Shorts" },
    ];
    box.innerHTML = entries
      .map((item) => {
        const info = st[item.key] || {};
        const ok = Boolean(info.configured);
        const envHint = (info.env_vars || []).join(", ");
        const title = ok ? `已配置 (${info.token_masked || "token"})` : `未配置环境变量：${envHint}`;
        return `<span class="badge ${ok ? "badge-ok" : "badge-warn"}" title="${esc(title)}">${esc(item.label)}: ${ok ? "就绪" : "待配置"}</span>`;
      })
      .join("");
  }

  const picker = document.getElementById("ov-pub-media-picker");
  if (picker) {
    const prev = picker.value;
    const cands = st.media_candidates || [];
    picker.innerHTML =
      `<option value="">— 选择已渲染抖音 MP4 或素材库文件 (${cands.length} 项可用) —</option>` +
      cands
        .map(
          (c) =>
            `<option value="${esc(c.path)}" data-media-type="${esc(c.media_type || "VIDEO")}">${esc(c.label)} (${formatBytesShort(c.size_bytes)})</option>`
        )
        .join("");
    if (prev && cands.some((c) => c.path === prev)) picker.value = prev;
  }
}

document.getElementById("ov-pub-media-picker")?.addEventListener("change", (e) => {
  const sel = e.target;
  const val = sel.value || "";
  if (!val) return;
  const opt = sel.selectedOptions?.[0];
  const mtype = opt?.dataset?.mediaType || "VIDEO";
  const mediaInput = document.getElementById("ov-pub-media");
  const typeSel = document.getElementById("ov-pub-media-type");
  if (mediaInput) mediaInput.value = val;
  if (typeSel && (mtype === "VIDEO" || mtype === "IMAGE")) typeSel.value = mtype;
  showToast(`✅ 已填入工作区媒体：${val}`);
});

async function adaptActiveDouyinToOverseas({ jumpToPanel = false } = {}) {
  const eps = state.drafts?.douyin?.episodes || [];
  const ep = eps.find((item) => item.id === state.selectedEp) || eps[0];
  if (!ep) return showToast("当前工作区暂无抖音脚本可适配");
  const platform = document.getElementById("ov-pub-platform")?.value || "youtube_shorts";
  try {
    const res = await api("/api/publish/overseas/adapt", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ platform, episode: ep }),
    });
    if (document.getElementById("ov-pub-title")) document.getElementById("ov-pub-title").value = res.title || "";
    if (document.getElementById("ov-pub-caption")) document.getElementById("ov-pub-caption").value = res.caption || "";
    if (document.getElementById("ov-pub-media-type") && res.media_type) document.getElementById("ov-pub-media-type").value = res.media_type;
    if (document.getElementById("ov-pub-privacy") && res.privacy) document.getElementById("ov-pub-privacy").value = res.privacy;
    if (res.video_path && document.getElementById("ov-pub-media")) {
      document.getElementById("ov-pub-media").value = res.video_path;
    }
    if (jumpToPanel) {
      switchView("settings");
      document.getElementById("overseas-publish-box")?.scrollIntoView({ behavior: "smooth", block: "center" });
    }
    showToast(`🌍 已将抖音脚本「${ep.id}」适配至 ${platform}${res.video_path ? "（已自动关联成片 MP4）" : ""}`);
  } catch (err) {
    showToast(`海外适配失败：${err.message}`);
  }
}

document.getElementById("btn-ov-adapt-douyin")?.addEventListener("click", () => adaptActiveDouyinToOverseas({ jumpToPanel: false }));
document.getElementById("btn-dy-to-overseas")?.addEventListener("click", () => adaptActiveDouyinToOverseas({ jumpToPanel: true }));

async function runOverseasDispatch(dryRun) {
  const platform = document.getElementById("ov-pub-platform")?.value || "tiktok";
  const mediaType = document.getElementById("ov-pub-media-type")?.value || "VIDEO";
  const privacy = document.getElementById("ov-pub-privacy")?.value || "private";
  const title = document.getElementById("ov-pub-title")?.value.trim() || "";
  const caption = document.getElementById("ov-pub-caption")?.value.trim() || "";
  const rawMedia = document.getElementById("ov-pub-media")?.value.trim() || "";
  const resEl = document.getElementById("ov-pub-result");

  if (!dryRun && !window.confirm(`确定向 ${platform} 官方接口发起正式发布请求吗？`)) return;

  const isUrl = /^https?:\/\//i.test(rawMedia);
  const payload = {
    platform,
    title,
    caption,
    media_url: isUrl ? rawMedia : "",
    video_path: !isUrl && rawMedia ? rawMedia : "",
    media_type: mediaType,
    privacy,
    dry_run: Boolean(dryRun),
  };

  try {
    const res = await fetch("/api/publish/overseas/dispatch", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json().catch(() => ({ ok: false, error: `HTTP ${res.status}` }));
    if (resEl) {
      resEl.textContent = JSON.stringify(data, null, 2);
      resEl.classList.remove("hidden");
    }
    if (res.ok && data.ok) {
      showToast(dryRun ? `🧪 ${platform} 合规演练通过` : `🚀 ${platform} 官方发布请求已提交`);
      if (!dryRun) {
        const auditRes = await api("/api/audit/logs").catch(() => ({ logs: state.auditLogs }));
        state.auditLogs = auditRes.logs || [];
        renderLicenseAndAudit();
      }
    } else {
      showToast(`${dryRun ? "演练未通过" : "发布失败"}：${data.error || `HTTP ${res.status}`}`);
    }
  } catch (err) {
    showToast(`请求失败：${err.message}`);
  }
}

document.getElementById("btn-ov-dryrun")?.addEventListener("click", () => runOverseasDispatch(true));
document.getElementById("btn-ov-publish")?.addEventListener("click", () => runOverseasDispatch(false));
document.getElementById("btn-ov-refresh")?.addEventListener("click", async () => {
  try {
    state.overseasStatus = await api("/api/publish/overseas/status");
    renderOverseasPublisherPanel();
    showToast("↻ 已刷新海外 OAuth 2.0 令牌状态");
  } catch (err) {
    showToast(`刷新失败：${err.message}`);
  }
});

function renderRbacUsers() {
  const data = state.rbacUsers || { auth_enabled: false, users: [] };
  const badge = document.getElementById("rbac-mode-badge");
  const tbody = document.getElementById("rbac-users-body");
  if (badge) {
    if (data.restricted) {
      badge.textContent = "仅管理员可见";
      badge.className = "badge badge-warn";
    } else if (data.auth_enabled) {
      badge.textContent = `登录鉴权已启用 · ${(data.users || []).length} 人`;
      badge.className = "badge badge-ok";
    } else {
      badge.textContent = "单人免密模式（未配置成员）";
      badge.className = "badge badge-info";
    }
  }
  if (!tbody) return;
  if (data.restricted) {
    tbody.innerHTML = `<tr><td colspan="5" class="text-muted">当前角色无权查看或管理团队成员（仅 admin 可操作）</td></tr>`;
    return;
  }
  const users = data.users || [];
  if (!users.length) {
    tbody.innerHTML = `<tr><td colspan="5" class="text-muted">暂无本地团队账号；可直接在上方创建 admin / operator / viewer 成员</td></tr>`;
    return;
  }
  const roleBadge = { admin: "badge-err", operator: "badge-info", viewer: "badge-ok" };
  tbody.innerHTML = users
    .map(
      (u) => `
      <tr>
        <td><code>${esc(u.username)}</code></td>
        <td>${esc(u.display_name || u.username)}</td>
        <td><span class="badge ${roleBadge[u.role] || "badge-info"}">${esc(u.role)}</span></td>
        <td><span class="text-muted">${u.source === "env" ? "环境变量引导" : "users.local.yaml"}</span></td>
        <td>
          <div class="btn-row">
            <button class="btn btn-ghost btn-usr-fill" type="button" data-username="${esc(u.username)}" data-display="${esc(u.display_name || "")}" data-role="${esc(u.role)}">✏️ 编辑</button>
            ${u.source === "file" ? `<button class="btn btn-ghost btn-usr-del" type="button" data-username="${esc(u.username)}">🗑 删除</button>` : ""}
          </div>
        </td>
      </tr>
    `
    )
    .join("");
}

document.getElementById("btn-users-refresh")?.addEventListener("click", async () => {
  try {
    state.rbacUsers = await api("/api/auth/users");
    renderRbacUsers();
    showToast("↻ 已刷新团队成员列表");
  } catch (err) {
    showToast(`刷新失败：${err.message}`);
  }
});

document.getElementById("btn-usr-save")?.addEventListener("click", async () => {
  const username = document.getElementById("usr-edit-username")?.value.trim() || "";
  const display_name = document.getElementById("usr-edit-display")?.value.trim() || "";
  const role = document.getElementById("usr-edit-role")?.value || "operator";
  const password = document.getElementById("usr-edit-password")?.value || "";
  if (!username) return showToast("请填写用户名");
  try {
    const res = await api("/api/auth/users", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, display_name, role, password }),
    });
    state.rbacUsers = { auth_enabled: res.auth_enabled, users: res.users || [] };
    if (document.getElementById("usr-edit-password")) document.getElementById("usr-edit-password").value = "";
    renderRbacUsers();
    const auditRes = await api("/api/audit/logs").catch(() => ({ logs: state.auditLogs }));
    state.auditLogs = auditRes.logs || [];
    renderLicenseAndAudit();
    showToast(`✅ 已保存成员 ${username}（${role}）`);
  } catch (err) {
    showToast(`保存成员失败：${err.message}`);
  }
});

document.getElementById("rbac-users-body")?.addEventListener("click", async (e) => {
  const fillBtn = e.target.closest(".btn-usr-fill");
  if (fillBtn) {
    if (document.getElementById("usr-edit-username")) document.getElementById("usr-edit-username").value = fillBtn.dataset.username || "";
    if (document.getElementById("usr-edit-display")) document.getElementById("usr-edit-display").value = fillBtn.dataset.display || "";
    if (document.getElementById("usr-edit-role")) document.getElementById("usr-edit-role").value = fillBtn.dataset.role || "operator";
    if (document.getElementById("usr-edit-password")) document.getElementById("usr-edit-password").value = "";
    showToast(`已载入成员 ${fillBtn.dataset.username}，修改角色或重设密码后点击保存`);
    return;
  }
  const delBtn = e.target.closest(".btn-usr-del");
  if (!delBtn) return;
  const uname = delBtn.dataset.username || "";
  if (!window.confirm(`确定删除成员账号「${uname}」吗？`)) return;
  try {
    const res = await api("/api/auth/users/delete", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username: uname }),
    });
    state.rbacUsers = { auth_enabled: res.auth_enabled, users: res.users || [] };
    renderRbacUsers();
    const auditRes = await api("/api/audit/logs").catch(() => ({ logs: state.auditLogs }));
    state.auditLogs = auditRes.logs || [];
    renderLicenseAndAudit();
    showToast(`🗑 已删除成员 ${uname}`);
  } catch (err) {
    showToast(`删除成员失败：${err.message}`);
  }
});
