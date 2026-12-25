/* CarbonTrack single-page frontend.
 * Talks directly to the FastAPI backend on the same origin (/api/...).
 */

const state = {
  year: null,
  metric: "Tons of Steel Produced",
  activities: [],
  charts: {
    yoy: null,
    hotspots: null,
    trend: null,
  },
};

const PALETTE = [
  "#243b53",
  "#c05621",
  "#33658a",
  "#5f7f67",
  "#8c6d46",
  "#7a5c78",
  "#b5832d",
  "#8d96a0",
];

// Helpers
async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = Array.isArray(body.detail)
      ? body.detail.map((d) => d.msg).join("; ")
      : body.detail || `Request failed (${res.status})`;
    throw new Error(detail);
  }
  return body;
}

function fmtNum(val, decimals = 1) {
  if (val === null || val === undefined || Number.isNaN(val)) return "—";
  return Number(val).toLocaleString(undefined, {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

function kgToTonnes(kg) {
  return (kg || 0) / 1000;
}

function esc(value) {
  if (value === null || value === undefined) return "";
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function showToast(message, isError = false) {
  const el = document.getElementById("toast");
  el.textContent = message;
  el.classList.toggle("error", isError);
  el.classList.remove("hidden");
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => el.classList.add("hidden"), 4000);
}

function deltaHtml(pct, suffix = "vs prior year") {
  if (pct === null || pct === undefined) return `<span class="muted">No prior year data</span>`;
  const sign = pct > 0 ? "+" : "";
  // For emissions, going down is good; going up is bad.
  const cls = pct <= 0 ? "delta-good" : "delta-bad";
  return `<span class="${cls}">${sign}${pct.toFixed(1)}%</span> ${suffix}`;
}

// Tabs
function setupTabs() {
  document.querySelectorAll(".tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.tab;
      document.querySelectorAll(".tab").forEach((b) => b.classList.toggle("active", b === btn));
      document.querySelectorAll(".tab-panel").forEach((p) => {
        p.classList.toggle("active", p.id === `tab-${target}`);
      });

      if (btn.dataset.title) {
        document.getElementById("page-title").textContent = btn.dataset.title;
      }
      if (btn.dataset.sub) {
        document.getElementById("page-sub").textContent = btn.dataset.sub;
      }

      if (target === "records") loadRecords();
      if (target === "factors") loadFactors();
      if (target === "audit") loadAuditLog();
      if (target === "submit") loadRecentMetrics();
    });
  });
}

// Dashboard
async function loadDashboard() {
  const year = state.year;
  const metric = encodeURIComponent(state.metric);

  const [yoy, hotspots, trend, intensity] = await Promise.all([
    api(`/api/analytics/yoy?year=${year}`),
    api(`/api/analytics/hotspots?year=${year}`),
    api(`/api/analytics/monthly-trend?year=${year}`),
    api(`/api/analytics/intensity?year=${year}&metric=${metric}`).catch(() => null),
  ]);

  // Partial-year or missing-metric notice
  const notes = [];
  if (yoy.note) notes.push(yoy.note);
  if (intensity?.warnings?.length) notes.push(...intensity.warnings);
  const banner = document.getElementById("dashboard-notice");
  if (notes.length) {
    banner.textContent = notes.join(" ");
    banner.classList.remove("hidden");
  } else {
    banner.classList.add("hidden");
  }

  // KPI cards
  document.getElementById("kpi-total").textContent = `${fmtNum(kgToTonnes(yoy.total.current), 0)} tCO₂e`;
  document.getElementById("kpi-total-delta").innerHTML = deltaHtml(yoy.total.change_pct, `vs ${yoy.previous_year}`);

  const s1 = yoy.scopes.find((s) => s.scope === 1) || { current: 0, change_pct: null };
  const s2 = yoy.scopes.find((s) => s.scope === 2) || { current: 0, change_pct: null };
  document.getElementById("kpi-scope1").textContent = `${fmtNum(kgToTonnes(s1.current), 0)} tCO₂e`;
  document.getElementById("kpi-scope1-delta").innerHTML = deltaHtml(s1.change_pct, `vs ${yoy.previous_year}`);

  document.getElementById("kpi-scope2").textContent = `${fmtNum(kgToTonnes(s2.current), 0)} tCO₂e`;
  document.getElementById("kpi-scope2-delta").innerHTML = deltaHtml(s2.change_pct, `vs ${yoy.previous_year}`);

  const intLabel = document.getElementById("kpi-intensity-label");
  const intVal = document.getElementById("kpi-intensity");
  const intDelta = document.getElementById("kpi-intensity-delta");
  if (intensity && intensity.intensity !== null) {
    intLabel.textContent = `Intensity (${intensity.metric_name})`;
    intVal.textContent = `${fmtNum(intensity.intensity, 1)} ${intensity.intensity_unit}`;
    intDelta.innerHTML = deltaHtml(intensity.change_pct, `vs ${year - 1}`);
  } else {
    intLabel.textContent = "Emission Intensity";
    intVal.textContent = "—";
    intDelta.textContent = "No metric data for this year";
  }

  renderYoYChart(yoy);
  renderHotspotChart(hotspots);
  renderTrendChart(trend);
  renderHotspotTable(hotspots);
}

