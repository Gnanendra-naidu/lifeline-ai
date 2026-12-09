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

const PRESET_UI_COPY = {
  "cyclone-vizag": {
    shortTitle: "Visakhapatnam Cyclone",
    badge: "Coastal Cyclone",
    plainDesc:
      "Heavy cyclone flooding along the coast — needs rescue boats, food, and medical kits.",
  },
  "flood-bengaluru": {
    shortTitle: "Bengaluru Flash Flood",
    badge: "Urban Flood",
    plainDesc:
      "Sudden city flooding blocking main roads — needs amphibious trucks, clean water, and power.",
  },
  "landslide-wayanad": {
    shortTitle: "Wayanad Landslide",
    badge: "Mountain Airlift",
    plainDesc:
      "Landslides cut off hill roads — needs urgent helicopter airlift of trauma medical kits and rations.",
  },
};

const FALLBACK_COORDS = {
  "cyclone-vizag": [17.6868, 83.2185],
  "flood-bengaluru": [12.9716, 77.5946],
  "landslide-wayanad": [11.6854, 76.132],
};

const DEFAULT_PRESETS = [
  {
    id: "cyclone-vizag",
    title: "Coastal Cyclone Relief - Visakhapatnam",
    subtitle: "Cat-4 Cyclonic Storm Surge • NH-16 Coastal Washout",
    badge: "CYCLONE • CRITICAL",
    request: {
      scenario_id: "cyclone-vizag",
      zone_name: "Visakhapatnam Coastal Shelters",
      region_code: "VIZAG",
      disaster_type: "CYCLONE",
      severity_hint: "CRITICAL",
      affected_population: 18500,
      coordinates: { lat: 17.8861, lon: 83.4454 },
      supplies: {
        medical_kits: 140,
        clean_water_liters: 9500,
        food_rations: 4200,
        generators: 16,
      },
      special_notes:
        "Storm surge flooding along Beach Road and NH-16 coastal stretch; 3 coastal relief shelters without grid power.",
    },
  },
  {
    id: "flood-bengaluru",
    title: "Urban Flash Flood - Bengaluru",
    subtitle: "Extreme Cloudburst (118 mm/hr) • ORR & Bellandur Submerged",
    badge: "FLASH FLOOD • HIGH",
    request: {
      scenario_id: "flood-bengaluru",
      zone_name: "Bengaluru Bellandur-Koramangala Basin",
      region_code: "BLR",
      disaster_type: "FLASH_FLOOD",
      severity_hint: "HIGH",
      affected_population: 12400,
      coordinates: { lat: 12.9279, lon: 77.6762 },
      supplies: {
        medical_kits: 95,
        clean_water_liters: 11000,
        food_rations: 3600,
        generators: 14,
      },
      special_notes:
        "ORR Bellandur underpass and Silk Board junction submerged up to 1.3m.",
    },
  },
  {
    id: "landslide-wayanad",
    title: "Landslide Medical Airlift - Wayanad",
    subtitle: "Ghat Corridor Severed • Urgent Trauma Airlift to Meppadi",
    badge: "LANDSLIDE • CRITICAL",
    request: {
      scenario_id: "landslide-wayanad",
      zone_name: "Wayanad Meppadi-Chooralmala Zone",
      region_code: "WAYANAD",
      disaster_type: "LANDSLIDE",
      severity_hint: "CRITICAL",
      affected_population: 4200,
      coordinates: { lat: 11.5553, lon: 76.1355 },
      supplies: {
        medical_kits: 180,
        clean_water_liters: 1800,
        food_rations: 950,
        generators: 8,
      },
      special_notes:
        "NH-766 Thamarassery Ghat blocked by mudslides; immediate trauma medical airlift required.",
    },
  },
];

const SAFETY_PLAYBOOKS = {
  Earthquake: [
    "1. DROP onto your hands and knees immediately before shaking knocks you down.",
    "2. COVER your head and neck under a sturdy table or against an interior wall.",
    "3. HOLD ON until the shaking completely stops, then evacuate damaged structures.",
  ],
  Cyclone: [
    "1. MOVE inland or to designated elevated cyclone shelters away from coastal surge zones.",
    "2. SECURE loose outdoor items, unplug mains power, and keep emergency kits waterproof.",
    "3. STAY indoors away from windows until official all-clear alerts are issued.",
  ],
  Flood: [
    "1. CLIMB to higher floors or elevated terrain and avoid basements or underpasses.",
    "2. NEVER walk, swim, or drive through moving floodwater or downed power lines.",
    "3. DRINK only sealed/boiled water and signal rescue crews from visible high ground.",
  ],
  Landslide: [
    "1. EVACUATE steep slopes, valley drains, and debris paths immediately on rumble alerts.",
    "2. AVOID blocked ghat highways and wait at open clearings for aerial medical relief.",
    "3. WATCH for secondary mudflows during heavy monsoon rain and stay clear of riverbanks.",
  ],
};

