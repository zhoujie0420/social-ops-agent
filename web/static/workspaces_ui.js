// Workspaces, Portfolio Health, Visual Skin Swatches, Brand Presets, Auth/RBAC, White-Label Branding & Approvals UI
// Loaded after app.js and calendar_ui.js, before commercial_ui.js (bootstrapApp).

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
  box.innerHTML = `${demoNote}<table class="data-table"><thead><tr><th>品牌工作区</th><th>内容 / 草稿</th><th>排期（即将 / 逾期）</th><th>待审 / 待发</th><th>最近活跃</th><th>健康度与快捷处理</th></tr></thead><tbody>${rows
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