function renderYoYChart(yoy) {
  document.getElementById("yoy-badge").textContent = `${yoy.previous_year} vs ${yoy.current_year}`;
  const s1 = yoy.scopes.find((s) => s.scope === 1) || { previous: 0, current: 0 };
  const s2 = yoy.scopes.find((s) => s.scope === 2) || { previous: 0, current: 0 };

  if (state.charts.yoy) state.charts.yoy.destroy();
  state.charts.yoy = new Chart(document.getElementById("chart-yoy"), {
    type: "bar",
    data: {
      labels: [String(yoy.previous_year), String(yoy.current_year)],
      datasets: [
        {
          label: "Scope 1 (Direct)",
          data: [kgToTonnes(s1.previous), kgToTonnes(s1.current)],
          backgroundColor: "#c05621",
          borderRadius: 3,
          maxBarThickness: 72,
        },
        {
          label: "Scope 2 (Purchased Energy)",
          data: [kgToTonnes(s2.previous), kgToTonnes(s2.current)],
          backgroundColor: "#33658a",
          borderRadius: 3,
          maxBarThickness: 72,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { position: "bottom" },
        tooltip: {
          callbacks: {
            label: (ctx) => `${ctx.dataset.label}: ${fmtNum(ctx.parsed.y, 1)} tCO₂e`,
          },
        },
      },
      scales: {
        x: { stacked: true, grid: { display: false } },
        y: {
          stacked: true,
          grid: { color: "#eceae4" },
          border: { display: false },
          title: { display: true, text: "tCO₂e" },
          ticks: { callback: (v) => fmtNum(v, 0) },
        },
      },
    },
  });
}

function renderHotspotChart(data) {
  document.getElementById("hotspot-badge").textContent = `${data.sources.length} sources`;
  if (state.charts.hotspots) state.charts.hotspots.destroy();

  state.charts.hotspots = new Chart(document.getElementById("chart-hotspots"), {
    type: "doughnut",
    data: {
      labels: data.sources.map((s) => s.source),
      datasets: [
        {
          data: data.sources.map((s) => kgToTonnes(s.co2e_kg)),
          backgroundColor: data.sources.map((_, i) => PALETTE[i % PALETTE.length]),
          borderWidth: 2,
          borderColor: "#ffffff",
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: "60%",
      plugins: {
        legend: { position: "right", labels: { boxWidth: 12, font: { size: 11.5 } } },
        tooltip: {
          callbacks: {
            label: (ctx) => {
              const item = data.sources[ctx.dataIndex];
              return `${item.source}: ${fmtNum(ctx.parsed, 1)} tCO₂e (${item.share_pct}%)`;
            },
          },
        },
      },
    },
  });
}

function renderTrendChart(trend) {
  document.getElementById("trend-badge").textContent = String(trend.year);
  if (state.charts.trend) state.charts.trend.destroy();

  state.charts.trend = new Chart(document.getElementById("chart-trend"), {
    type: "line",
    data: {
      labels: trend.months.map((m) => m.label),
      datasets: [
        {
          label: "Total (Scope 1 + 2)",
          data: trend.months.map((m) => (m.has_data ? kgToTonnes(m.total) : null)),
          borderColor: "#243b53",
          backgroundColor: "rgba(36, 59, 83, 0.08)",
          fill: true,
          tension: 0.25,
          borderWidth: 2.2,
          pointRadius: 3,
        },
        {
          label: "Scope 1",
          data: trend.months.map((m) => (m.has_data ? kgToTonnes(m.scope_1) : null)),
          borderColor: "#c05621",
          borderDash: [5, 4],
          tension: 0.25,
          borderWidth: 1.7,
          pointRadius: 2.5,
        },
        {
          label: "Scope 2",
          data: trend.months.map((m) => (m.has_data ? kgToTonnes(m.scope_2) : null)),
          borderColor: "#33658a",
          borderDash: [5, 4],
          tension: 0.25,
          borderWidth: 1.7,
          pointRadius: 2.5,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { position: "bottom" },
        tooltip: {
          callbacks: {
            label: (ctx) => `${ctx.dataset.label}: ${fmtNum(ctx.parsed.y, 1)} tCO₂e`,
          },
        },
      },
      scales: {
        x: { grid: { display: false } },
        y: {
          grid: { color: "#eceae4" },
          border: { display: false },
          title: { display: true, text: "tCO₂e" },
          ticks: { callback: (v) => fmtNum(v, 0) },
        },
      },
    },
  });
}

function renderHotspotTable(data) {
  const tbody = document.querySelector("#hotspots-table tbody");
  tbody.innerHTML = data.sources
    .map(
      (s) => `
      <tr>
        <td>${s.rank ?? "—"}</td>
        <td>
          <strong>${esc(s.source)}</strong>
          ${s.is_major_contributor ? '<span class="badge badge-override">Top 80%</span>' : ""}
        </td>
        <td>${s.scope ? `<span class="badge badge-scope${s.scope}">Scope ${s.scope}</span>` : "—"}</td>
        <td>${esc(s.category)}</td>
        <td class="num">${fmtNum(kgToTonnes(s.co2e_kg), 1)}</td>
        <td class="num">${s.share_pct.toFixed(1)}%</td>
        <td class="num">${s.cumulative_pct.toFixed(1)}%</td>
      </tr>`
    )
    .join("");
}

// Data Entry (Emissions & Business Metrics)
function populateActivitySelects() {
  const scopeSelect = document.getElementById("em-scope");
  const emActSelect = document.getElementById("em-activity");
  const efActSelect = document.getElementById("ef-activity");

  const renderScopedActivities = () => {
    const scope = Number(scopeSelect.value);
    const matching = state.activities.filter((a) => a.scope === scope);
    emActSelect.innerHTML = matching
      .map((a) => `<option value="${a.id}">${esc(a.name)} (${esc(a.unit)})</option>`)
      .join("");
    updateUnitLabel();
    previewFactor();
  };

  scopeSelect.addEventListener("change", renderScopedActivities);
  emActSelect.addEventListener("change", () => {
    updateUnitLabel();
    previewFactor();
  });
  document.getElementById("em-date").addEventListener("change", previewFactor);
  document.getElementById("em-quantity").addEventListener("input", previewFactor);

  efActSelect.innerHTML = state.activities
    .map((a) => `<option value="${a.id}">[Scope ${a.scope}] ${esc(a.name)} (${esc(a.unit)})</option>`)
    .join("");

  renderScopedActivities();
}

function updateUnitLabel() {
  const id = Number(document.getElementById("em-activity").value);
  const act = state.activities.find((a) => a.id === id);
  document.getElementById("em-unit-label").textContent = act ? act.unit : "—";
}

async function previewFactor() {
  const box = document.getElementById("factor-preview");
  const activityId = document.getElementById("em-activity").value;
  const onDate = document.getElementById("em-date").value;
  const qty = Number(document.getElementById("em-quantity").value);

  if (!activityId || !onDate) {
    box.classList.remove("error");
    box.textContent = "Pick an activity and date to preview the historical emission factor.";
    return;
  }

  try {
    const res = await api(`/api/factors/resolve?activity_id=${activityId}&on_date=${onDate}`);
    const f = res.factor;
    const windowText = `${f.valid_from} to ${f.valid_to || "present"}`;
    let estimate = "";
    if (qty > 0) {
      const kg = qty * f.co2e_per_unit;
      estimate = ` · Estimated output: <strong>${fmtNum(kg, 2)} kgCO₂e</strong> (${fmtNum(kg / 1000, 3)} tCO₂e)`;
    }
    box.classList.remove("error");
    box.innerHTML =
      `Historical factor applied: <strong>v${f.version} (${f.co2e_per_unit} ${esc(f.unit)})</strong> ` +
      `valid ${windowText} · <em>${esc(f.source)}</em>${estimate}`;
  } catch (err) {
    box.classList.add("error");
    box.textContent = err.message;
  }
}

function setupForms() {
  // Default dates to today
  const today = new Date().toISOString().slice(0, 10);
  document.getElementById("em-date").value = today;
  document.getElementById("bm-date").value = today;
  document.getElementById("ef-from").value = today;

  // Emission submission
  document.getElementById("emission-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const scope = Number(document.getElementById("em-scope").value);
    const endpoint = scope === 1 ? "/api/emissions/scope-1" : "/api/emissions/scope-2";
    try {
      const created = await api(endpoint, {
        method: "POST",
        body: JSON.stringify({
          activity_id: Number(document.getElementById("em-activity").value),
          activity_date: document.getElementById("em-date").value,
          quantity: Number(document.getElementById("em-quantity").value),
          facility: document.getElementById("em-facility").value,
          notes: document.getElementById("em-notes").value,
          entered_by: document.getElementById("em-actor").value,
        }),
      });
      showToast(
        `Saved #${created.id}: ${fmtNum(created.co2e_kg, 1)} kgCO₂e using factor v${created.factor.version}`
      );
      document.getElementById("em-quantity").value = "";
      document.getElementById("em-notes").value = "";
      await refreshSelectorsAndDashboard();
    } catch (err) {
      showToast(err.message, true);
    }
  });

  // Business metric submission
  document.getElementById("metric-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const res = await api("/api/business-metrics", {
        method: "POST",
        body: JSON.stringify({
          metric_name: document.getElementById("bm-name").value,
          date: document.getElementById("bm-date").value,
          value: Number(document.getElementById("bm-value").value),
          unit: document.getElementById("bm-unit").value,
          aggregation: document.getElementById("bm-agg").value,
          entered_by: document.getElementById("bm-actor").value,
        }),
      });
      showToast(res.created ? "Business metric saved." : "Existing period metric updated (audited).");
      document.getElementById("bm-value").value = "";
      await Promise.all([loadRecentMetrics(), refreshSelectorsAndDashboard()]);
    } catch (err) {
      showToast(err.message, true);
    }
  });

  // Publish new emission factor version
  document.getElementById("factor-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const validTo = document.getElementById("ef-to").value || null;
    try {
      const res = await api("/api/factors", {
        method: "POST",
        body: JSON.stringify({
          activity_id: Number(document.getElementById("ef-activity").value),
          co2e_per_unit: Number(document.getElementById("ef-value").value),
          source: document.getElementById("ef-source").value,
          valid_from: document.getElementById("ef-from").value,
          valid_to: validTo,
          notes: document.getElementById("ef-notes").value || null,
          created_by: document.getElementById("ef-actor").value,
        }),
      });
      showToast(`Published v${res.factor.version} for ${res.factor.activity_name}.`);
      document.getElementById("ef-value").value = "";
      document.getElementById("ef-source").value = "";
      document.getElementById("ef-notes").value = "";
      loadFactors();
    } catch (err) {
      showToast(err.message, true);
    }
  });
}