let presetsCache = [...DEFAULT_PRESETS];
let activePresetId = null;
let slowNoticeCount = 0;
let currentTheme = "day";
let activeMapLayer = "street";
let disasterMap = null;
let baseTileLayer = null;
let overlayTileLayer = null;
let mapLayerGroup = null;
let lastMapBounds = null;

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

function updateWakeupNotice() {
  const noticeEl = document.getElementById("wakeupNotice");
  if (!noticeEl) return;
  if (slowNoticeCount > 0) {
    noticeEl.textContent = "Connecting to AI Server — waking up free instance, ~50s...";
    noticeEl.hidden = false;
  } else {
    noticeEl.hidden = true;
  }
}

async function apiFetch(path, options = {}, retries = 2) {
  const baseUrl = typeof API_BASE_URL !== "undefined" ? API_BASE_URL : "";
  const url = `${baseUrl}${path}`;
  let triggeredSlowNotice = false;
  const timerId = window.setTimeout(() => {
    triggeredSlowNotice = true;
    slowNoticeCount += 1;
    updateWakeupNotice();
  }, 3500);

  try {
    for (let attempt = 0; attempt <= retries; attempt += 1) {
      try {
        const res = await fetch(url, options);
        if ([502, 503, 504].includes(res.status) && attempt < retries) {
          if (!triggeredSlowNotice) {
            triggeredSlowNotice = true;
            slowNoticeCount += 1;
            updateWakeupNotice();
          }
          await new Promise((resolve) => window.setTimeout(resolve, 2500 * (attempt + 1)));
          continue;
        }
        return res;
      } catch (err) {
        if (attempt < retries) {
          if (!triggeredSlowNotice) {
            triggeredSlowNotice = true;
            slowNoticeCount += 1;
            updateWakeupNotice();
          }
          await new Promise((resolve) => window.setTimeout(resolve, 2500 * (attempt + 1)));
          continue;
        }
        throw err;
      }
    }
  } finally {
    window.clearTimeout(timerId);
    if (triggeredSlowNotice) {
      slowNoticeCount = Math.max(0, slowNoticeCount - 1);
      updateWakeupNotice();
    }
  }
}

function setMapLayer(layerKey) {
  activeMapLayer = layerKey;
  document.querySelectorAll(".map-layer-pill[data-map-layer]").forEach((btn) => {
    const isMatch = btn.getAttribute("data-map-layer") === layerKey;
    btn.classList.toggle("active", isMatch);
    btn.setAttribute("aria-pressed", String(isMatch));
  });

  if (!disasterMap || typeof L === "undefined") return;
  if (baseTileLayer) {
    disasterMap.removeLayer(baseTileLayer);
    baseTileLayer = null;
  }
  if (overlayTileLayer) {
    disasterMap.removeLayer(overlayTileLayer);
    overlayTileLayer = null;
  }

  if (layerKey === "satellite") {
    baseTileLayer = L.tileLayer(
      "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
      {
        attribution: "Tiles &copy; Esri World Imagery",
        maxZoom: 18,
      }
    ).addTo(disasterMap);
    overlayTileLayer = L.tileLayer(
      "https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}",
      {
        attribution: "Labels &copy; Esri",
        maxZoom: 18,
      }
    ).addTo(disasterMap);
  } else if (layerKey === "night") {
    baseTileLayer = L.tileLayer(
      "https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png",
      {
        attribution: "&copy; OpenStreetMap &copy; CARTO",
        maxZoom: 19,
      }
    ).addTo(disasterMap);
  } else {
    baseTileLayer = L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 18,
    }).addTo(disasterMap);
  }
}

function applyTheme(theme, syncMap = true) {
  currentTheme = theme === "night" ? "night" : "day";
  document.body.dataset.theme = currentTheme;

  try {
    window.localStorage.setItem("lifeline_theme", currentTheme);
  } catch {
    // Ignore storage restrictions
  }

  const label = currentTheme === "night" ? "🌙 Night Mode" : "☀️ Day Mode";
  const isNight = currentTheme === "night";

  const headerBtn = document.getElementById("themeToggleHeader");
  if (headerBtn) {
    headerBtn.textContent = label;
    headerBtn.setAttribute("aria-pressed", String(isNight));
  }
  const sidebarBtn = document.getElementById("themeToggleSidebar");
  if (sidebarBtn) {
    const span = sidebarBtn.querySelector(".nav-label");
    if (span) span.textContent = label;
    sidebarBtn.setAttribute("aria-pressed", String(isNight));
  }

  if (syncMap && activeMapLayer !== "satellite") {
    setMapLayer(isNight ? "night" : "street");
  }
}

