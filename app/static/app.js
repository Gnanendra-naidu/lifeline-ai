const AGENT_CATALOG = [
  {
    agent_id: "weather_sentinel",
    step_number: 1,
    agent_name: "Weather Sentinel",
    role: "Meteorology & Hazard Intelligence",
  },
  {
    agent_id: "supply_atlas",
    step_number: 2,
    agent_name: "Supply Atlas",
    role: "Inventory & Fleet Allocation",
  },
  {
    agent_id: "route_navigator",
    step_number: 3,
    agent_name: "Route Navigator",
    role: "Corridor Safety & ETA Optimization",
  },
  {
    agent_id: "dispatch_commander",
    step_number: 4,
    agent_name: "Dispatch Commander",
    role: "Autonomous Authorization & Action Plan",
  },
];

let presetsCache = [];
let activePresetId = null;
let slowNoticeCount = 0;

function updateWakeupNotice() {
  const noticeEl = document.getElementById("wakeupNotice");
  if (!noticeEl) return;
  if (slowNoticeCount > 0) {
    noticeEl.textContent =
      "Waking up Render AI backend, please wait up to 50 seconds on first request...";
    noticeEl.hidden = false;
  } else {
    noticeEl.hidden = true;
  }
}

async function apiFetch(path, options = {}) {
  const baseUrl = typeof API_BASE_URL !== "undefined" ? API_BASE_URL : "";
  const url = `${baseUrl}${path}`;
  let triggeredSlowNotice = false;
  const timerId = window.setTimeout(() => {
    triggeredSlowNotice = true;
    slowNoticeCount += 1;
    updateWakeupNotice();
  }, 4000);

  try {
    return await fetch(url, options);
  } finally {
    window.clearTimeout(timerId);
    if (triggeredSlowNotice) {
      slowNoticeCount = Math.max(0, slowNoticeCount - 1);
      updateWakeupNotice();
    }
  }
}

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function sanitizeExternalUrl(rawUrl) {
  try {
    const parsed = new URL(String(rawUrl || ""));
    return parsed.protocol === "https:" ? parsed.toString() : "#";
  } catch {
    return "#";
  }
}

function renderGoogleStatus(status) {
  const geminiEl = document.getElementById("pillGemini");
  const mapsEl = document.getElementById("pillMaps");

  if (status.gemini_api_configured) {
    geminiEl.textContent = `Gemini GenAI: LIVE (${status.gemini_model})`;
    geminiEl.className = "service-pill pill-ok";
  } else {
    geminiEl.textContent = `Gemini GenAI: Hybrid Fallback (${status.gemini_model})`;
    geminiEl.className = "service-pill";
  }

  if (status.google_maps_routes_configured) {
    mapsEl.textContent = "Google Maps Routes API: LIVE";
    mapsEl.className = "service-pill pill-ok";
  } else {
    mapsEl.textContent = "Google Maps Directions: Enabled";
    mapsEl.className = "service-pill pill-live";
  }
}

function setSwarmPill(stateText, running = false) {
  const el = document.getElementById("pillSwarmState");
  el.textContent = stateText;
  el.className = running ? "service-pill pill-running" : "service-pill pill-live";
}