async function loadRecentMetrics() {
  const items = await api("/api/business-metrics?limit=15");
  const tbody = document.querySelector("#metrics-table tbody");
  tbody.innerHTML = items
    .map(
      (m) => `
      <tr>
        <td>${esc(m.metric_date)}</td>
        <td>${esc(m.metric_name)}</td>
        <td class="num">${fmtNum(m.value, 0)}</td>
        <td>${esc(m.unit)}</td>
      </tr>`
    )
    .join("");
}

// Records & Manual Overrides
async function loadRecords() {
  const scope = document.getElementById("rec-scope-filter").value;
  const overridden = document.getElementById("rec-override-filter").value;
  const params = new URLSearchParams({ year: state.year, limit: 60 });
  if (scope) params.set("scope", scope);
  if (overridden) params.set("overridden", overridden);

  const data = await api(`/api/emissions?${params}`);
  const tbody = document.querySelector("#records-table tbody");
  const shortSection = (facility) => {
    if (!facility) return "—";
    return facility.replace(/^Central Steel Plant\s*-\s*/i, "");
  };

  tbody.innerHTML = data.items
    .map(
      (r) => `
      <tr>
        <td class="num">#${r.id}</td>
        <td class="nowrap">${esc(r.activity_date)}</td>
        <td class="nowrap">${esc(shortSection(r.facility))}</td>
        <td><span class="badge badge-scope${r.scope}">Scope ${r.scope}</span></td>
        <td>${esc(r.activity_name)}</td>
        <td class="num">${fmtNum(r.quantity, 1)} ${esc(r.unit)}</td>
        <td>v${r.factor.version} (${r.factor.co2e_per_unit})</td>
        <td class="num">${fmtNum(r.calculated_co2e_kg, 1)}</td>
        <td class="num">
          <strong>${fmtNum(r.co2e_kg, 1)}</strong>
          ${r.is_overridden ? '<span class="badge badge-override">Overridden</span>' : ""}
        </td>
        <td>
          <button class="btn btn-ghost btn-sm" data-override-id="${r.id}">Override</button>
        </td>
      </tr>`
    )
    .join("");

  document.getElementById("records-footer").textContent =
    `Showing ${data.items.length} of ${data.total} records for ${state.year}.`;

  tbody.querySelectorAll("[data-override-id]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const rec = data.items.find((x) => x.id === Number(btn.dataset.overrideId));
      openOverrideModal(rec);
    });
  });
}