function setMobileDrawer(open) {
  const sidebar = document.getElementById("appSidebar");
  const backdrop = document.getElementById("sidebarBackdrop");
  const menuBtn = document.getElementById("mobileMenuBtn");
  if (!sidebar || !backdrop) return;
  sidebar.classList.toggle("open", open);
  backdrop.hidden = !open;
  if (menuBtn) {
    menuBtn.setAttribute("aria-expanded", String(open));
  }
}

function switchView(viewName) {
  document.querySelectorAll(".view-section").forEach((section) => {
    const matches = section.id === `view-${viewName}`;
    section.hidden = !matches;
  });

  document.querySelectorAll(".nav-item[data-view]").forEach((btn) => {
    const isActive = btn.getAttribute("data-view") === viewName;
    btn.classList.toggle("active", isActive);
    if (isActive) {
      btn.setAttribute("aria-current", "page");
    } else {
      btn.removeAttribute("aria-current");
    }
  });

  setMobileDrawer(false);

  if (viewName === "map" && disasterMap) {
    window.setTimeout(() => {
      disasterMap.invalidateSize();
      if (lastMapBounds) {
        disasterMap.fitBounds(lastMapBounds, { padding: [55, 55], maxZoom: 12 });
      }
    }, 60);
  }
}

function renderSafetyChecklist(disasterKey) {
  const steps = SAFETY_PLAYBOOKS[disasterKey] || SAFETY_PLAYBOOKS.Earthquake;
  const checklistEl = document.getElementById("sidebarSafetyChecklist");
  if (checklistEl) {
    checklistEl.innerHTML = steps.map((step) => `<li>${escapeHtml(step)}</li>`).join("");
  }

  const guideGrid = document.getElementById("safetyGuideGrid");
  if (guideGrid) {
    guideGrid.innerHTML = Object.entries(SAFETY_PLAYBOOKS)
      .map(([name, items]) => {
        const isCurrent = name === disasterKey;
        return `
          <article class="guide-card ${isCurrent ? "highlighted" : ""}">
            <div class="agent-head">
              <h3>${escapeHtml(name)} Safety Protocol</h3>
              ${isCurrent ? '<span class="badge badge-info">Selected in Area</span>' : ""}
            </div>
            <ol class="guide-list">
              ${items.map((line) => `<li>${escapeHtml(line.replace(/^\d+\.\s*/, ""))}</li>`).join("")}
            </ol>
          </article>
        `;
      })
      .join("");
  }
}

function renderGoogleStatus(status) {
  const geminiEl = document.getElementById("pillGemini");
  const mapsEl = document.getElementById("pillMaps");
  const backendEl = document.getElementById("settingBackendUrl");
  const baseUrl = typeof API_BASE_URL !== "undefined" ? API_BASE_URL : "";

  if (backendEl) {
    backendEl.textContent = baseUrl || "Same-Origin Local FastAPI";
  }
  if (geminiEl) {
    geminiEl.textContent = status.gemini_api_configured
      ? `Gemini Live (${status.gemini_model})`
      : `Hybrid Rules (${status.gemini_model} fallback)`;
  }
  if (mapsEl) {
    mapsEl.textContent = status.google_maps_routes_configured
      ? "Google Maps Routes API v2 (Live)"
      : "Google Maps Directions + OpenStreetMap";
  }
}

function setSwarmPill(stateText, mode = "ready") {
  const el = document.getElementById("pillSwarmState");
  if (!el) return;
  el.textContent = stateText;
  if (mode === "running") {
    el.className = "status-badge status-running";
  } else if (mode === "done") {
    el.className = "status-badge status-done";
  } else {
    el.className = "status-badge status-ready";
  }
}

function updateTopHeader(title, severity = "READY") {
  const titleEl = document.getElementById("headerDisasterTitle");
  const sevEl = document.getElementById("headerSeverityBadge");
  if (titleEl) titleEl.textContent = title;
  if (sevEl) {
    sevEl.textContent = severity;
    if (severity === "CRITICAL") {
      sevEl.className = "severity-badge badge-danger";
    } else if (severity === "HIGH") {
      sevEl.className = "severity-badge badge-caution";
    } else if (severity === "MODERATE" || severity === "LOW") {
      sevEl.className = "severity-badge badge-info";
    } else {
      sevEl.className = "severity-badge badge-neutral";
    }
  }
}