function renderInitialAgentCards(activeId = null, completedSteps = {}) {
  const grid = document.getElementById("agentCardsGrid");
  grid.innerHTML = AGENT_CATALOG.map((meta) => {
    const step = completedSteps[meta.agent_id];
    const isAnalyzing = activeId === meta.agent_id && !step;
    const statusLabel = step ? "COMPLETE" : isAnalyzing ? "ANALYZING..." : "STANDBY";
    const statusClass = step
      ? "badge-safe"
      : isAnalyzing
      ? "badge-caution"
      : "badge-muted";
    const cardClass = step ? "complete" : isAnalyzing ? "analyzing" : "";

    const metricsHtml = step
      ? Object.entries(step.key_metrics || {})
          .slice(0, 4)
          .map(
            ([k, v]) =>
              `<span class="chip">${escapeHtml(k)}: <strong>${escapeHtml(v)}</strong></span>`
          )
          .join("")
      : "";

    const traceHtml = step
      ? `<ul class="reasoning-list">${(step.reasoning_trace || [])
          .map((line) => `<li>${escapeHtml(line)}</li>`)
          .join("")}</ul>`
      : `<p class="agent-summary">${
          isAnalyzing
            ? "Evaluating telemetry, constraints, and cross-agent signals..."
            : "Ready for swarm trigger."
        }</p>`;

    return `
      <article class="agent-card ${cardClass}" id="card-${meta.agent_id}">
        <div class="agent-head">
          <div>
            <div class="agent-title">${meta.step_number}. ${escapeHtml(meta.agent_name)}</div>
            <div class="agent-role">${escapeHtml(meta.role)}</div>
          </div>
          <span class="badge ${statusClass}">${statusLabel}</span>
        </div>
        ${
          step
            ? `<div class="agent-meta-row">
                <span class="chip">${step.duration_ms} ms</span>
                <span class="chip">Conf ${(step.confidence * 100).toFixed(0)}%</span>
                <span class="chip">${escapeHtml(step.google_service_used)}</span>
              </div>
              <p class="agent-summary">${escapeHtml(step.summary)}</p>`
            : ""
        }
        ${metricsHtml ? `<div class="agent-meta-row">${metricsHtml}</div>` : ""}
        ${traceHtml}
      </article>
    `;
  }).join("");
}

function renderSupplyTable(supplyReport) {
  const tbody = document.getElementById("supplyTableBody");
  const badge = document.getElementById("supplySummaryBadge");

  badge.textContent = `Fulfillment: ${supplyReport.overall_fulfillment_pct}% • ${supplyReport.total_allocated_weight_kg.toLocaleString()} kg`;
  badge.className =
    supplyReport.overall_fulfillment_pct >= 95
      ? "badge badge-safe"
      : supplyReport.overall_fulfillment_pct >= 60
      ? "badge badge-caution"
      : "badge badge-danger";

  tbody.innerHTML = supplyReport.allocations
    .map((item) => {
      const statusBadge =
        item.status === "FULL"
          ? "badge-safe"
          : item.status === "PARTIAL"
          ? "badge-caution"
          : "badge-danger";
      return `
        <tr>
          <td><strong>${escapeHtml(item.label)}</strong></td>
          <td>${item.requested_qty.toLocaleString()} ${escapeHtml(item.unit)}</td>
          <td>${item.allocated_qty.toLocaleString()} ${escapeHtml(item.unit)}</td>
          <td>${escapeHtml(item.warehouse_name)}</td>
          <td>${item.total_weight_kg.toLocaleString()} kg</td>
          <td>${item.fulfillment_pct}%</td>
          <td><span class="badge ${statusBadge}">${escapeHtml(item.status)}</span></td>
        </tr>
      `;
    })
    .join("");
}