function openOverrideModal(record) {
  document.getElementById("ov-id").value = record.id;
  document.getElementById("modal-subtitle").textContent =
    `Record #${record.id} · ${record.activity_name} (Scope ${record.scope}) · Calculated ${fmtNum(record.calculated_co2e_kg, 1)} kgCO₂e`;
  document.getElementById("ov-quantity").value = record.quantity;
  document.getElementById("ov-date").value = record.activity_date;
  document.getElementById("ov-co2e").value = record.override_co2e_kg ?? "";
  document.getElementById("ov-reason").value = "";
  document.getElementById("ov-revert-btn").classList.toggle("hidden", !record.is_overridden);
  document.getElementById("override-modal").classList.remove("hidden");
}

function closeOverrideModal() {
  document.getElementById("override-modal").classList.add("hidden");
}

function setupOverrideModal() {
  document.getElementById("modal-close").addEventListener("click", closeOverrideModal);
  document.getElementById("ov-cancel-btn").addEventListener("click", closeOverrideModal);
  document.querySelector("#override-modal .modal-backdrop").addEventListener("click", closeOverrideModal);

  document.getElementById("override-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const id = document.getElementById("ov-id").value;
    const payload = {
      quantity: Number(document.getElementById("ov-quantity").value) || null,
      activity_date: document.getElementById("ov-date").value || null,
      reason: document.getElementById("ov-reason").value,
      changed_by: document.getElementById("ov-actor").value,
    };
    const manualCo2e = document.getElementById("ov-co2e").value;
    if (manualCo2e !== "") payload.co2e_kg = Number(manualCo2e);

    try {
      await api(`/api/emissions/${id}/override`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      });
      closeOverrideModal();
      showToast(`Override saved for record #${id} and recorded in audit trail.`);
      await Promise.all([loadRecords(), loadDashboard()]);
    } catch (err) {
      showToast(err.message, true);
    }
  });

  document.getElementById("ov-revert-btn").addEventListener("click", async () => {
    const id = document.getElementById("ov-id").value;
    const reason = document.getElementById("ov-reason").value.trim();
    if (reason.length < 5) {
      showToast("Please enter a reason (at least 5 characters) before reverting.", true);
      return;
    }
    try {
      await api(`/api/emissions/${id}/override/revert`, {
        method: "POST",
        body: JSON.stringify({
          reason,
          changed_by: document.getElementById("ov-actor").value,
        }),
      });
      closeOverrideModal();
      showToast(`Reverted manual override on record #${id}.`);
      await Promise.all([loadRecords(), loadDashboard()]);
    } catch (err) {
      showToast(err.message, true);
    }
  });
}