function renderExecutiveSummaryPending(zoneName, severityHint = "HIGH") {
  updateTopHeader(zoneName, severityHint);
  document.getElementById("summaryScenarioHeading").textContent = `Analyzing ${zoneName}...`;
  document.getElementById("summaryPlainBrief").textContent =
    "Our 4 AI agents are checking weather hazards, matching warehouse stock, finding the safest route, and preparing the dispatch order.";
  const statusPill = document.getElementById("summaryStatusPill");
  statusPill.textContent = "Coordinating...";
  statusPill.className = "dispatch-pill pill-review";

  document.getElementById("boxWeatherValue").textContent = "Checking weather...";
  document.getElementById("boxWeatherDetail").textContent = "Scanning storm and road blockage reports.";
  document.getElementById("boxSuppliesValue").textContent = "Matching supplies...";
  document.getElementById("boxSuppliesDetail").textContent = "Checking nearby warehouses and trucks.";
  document.getElementById("boxRouteValue").textContent = "Finding safe route...";
  document.getElementById("boxRouteDetail").textContent = "Avoiding flooded and blocked roads.";
  document.getElementById("boxDispatchValue").textContent = "Awaiting sign-off...";
  document.getElementById("boxDispatchDetail").textContent = "Waiting for all 3 upstream checks.";
}

function renderExecutiveSummary(payload) {
  const weather = payload.weather_report;
  const supply = payload.supply_report;
  const route = payload.route_report;
  const order = payload.dispatch_order;
  const req = payload.request;

  const presetCopy = req.scenario_id ? PRESET_UI_COPY[req.scenario_id] : null;
  const heading = presetCopy ? presetCopy.shortTitle : req.zone_name;

  updateTopHeader(heading, weather.risk_severity);
  document.getElementById("summaryScenarioHeading").textContent = `${heading} — Relief Action Plan`;
  document.getElementById("summaryPlainBrief").textContent = order.human_readable_brief;

  const approved = order.approval_status === "AUTO_APPROVED";
  const statusPill = document.getElementById("summaryStatusPill");
  statusPill.textContent = approved ? "APPROVED & DISPATCHED" : "NEEDS COMMANDER REVIEW";
  statusPill.className = `dispatch-pill ${approved ? "pill-approved" : "pill-review"}`;

  // Box 1: Weather & Danger
  const sevTitle =
    weather.risk_severity.charAt(0) + weather.risk_severity.slice(1).toLowerCase();
  const roadCount = (weather.blocked_roads || []).length;
  document.getElementById("boxWeatherValue").textContent =
    `${sevTitle} Risk — ${roadCount} road${roadCount === 1 ? "" : "s"} blocked`;
  document.getElementById("boxWeatherDetail").textContent =
    `${weather.condition}. Blocked: ${
      roadCount ? weather.blocked_roads.join(", ") : "None reported"
    }.`;

  // Box 2: Relief Supplies Sent
  const totalKg = Math.round(supply.total_allocated_weight_kg).toLocaleString();
  const itemSummary = (supply.allocations || [])
    .map((a) => `${a.allocated_qty.toLocaleString()} ${a.unit} ${a.item_type.replace(/_/g, " ")}`)
    .join(", ");
  const vehicleNames = (supply.assigned_vehicles || []).map((v) => v.callsign).join(", ");
  document.getElementById("boxSuppliesValue").textContent =
    `${totalKg} kg sent (${supply.overall_fulfillment_pct}% matched)`;
  document.getElementById("boxSuppliesDetail").textContent =
    `From ${supply.primary_warehouse_name} via ${vehicleNames}: ${itemSummary}.`;

  // Box 3: Safest Route & ETA
  const selected = route.selected_corridor;
  const safeMapsUrl = sanitizeExternalUrl(selected.google_maps_url);
  document.getElementById("boxRouteValue").textContent =
    `${route.eta_minutes} mins via ${selected.corridor_name}`;
  document.getElementById("boxRouteDetail").innerHTML =
    `Avoids ${route.avoided_blockages.length} blocked hazard(s) (${escapeHtml(
      selected.transport_mode
    )} mode, safety ${route.safety_score}/100).<br/>` +
    `<a class="maps-link" href="${escapeHtml(
      safeMapsUrl
    )}" target="_blank" rel="noopener noreferrer" aria-label="Open safest route in Google Maps">View route in Google Maps ↗</a>`;

  // Box 4: Dispatch Status
  document.getElementById("boxDispatchValue").textContent = approved
    ? "APPROVED & DISPATCHED"
    : "FLAGGED FOR REVIEW";
  document.getElementById("boxDispatchDetail").textContent =
    `Order ${order.dispatch_id} (${order.priority_level}) — ${order.approval_rationale}`;

  // Technical Accordion summary on Home
  const homeTech = document.getElementById("homeAgentSummaryList");
  if (homeTech && payload.reasoning_steps) {
    homeTech.innerHTML = payload.reasoning_steps
      .map(
        (s) => `
          <div class="agent-card complete">
            <div class="agent-head">
              <div class="agent-title">${s.step_number}. ${escapeHtml(s.agent_name)}</div>
              <span class="badge badge-safe">${s.duration_ms} ms • ${(s.confidence * 100).toFixed(0)}% conf</span>
            </div>
            <p class="agent-summary">${escapeHtml(s.summary)}</p>
          </div>
        `
      )
      .join("");
  }

  // Sync sidebar Safety Instructions selector with active disaster type
  const disasterKeyMap = {
    CYCLONE: "Cyclone",
    FLASH_FLOOD: "Flood",
    LANDSLIDE: "Landslide",
    EARTHQUAKE: "Earthquake",
  };
  const mappedSafety = disasterKeyMap[req.disaster_type];
  const sidebarSelect = document.getElementById("sidebarDisasterSelect");
  if (mappedSafety && sidebarSelect) {
    sidebarSelect.value = mappedSafety;
    renderSafetyChecklist(mappedSafety);
  }
}