function renderRoutes(routeReport) {
  const container = document.getElementById("routePanelBody");
  const etaBadge = document.getElementById("routeEtaBadge");

  etaBadge.textContent = `ETA: ${routeReport.eta_minutes} min • Safety ${routeReport.safety_score}/100`;
  etaBadge.className =
    routeReport.safety_score >= 85 ? "badge badge-safe" : "badge badge-caution";

  const corridors = [routeReport.selected_corridor, ...(routeReport.alternative_corridors || [])];
  container.className = "corridor-list";
  container.innerHTML = corridors
    .map((corridor, idx) => {
      const isSelected = idx === 0;
      const statusClass =
        corridor.status === "CLEAR"
          ? "badge-safe"
          : corridor.status === "CAUTION"
          ? "badge-caution"
          : "badge-danger";
      const cardClass = isSelected
        ? "selected"
        : corridor.status === "BLOCKED"
        ? "blocked"
        : "";

      const badgesHtml = (corridor.hazard_badges || [])
        .map((hb) => {
          const hbClass =
            hb.severity === "SAFE"
              ? "badge-safe"
              : hb.severity === "CAUTION"
              ? "badge-caution"
              : "badge-danger";
          return `<span class="badge ${hbClass}" title="${escapeHtml(hb.detail)}">${escapeHtml(
            hb.label
          )}: ${escapeHtml(hb.detail)}</span>`;
        })
        .join("");

      return `
        <div class="corridor-card ${cardClass}">
          <div class="corridor-top">
            <div class="corridor-name">
              ${isSelected ? "★ SELECTED CORRIDOR — " : ""}${escapeHtml(corridor.corridor_name)}
            </div>
            <span class="badge ${statusClass}">${escapeHtml(corridor.status)} • ${escapeHtml(
        corridor.transport_mode
      )}</span>
          </div>
          <div class="corridor-stats">
            <span>Origin: ${escapeHtml(corridor.origin_name)}</span>
            <span>Distance: ${corridor.distance_km} km</span>
            <span>ETA: ${corridor.eta_minutes} min</span>
            <span>Safety: ${corridor.safety_score}/100</span>
            <span>Waypoints: ${escapeHtml((corridor.waypoints || []).join(" → "))}</span>
          </div>
          <div class="hazard-badge-row">${badgesHtml}</div>
          <a class="maps-link" href="${escapeHtml(
            sanitizeExternalUrl(corridor.google_maps_url)
          )}" target="_blank" rel="noopener noreferrer" aria-label="Open ${escapeHtml(
        corridor.corridor_name
      )} corridor in Google Maps">
            Open Corridor in Google Maps ↗
          </a>
        </div>
      `;
    })
    .join("");
}

function renderTelemetry(fleet) {
  const grid = document.getElementById("telemetryGrid");
  const badge = document.getElementById("fleetActiveBadge");
  const deployedCount = fleet.filter((v) => v.status !== "STANDBY").length;
  badge.textContent =
    deployedCount > 0 ? `${deployedCount} DEPLOYED / ${fleet.length} TOTAL` : `${fleet.length} STANDBY`;
  badge.className = deployedCount > 0 ? "badge badge-info" : "badge badge-muted";

  const sortedFleet = [...fleet].sort((a, b) => {
    const aActive = a.status === "STANDBY" ? 1 : 0;
    const bActive = b.status === "STANDBY" ? 1 : 0;
    return aActive - bActive;
  });

  grid.innerHTML = sortedFleet
    .map((v) => {
      const deployed = v.status !== "STANDBY";
      const statusBadge =
        v.status === "AIRBORNE"
          ? "badge-info"
          : v.status === "DISPATCHED" || v.status === "EN_ROUTE"
          ? "badge-safe"
          : "badge-muted";
      return `
        <div class="telemetry-card ${deployed ? "deployed" : ""}">
          <div class="telemetry-top">
            <span class="callsign">${escapeHtml(v.callsign)}</span>
            <span class="badge ${statusBadge}">${escapeHtml(v.status)}</span>
          </div>
          <div class="telemetry-sub">${escapeHtml(v.vehicle_type)} • ${escapeHtml(v.home_hub)}</div>
          <div class="progress-track">
            <div class="progress-fill" style="width: ${Math.min(100, v.utilization_pct)}%"></div>
          </div>
          <div class="telemetry-metrics">
            <span>Load: ${v.assigned_load_kg.toLocaleString()}/${v.capacity_kg.toLocaleString()} kg</span>
            <span>Fuel/Bat: ${v.fuel_or_battery_pct}%</span>
          </div>
          <div class="telemetry-metrics">
            <span>GPS: ${v.coordinates.lat.toFixed(3)}, ${v.coordinates.lon.toFixed(3)}</span>
            <span>${escapeHtml(v.telemetry_health)}</span>
          </div>
        </div>
      `;
    })
    .join("");
}