// Emission Factors & Audit Trail
async function loadFactors() {
  const status = document.getElementById("factor-status-filter").value;
  const query = status ? `?status=${status}` : "";
  const items = await api(`/api/factors${query}`);
  const tbody = document.querySelector("#factors-table tbody");
  tbody.innerHTML = items
    .map(
      (f) => `
      <tr>
        <td><strong>${esc(f.activity_name)}</strong></td>
        <td><span class="badge badge-scope${f.scope}">Scope ${f.scope}</span></td>
        <td>v${f.version}</td>
        <td class="num">${f.co2e_per_unit} ${esc(f.unit)}</td>
        <td>${esc(f.valid_from)} &rarr; ${esc(f.valid_to || "Present")}</td>
        <td><span class="badge badge-${f.status}">${esc(f.status)}</span></td>
        <td>${esc(f.source)}</td>
      </tr>`
    )
    .join("");
}

async function loadAuditLog() {
  const action = document.getElementById("audit-action-filter").value;
  const query = action ? `?action=${action}&limit=100` : "?limit=100";
  const data = await api(`/api/audit-log${query}`);
  const tbody = document.querySelector("#audit-table tbody");

  const formatVal = (v) => {
    if (v === null || v === undefined) return "—";
    if (typeof v === "object") return esc(JSON.stringify(v));
    return esc(String(v));
  };

  tbody.innerHTML = data.items
    .map(
      (e) => `
      <tr>
        <td>${esc((e.changed_at || "").replace("T", " ").slice(0, 19))}</td>
        <td><span class="badge">${esc(e.action)}</span></td>
        <td>${esc(e.entity_type)} #${e.entity_id}</td>
        <td>${esc(e.field_name || "—")}</td>
        <td class="num">${formatVal(e.old_value)}</td>
        <td class="num">${formatVal(e.new_value)}</td>
        <td>${esc(e.reason || "—")}</td>
        <td>${esc(e.changed_by)}</td>
      </tr>`
    )
    .join("");
}