function initDisasterMap() {
  const mapEl = document.getElementById("disasterMap");
  if (!mapEl || typeof L === "undefined") {
    const caption = document.getElementById("mapStatusCaption");
    if (caption) {
      caption.textContent =
        "Map tiles unavailable offline — route coordinates remain active in the summary.";
    }
    return;
  }

  disasterMap = L.map("disasterMap", {
    center: [17.6868, 83.2185],
    zoom: 11,
    scrollWheelZoom: false,
  });

  setMapLayer(currentTheme === "night" ? "night" : "street");
  mapLayerGroup = L.layerGroup().addTo(disasterMap);

  // Plot default Visakhapatnam overview immediately before API calls finish
  const vizagCoords = [17.6868, 83.2185];
  L.circle(vizagCoords, {
    color: "#dc2626",
    fillColor: "#ef4444",
    fillOpacity: 0.14,
    weight: 2,
    radius: 4500,
  }).addTo(mapLayerGroup);
  const defaultPin = L.divIcon({
    className: "leaflet-disaster-pin-wrap",
    html: '<div class="leaflet-disaster-pin"><span class="pin-pulse"></span><span class="pin-core"></span></div>',
    iconSize: [22, 22],
    iconAnchor: [11, 11],
  });
  L.marker(vizagCoords, { icon: defaultPin })
    .bindPopup("<strong>Visakhapatnam Coastal Zone</strong><br/>Ready — click any scenario to dispatch relief.")
    .addTo(mapLayerGroup);
  lastMapBounds = L.latLngBounds([vizagCoords]);
}