function renderDispatchOrder(order) {
  const badgesEl = document.getElementById("orderBadges");
  const bodyEl = document.getElementById("dispatchOrderBody");
  const approved = order.approval_status === "AUTO_APPROVED";

  badgesEl.innerHTML = `
    <span class="badge badge-info">${escapeHtml(order.dispatch_id)}</span>
    <span class="badge ${
      order.priority_level === "P0_IMMEDIATE" ? "badge-danger" : "badge-caution"
    }">${escapeHtml(order.priority_level)}</span>
    <span class="badge ${approved ? "badge-safe" : "badge-caution"}">${escapeHtml(
    order.approval_status
  )}</span>
  `;

  bodyEl.className = "dispatch-body";
  bodyEl.innerHTML = `
    <div class="dispatch-summary-banner ${approved ? "" : "flagged"}">
      <p class="dispatch-brief">${escapeHtml(order.human_readable_brief)}</p>
      <p class="dispatch-rationale"><strong>Policy Gate:</strong> ${escapeHtml(
        order.approval_rationale
      )}</p>
    </div>
    <ol class="action-plan-list">
      ${(order.action_plan || []).map((step) => `<li>${escapeHtml(step)}</li>`).join("")}
    </ol>
  `;
}

function renderApprovalLog(entries) {
  const tbody = document.getElementById("approvalLogBody");
  const countBadge = document.getElementById("approvalCountBadge");
  countBadge.textContent = `${entries.length} ${entries.length === 1 ? "ENTRY" : "ENTRIES"}`;

  if (!entries.length) {
    tbody.innerHTML =
      '<tr><td colspan="8" class="empty-cell">No autonomous dispatches logged in this session yet.</td></tr>';
    return;
  }

  tbody.innerHTML = entries
    .map((entry) => {
      const approved = entry.approval_status === "AUTO_APPROVED";
      const ts = new Date(entry.timestamp).toISOString().replace("T", " ").slice(0, 19);
      return `
        <tr>
          <td><code>${escapeHtml(entry.dispatch_id)}</code></td>
          <td><code>${escapeHtml(ts)}</code></td>
          <td>${escapeHtml(entry.zone_name)}</td>
          <td><span class="badge badge-info">${escapeHtml(entry.priority_level)}</span></td>
          <td><span class="badge ${approved ? "badge-safe" : "badge-caution"}">${escapeHtml(
        entry.approval_status
      )}</span></td>
          <td>${escapeHtml(entry.selected_corridor)} (${entry.eta_minutes}m)</td>
          <td>${escapeHtml((entry.assigned_callsigns || []).join(", "))}</td>
          <td>${escapeHtml(entry.rationale)}</td>
        </tr>
      `;
    })
    .join("");
}

function populateFormFromRequest(req) {
  document.getElementById("zoneName").value = req.zone_name;
  document.getElementById("regionCode").value = req.region_code;
  document.getElementById("disasterType").value = req.disaster_type;
  document.getElementById("severityHint").value = req.severity_hint;
  document.getElementById("coordLat").value = req.coordinates.lat;
  document.getElementById("coordLon").value = req.coordinates.lon;
  document.getElementById("affectedPop").value = req.affected_population;
  document.getElementById("medicalKits").value = req.supplies.medical_kits;
  document.getElementById("cleanWater").value = req.supplies.clean_water_liters;
  document.getElementById("foodRations").value = req.supplies.food_rations;
  document.getElementById("generators").value = req.supplies.generators;
  document.getElementById("specialNotes").value = req.special_notes || "";
}

function buildRequestFromForm() {
  return {
    scenario_id: activePresetId,
    zone_name: document.getElementById("zoneName").value.trim(),
    region_code: document.getElementById("regionCode").value,
    disaster_type: document.getElementById("disasterType").value,
    severity_hint: document.getElementById("severityHint").value,
    affected_population: Number(document.getElementById("affectedPop").value),
    coordinates: {
      lat: Number(document.getElementById("coordLat").value),
      lon: Number(document.getElementById("coordLon").value),
    },
    supplies: {
      medical_kits: Number(document.getElementById("medicalKits").value),
      clean_water_liters: Number(document.getElementById("cleanWater").value),
      food_rations: Number(document.getElementById("foodRations").value),
      generators: Number(document.getElementById("generators").value),
    },
    special_notes: document.getElementById("specialNotes").value.trim(),
  };
}

