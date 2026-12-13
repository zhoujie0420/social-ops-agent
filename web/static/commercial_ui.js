// Commercial, Publishing Queue, Scheduler, Media Library, Render Pool, Overseas OAuth 2.0 & Team RBAC UI
// Loaded after app.js; invokes bootstrapApp() once all module renderers are registered.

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

bootstrapApp().catch((err) => showToast(`加载失败：${err.message}`));