function renderDisasterMap(payload) {
  if (!disasterMap || !mapLayerGroup || typeof L === "undefined") return;

  mapLayerGroup.clearLayers();

  const req = payload.request || {};
  const weather = payload.weather_report || {};
  const supply = payload.supply_report || {};
  const route = payload.route_report || {};
  const selected = route.selected_corridor || {};

  const fallback = FALLBACK_COORDS[req.scenario_id] || [17.6868, 83.2185];
  const disasterCoords =
    req.coordinates && Number.isFinite(req.coordinates.lat) && Number.isFinite(req.coordinates.lon)
      ? [req.coordinates.lat, req.coordinates.lon]
      : fallback;

  const originObj = selected.origin_coordinates || supply.primary_warehouse_coordinates;
  const depotCoords =
    originObj && Number.isFinite(originObj.lat) && Number.isFinite(originObj.lon)
      ? [originObj.lat, originObj.lon]
      : [disasterCoords[0] - 0.18, disasterCoords[1] - 0.18];

  const blockedText =
    weather.blocked_roads && weather.blocked_roads.length
      ? weather.blocked_roads.join(", ")
      : "None reported";

  L.circle(disasterCoords, {
    color: "#dc2626",
    fillColor: "#ef4444",
    fillOpacity: 0.18,
    weight: 2,
    radius: 5500,
  }).addTo(mapLayerGroup);

  const disasterIcon = L.divIcon({
    className: "leaflet-disaster-pin-wrap",
    html: '<div class="leaflet-disaster-pin"><span class="pin-pulse"></span><span class="pin-core"></span></div>',
    iconSize: [22, 22],
    iconAnchor: [11, 11],
  });

  const presetCopy = req.scenario_id ? PRESET_UI_COPY[req.scenario_id] : null;
  const hazardTitle = presetCopy ? presetCopy.shortTitle : req.zone_name || "Disaster Zone";
  L.marker(disasterCoords, { icon: disasterIcon })
    .bindPopup(
      `<strong>${escapeHtml(hazardTitle)}</strong><br/>` +
        `Severity: <strong>${escapeHtml(weather.risk_severity || "HIGH")}</strong><br/>` +
        `Condition: ${escapeHtml(weather.condition || "Active Emergency")}<br/>` +
        `Blocked roads: ${escapeHtml(blockedText)}`
    )
    .addTo(mapLayerGroup)
    .openPopup();

  const depotIcon = L.divIcon({
    className: "leaflet-depot-pin-wrap",
    html: '<div class="leaflet-depot-pin"></div>',
    iconSize: [18, 18],
    iconAnchor: [9, 9],
  });
  const depotName = selected.origin_name || supply.primary_warehouse_name || "Relief Supply Depot";
  L.marker(depotCoords, { icon: depotIcon })
    .bindPopup(
      `<strong>${escapeHtml(depotName)}</strong><br/>` +
        `Cargo dispatched: ${Math.round(Number(supply.total_allocated_weight_kg || 0)).toLocaleString()} kg`
    )
    .addTo(mapLayerGroup);

  const routeName = selected.corridor_name || "Safe Delivery Corridor";
  const etaMins = route.eta_minutes || selected.eta_minutes || "--";
  const routeLine = L.polyline([depotCoords, disasterCoords], {
    color: "#059669",
    weight: 5,
    opacity: 0.9,
    dashArray: selected.transport_mode === "AIR" ? "10 8" : null,
  }).addTo(mapLayerGroup);

  routeLine.bindTooltip(`${routeName} • ETA ${etaMins} mins`, {
    permanent: true,
    direction: "center",
    className: "route-map-tooltip",
  });
  routeLine.bindPopup(
    `<strong>Safe Route: ${escapeHtml(routeName)}</strong><br/>` +
      `Mode: ${escapeHtml(selected.transport_mode || "ROAD")} • ETA: ${escapeHtml(etaMins)} mins<br/>` +
      `Safety Score: ${escapeHtml(route.safety_score ?? "--")}/100`
  );

  lastMapBounds = L.latLngBounds([depotCoords, disasterCoords]);
  disasterMap.fitBounds(lastMapBounds, { padding: [55, 55], maxZoom: 12 });

  const caption = document.getElementById("mapStatusCaption");
  const modeBadge = document.getElementById("mapModeBadge");
  if (caption) {
    caption.textContent = `Showing ${depotName} → ${hazardTitle} (${etaMins} mins via ${routeName}).`;
  }
  if (modeBadge) {
    modeBadge.textContent = `${selected.transport_mode || "SAFE"} CORRIDOR`;
  }
}