async function runSwarmStreaming(requestPayload) {
  const launchBtn = document.getElementById("launchSwarmBtn");
  const runMeta = document.getElementById("runMetaLabel");
  launchBtn.disabled = true;
  setSwarmPill("SWARM EXECUTING...", true);
  runMeta.textContent = `Running 4-agent pipeline for ${requestPayload.zone_name}...`;

  const completedSteps = {};
  renderInitialAgentCards("weather_sentinel", completedSteps);

  try {
    const response = await apiFetch("/api/dispatch/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(requestPayload),
    });

    if (!response.ok || !response.body) {
      throw new Error(`Swarm stream failed with status ${response.status}`);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let currentEvent = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() || "";

      for (const rawLine of lines) {
        const line = rawLine.trimEnd();
        if (line.startsWith("event:")) {
          currentEvent = line.slice(6).trim();
        } else if (line.startsWith("data:")) {
          const dataStr = line.slice(5).trim();
          if (!dataStr) continue;
          const payload = JSON.parse(dataStr);

          if (currentEvent === "agent_started") {
            renderInitialAgentCards(payload.agent_id, completedSteps);
          } else if (currentEvent === "agent_completed") {
            completedSteps[payload.agent_id] = payload.step;
            renderInitialAgentCards(null, completedSteps);
            if (payload.supply_report) renderSupplyTable(payload.supply_report);
            if (payload.fleet_telemetry) renderTelemetry(payload.fleet_telemetry);
            if (payload.route_report) renderRoutes(payload.route_report);
            if (payload.dispatch_order) renderDispatchOrder(payload.dispatch_order);
          } else if (currentEvent === "swarm_completed") {
            renderGoogleStatus(payload.google_services);
            renderApprovalLog(payload.approval_log || []);
            runMeta.textContent = `Run ${payload.run_id} • Mode: ${payload.execution_mode}`;
            setSwarmPill("DISPATCH READY", false);
            await fetchRecentDispatches();
          }
        }
      }
    }
  } catch (err) {
    runMeta.textContent = `Error: ${err.message}`;
    setSwarmPill("SWARM ERROR", false);
  } finally {
    launchBtn.disabled = false;
  }
}

function renderPresets(presets) {
  const grid = document.getElementById("presetGrid");
  grid.innerHTML = presets
    .map((preset) => {
      const isCrit = preset.badge.includes("CRITICAL");
      return `
        <button
          type="button"
          class="preset-card"
          data-preset-id="${escapeHtml(preset.id)}"
          aria-pressed="false"
          aria-label="Run ${escapeHtml(preset.title)} disaster preset scenario"
        >
          <div class="preset-top">
            <span class="preset-title">${escapeHtml(preset.title)}</span>
            <span class="badge ${isCrit ? "badge-danger" : "badge-caution"}">${escapeHtml(
        preset.badge
      )}</span>
          </div>
          <div class="preset-sub">${escapeHtml(preset.subtitle)}</div>
          <div class="preset-cta">One-Click Autonomous Swarm Test →</div>
        </button>
      `;
    })
    .join("");

  grid.querySelectorAll(".preset-card").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = btn.getAttribute("data-preset-id");
      const preset = presetsCache.find((p) => p.id === id);
      if (!preset) return;
      activePresetId = preset.id;
      grid.querySelectorAll(".preset-card").forEach((c) => {
        c.classList.remove("active");
        c.setAttribute("aria-pressed", "false");
      });
      btn.classList.add("active");
      btn.setAttribute("aria-pressed", "true");
      populateFormFromRequest(preset.request);
      runSwarmStreaming(preset.request);
    });
  });
}