// Boot
async function refreshSelectorsAndDashboard() {
  const [yearInfo, metricNames] = await Promise.all([
    api("/api/analytics/years"),
    api("/api/business-metrics/names"),
  ]);

  const yearSelect = document.getElementById("year-select");
  const prevYear = state.year;
  state.year = prevYear && yearInfo.years.includes(prevYear) ? prevYear : yearInfo.latest;
  yearSelect.innerHTML = yearInfo.years
    .slice()
    .reverse()
    .map((y) => `<option value="${y}" ${y === state.year ? "selected" : ""}>${y}</option>`)
    .join("");

  const metricSelect = document.getElementById("metric-select");
  if (metricNames.length) {
    if (!metricNames.some((m) => m.metric_name === state.metric)) {
      state.metric = metricNames[0].metric_name;
    }
    metricSelect.innerHTML = metricNames
      .map(
        (m) =>
          `<option value="${esc(m.metric_name)}" ${m.metric_name === state.metric ? "selected" : ""}>${esc(m.metric_name)}</option>`
      )
      .join("");
  }

  await loadDashboard();
}

async function init() {
  setupTabs();
  setupOverrideModal();

  state.activities = await api("/api/activities");
  populateActivitySelects();
  setupForms();

  document.getElementById("year-select").addEventListener("change", (e) => {
    state.year = Number(e.target.value);
    loadDashboard();
    if (document.getElementById("tab-records").classList.contains("active")) loadRecords();
  });
  document.getElementById("metric-select").addEventListener("change", (e) => {
    state.metric = e.target.value;
    loadDashboard();
  });
  document.getElementById("rec-scope-filter").addEventListener("change", loadRecords);
  document.getElementById("rec-override-filter").addEventListener("change", loadRecords);
  document.getElementById("factor-status-filter").addEventListener("change", loadFactors);
  document.getElementById("audit-action-filter").addEventListener("change", loadAuditLog);

  await refreshSelectorsAndDashboard();
  await loadRecentMetrics();
}

init().catch((err) => showToast(`Failed to initialize: ${err.message}`, true));