function renderInitialAgentCards(activeId = null, completedSteps = {}) {
  const grid = document.getElementById("agentCardsGrid");
  if (!grid) return;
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

function renderWarehouses(warehouses) {
  const grid = document.getElementById("warehouseGrid");
  if (!grid) return;
  grid.innerHTML = warehouses
    .map(
      (wh) => `
      <article class="warehouse-card">
        <div class="agent-head">
          <h4>${escapeHtml(wh.name)}</h4>
          <span class="badge badge-info">${escapeHtml(wh.city)}</span>
        </div>
        <div class="agent-meta-row">
          <span class="chip">Medical: <strong>${wh.inventory.medical_kits}</strong></span>
          <span class="chip">Water: <strong>${wh.inventory.clean_water_liters.toLocaleString()} L</strong></span>
          <span class="chip">Food: <strong>${wh.inventory.food_rations.toLocaleString()}</strong></span>
          <span class="chip">Generators: <strong>${wh.inventory.generators}</strong></span>
        </div>
      </article>
    `
    )
    .join("");
}

function renderSupplyTable(supplyReport) {
  const tbody = document.getElementById("supplyTableBody");
  const badge = document.getElementById("supplySummaryBadge");
  const pill = document.getElementById("badgeSupplies");
  if (pill) {
    pill.textContent = String((supplyReport.allocations || []).length);
  }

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
  const pill = document.getElementById("badgeDeliveries");
  const deployedCount = fleet.filter((v) => v.status !== "STANDBY").length;
  if (pill) {
    pill.textContent = String(deployedCount);
  }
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

function triggerPreset(presetId) {
  const preset = presetsCache.find((p) => p.id === presetId);
  if (!preset) return;
  activePresetId = preset.id;

  document.querySelectorAll(".preset-card").forEach((c) => {
    const match = c.getAttribute("data-preset-id") === preset.id;
    c.classList.toggle("active", match);
    c.setAttribute("aria-pressed", String(match));
  });

  const quickSelect = document.getElementById("quickScenarioSelect");
  if (quickSelect) quickSelect.value = preset.id;

  populateFormFromRequest(preset.request);
  runSwarmStreaming(preset.request);
}

async function runSwarmStreaming(requestPayload) {
  const launchBtn = document.getElementById("launchSwarmBtn");
  const runMeta = document.getElementById("runMetaLabel");
  launchBtn.disabled = true;
  setSwarmPill("Coordinating...", "running");
  runMeta.textContent = `Running 4 AI agents for ${requestPayload.zone_name}...`;

  renderExecutiveSummaryPending(requestPayload.zone_name, requestPayload.severity_hint);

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
            renderExecutiveSummary(payload);
            renderDisasterMap(payload);
            runMeta.textContent = `Completed plan ${payload.dispatch_order.dispatch_id} for ${requestPayload.zone_name}.`;
            setSwarmPill("Dispatched", "done");
            await fetchRecentDispatches();
          }
        }
      }
    }
  } catch (err) {
    runMeta.textContent = `Could not complete request: ${err.message}`;
    setSwarmPill("Error", "ready");
    document.getElementById("summaryScenarioHeading").textContent = "Connection Issue";
    document.getElementById("summaryPlainBrief").textContent =
      "We could not reach the relief coordination server. Please try again in a moment.";
  } finally {
    launchBtn.disabled = false;
  }
}

function renderPresets(presets) {
  const grid = document.getElementById("presetGrid");
  const quickSelect = document.getElementById("quickScenarioSelect");

  if (quickSelect) {
    quickSelect.innerHTML =
      '<option value="">-- Select Emergency --</option>' +
      presets
        .map((p) => {
          const copy = PRESET_UI_COPY[p.id] || { shortTitle: p.title };
          return `<option value="${escapeHtml(p.id)}">${escapeHtml(copy.shortTitle)}</option>`;
        })
        .join("");
  }

  grid.innerHTML = presets
    .map((preset) => {
      const copy = PRESET_UI_COPY[preset.id] || {
        shortTitle: preset.title,
        badge: preset.badge,
        plainDesc: preset.subtitle,
      };
      const isCrit = preset.badge.includes("CRITICAL");
      return `
        <button
          type="button"
          class="preset-card"
          data-preset-id="${escapeHtml(preset.id)}"
          aria-pressed="false"
          aria-label="Run ${escapeHtml(copy.shortTitle)} disaster preset scenario"
        >
          <div>
            <div class="preset-top">
              <span class="preset-title">${escapeHtml(copy.shortTitle)}</span>
              <span class="badge ${isCrit ? "badge-danger" : "badge-caution"}">${escapeHtml(
        copy.badge
      )}</span>
            </div>
            <p class="preset-desc">${escapeHtml(copy.plainDesc)}</p>
          </div>
          <span class="preset-cta">Generate Relief Plan →</span>
        </button>
      `;
    })
    .join("");

  grid.querySelectorAll(".preset-card").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = btn.getAttribute("data-preset-id");
      if (id) triggerPreset(id);
    });
  });
}