function renderRecentDispatches(payload) {
  const tbody = document.getElementById("dbHistoryBody");
  const badge = document.getElementById("dbStorageBadge");
  const mode = payload.storage_mode || "in_memory_fallback";
  const rows = payload.dispatches || [];

  if (mode === "supabase") {
    badge.textContent = `DB: Supabase Connected (${rows.length})`;
    badge.className = "badge badge-safe";
  } else {
    badge.textContent = `DB: In-Memory Fallback (${rows.length})`;
    badge.className = "badge badge-info";
  }

  if (!rows.length) {
    tbody.innerHTML =
      '<tr><td colspan="7" class="empty-cell">No persisted dispatches yet. Launch a scenario above to store the first record.</td></tr>';
    return;
  }

  tbody.innerHTML = rows
    .map((row) => {
      const ts = row.created_at
        ? new Date(row.created_at).toISOString().replace("T", " ").slice(0, 19)
        : "--";
      const sev = String(row.severity || "HIGH");
      const sevClass =
        sev === "CRITICAL" ? "badge-danger" : sev === "HIGH" ? "badge-caution" : "badge-info";
      const supply = row.supply_allocation || {};
      const route = row.safe_route || {};
      const selectedRoute = route.selected_corridor || {};
      const order = row.dispatch_order || {};
      const approved = order.approval_status === "AUTO_APPROVED";

      return `
        <tr>
          <td><code>${escapeHtml(ts)}</code></td>
          <td><strong>${escapeHtml(row.scenario_name)}</strong></td>
          <td>${escapeHtml(row.location)}</td>
          <td><span class="badge ${sevClass}">${escapeHtml(sev)}</span></td>
          <td>${escapeHtml(supply.overall_fulfillment_pct ?? "--")}% (${escapeHtml(
        supply.total_allocated_weight_kg ?? "--"
      )} kg)</td>
          <td>${escapeHtml(selectedRoute.corridor_name || order.selected_corridor_name || "--")} (${escapeHtml(
        route.eta_minutes ?? order.eta_minutes ?? "--"
      )} min)</td>
          <td>
            <code>${escapeHtml(order.dispatch_id || row.dispatch_id || "--")}</code>
            <span class="badge ${approved ? "badge-safe" : "badge-caution"}">${escapeHtml(
        order.approval_status || "--"
      )}</span>
          </td>
        </tr>
      `;
    })
    .join("");
}

async function fetchRecentDispatches() {
  try {
    const res = await apiFetch("/api/dispatches");
    if (!res.ok) return;
    const data = await res.json();
    renderRecentDispatches(data);
  } catch {
    // Keep existing table rows if transient fetch fails
  }
}

async function bootstrapDashboard() {
  renderInitialAgentCards();

  const [presetsRes, telemetryRes, dispatchesRes] = await Promise.all([
    apiFetch("/api/presets"),
    apiFetch("/api/telemetry"),
    apiFetch("/api/dispatches"),
  ]);

  presetsCache = await presetsRes.json();
  renderPresets(presetsCache);

  const telemetry = await telemetryRes.json();
  renderGoogleStatus(telemetry.google_services);
  renderTelemetry(telemetry.fleet_telemetry || []);
  renderApprovalLog(telemetry.approval_log || []);

  if (dispatchesRes.ok) {
    renderRecentDispatches(await dispatchesRes.json());
  }

  const refreshBtn = document.getElementById("refreshDispatchesBtn");
  if (refreshBtn) {
    refreshBtn.addEventListener("click", fetchRecentDispatches);
  }

  const form = document.getElementById("customRequestForm");
  form.addEventListener("input", (e) => {
    // Switching to custom edits clears preset override if user changes zone/type manually
    if (e.target && ["zoneName", "disasterType", "regionCode"].includes(e.target.id)) {
      activePresetId = null;
      document.querySelectorAll(".preset-card").forEach((c) => {
        c.classList.remove("active");
        c.setAttribute("aria-pressed", "false");
      });
    }
  });

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    runSwarmStreaming(buildRequestFromForm());
  });
}

document.addEventListener("DOMContentLoaded", bootstrapDashboard);
