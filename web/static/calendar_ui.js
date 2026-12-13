// Content Calendar (Month/Week/Agenda), Batch Date Shift, Report Export & CSV Metrics Backfill UI
// Loaded after app.js and before commercial_ui.js (bootstrapApp).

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