function renderRecentDispatches(payload) {
  const tbody = document.getElementById("dbHistoryBody");
  const badge = document.getElementById("dbStorageBadge");
  const settingSupa = document.getElementById("settingSupabaseStatus");
  const mode = payload.storage_mode || "in_memory_fallback";
  const rows = payload.dispatches || [];

  if (mode === "supabase") {
    badge.textContent = `Supabase Connected (${rows.length})`;
    badge.className = "badge badge-safe";
    if (settingSupa) settingSupa.textContent = "Supabase Live Connected";
  } else {
    badge.textContent = `Local Memory (${rows.length})`;
    badge.className = "badge badge-info";
    if (settingSupa) settingSupa.textContent = "In-Memory Fallback Active";
  }

  if (!rows.length) {
    tbody.innerHTML =
      '<tr><td colspan="7" class="empty-cell">No dispatches saved yet. Choose an emergency in Home to begin.</td></tr>';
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
        Math.round(Number(supply.total_allocated_weight_kg || 0)).toLocaleString()
      )} kg)</td>
          <td>${escapeHtml(selectedRoute.corridor_name || order.selected_corridor_name || "--")} (${escapeHtml(
        route.eta_minutes ?? order.eta_minutes ?? "--"
      )} min)</td>
          <td>
            <span class="badge ${approved ? "badge-safe" : "badge-caution"}">${
        approved ? "APPROVED & DISPATCHED" : escapeHtml(order.approval_status || "--")
      }</span>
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
  let savedTheme = "day";
  try {
    savedTheme = window.localStorage.getItem("lifeline_theme") === "night" ? "night" : "day";
  } catch {
    savedTheme = "day";
  }
  applyTheme(savedTheme, false);

  renderInitialAgentCards();
  renderPresets(presetsCache);
  initDisasterMap();
  renderSafetyChecklist("Earthquake");

  // Map tile layer pills (Street / Satellite / Night Map)
  document.querySelectorAll(".map-layer-pill[data-map-layer]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const layer = btn.getAttribute("data-map-layer");
      if (layer) setMapLayer(layer);
    });
  });

  // Day / Night Mode toggle buttons in topbar & sidebar
  const toggleTheme = () => applyTheme(currentTheme === "night" ? "day" : "night", true);
  const themeHeaderBtn = document.getElementById("themeToggleHeader");
  const themeSidebarBtn = document.getElementById("themeToggleSidebar");
  if (themeHeaderBtn) themeHeaderBtn.addEventListener("click", toggleTheme);
  if (themeSidebarBtn) themeSidebarBtn.addEventListener("click", toggleTheme);

  // Sidebar view navigation
  document.querySelectorAll(".nav-item[data-view]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const view = btn.getAttribute("data-view");
      if (view) switchView(view);
    });
  });

  // Mobile drawer controls
  const menuBtn = document.getElementById("mobileMenuBtn");
  const closeBtn = document.getElementById("sidebarCloseBtn");
  const backdrop = document.getElementById("sidebarBackdrop");
  if (menuBtn) menuBtn.addEventListener("click", () => setMobileDrawer(true));
  if (closeBtn) closeBtn.addEventListener("click", () => setMobileDrawer(false));
  if (backdrop) backdrop.addEventListener("click", () => setMobileDrawer(false));

  // Quick jump buttons on Home
  const jumpMapBtn = document.getElementById("jumpMapBtn");
  if (jumpMapBtn) jumpMapBtn.addEventListener("click", () => switchView("map"));
  const jumpCustomBtn = document.getElementById("jumpCustomBtn");
  if (jumpCustomBtn) jumpCustomBtn.addEventListener("click", () => switchView("assistant"));

  // Sidebar safety instructions selector
  const safetySelect = document.getElementById("sidebarDisasterSelect");
  if (safetySelect) {
    safetySelect.addEventListener("change", (e) => {
      renderSafetyChecklist(e.target.value);
    });
  }

  // Topbar quick scenario switcher
  const quickSelect = document.getElementById("quickScenarioSelect");
  if (quickSelect) {
    quickSelect.addEventListener("change", (e) => {
      const id = e.target.value;
      if (id) {
        switchView("home");
        triggerPreset(id);
      }
    });
  }

  const refreshBtn = document.getElementById("refreshDispatchesBtn");
  if (refreshBtn) {
    refreshBtn.addEventListener("click", fetchRecentDispatches);
  }

  const form = document.getElementById("customRequestForm");
  form.addEventListener("input", (e) => {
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

  // Fetch live backend state in background without blocking initial UI render
  const [presetsRes, telemetryRes, dispatchesRes] = await Promise.allSettled([
    apiFetch("/api/presets"),
    apiFetch("/api/telemetry"),
    apiFetch("/api/dispatches"),
  ]);

  if (presetsRes.status === "fulfilled" && presetsRes.value.ok) {
    presetsCache = await presetsRes.value.json();
    renderPresets(presetsCache);
  }

  if (telemetryRes.status === "fulfilled" && telemetryRes.value.ok) {
    const telemetry = await telemetryRes.value.json();
    renderGoogleStatus(telemetry.google_services);
    renderTelemetry(telemetry.fleet_telemetry || []);
    renderWarehouses(telemetry.warehouses || []);
    renderApprovalLog(telemetry.approval_log || []);
    const suppliesBadge = document.getElementById("badgeSupplies");
    if (suppliesBadge && Array.isArray(telemetry.warehouses)) {
      suppliesBadge.textContent = String(telemetry.warehouses.length);
    }
  }

  if (dispatchesRes.status === "fulfilled" && dispatchesRes.value.ok) {
    renderRecentDispatches(await dispatchesRes.value.json());
  }
}

document.addEventListener("DOMContentLoaded", bootstrapDashboard);
