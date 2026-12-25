/* FlytBase Drone Security Analyst Agent — Interactive Frontend Logic */

const state = {
  frames: [],
  filteredFrames: [],
  entities: [],
  statefulAlerts: [],
  statelessAlerts: [],
  rules: [],
  ablation: null,
  currentIndex: 0,
  playing: false,
  timer: null,
  compareMode: "stateful",
};

const ZONE_MAP_POS = {
  dock_pad: { x: 160, y: 88, label: "DOCK" },
  main_gate: { x: 92, y: 132, label: "MAIN GATE" },
  garage: { x: 235, y: 98, label: "GARAGE" },
  driveway: { x: 175, y: 118, label: "DRIVEWAY" },
  north_perimeter: { x: 205, y: 36, label: "NORTH PERIM." },
  side_gate: { x: 294, y: 66, label: "SIDE GATE" },
  east_fence: { x: 306, y: 114, label: "EAST FENCE" },
  courtyard: { x: 145, y: 74, label: "COURTYARD" },
};

const PRESETS = {
  fire: { time: "23:18", zone: "garage", alt: 21, bat: 78, desc: "Thick dark smoke and visible flame near east garage wall, urgent fire hazard." },
  f150_3: { time: "17:45", zone: "main_gate", alt: 16, bat: 72, desc: "Blue Ford F150 entering through main gate again for third visit today." },
  gate_open: { time: "01:35", zone: "side_gate", alt: 14, bat: 88, desc: "Side gate forced open and ajar, crouching intruder with backpack nearby." },
  low_bat: { time: "18:05", zone: "north_perimeter", alt: 20, bat: 14, desc: "Battery critical during perimeter sweep, initiating emergency return-to-home." },
};

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

function esc(s) {
  return String(s ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function toast(msg) {
  const el = $("#toast");
  el.textContent = msg;
  el.classList.add("show");
  clearTimeout(toast._t);
  toast._t = setTimeout(() => el.classList.remove("show"), 2600);
}

async function api(url, opts = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
    ...opts,
  });
  if (!res.ok) {
    const txt = await res.text();
    throw new Error(`${res.status}: ${txt}`);
  }
  return res.json();
}

function switchTab(tab) {
  $$(".nav-tab").forEach((b) => b.classList.toggle("active", b.dataset.tab === tab));
  $$(".view").forEach((v) => v.classList.toggle("active", v.id === `view-${tab}`));
  if (tab === "index") renderIndexTable(state.filteredFrames);
  if (tab === "entities") renderEntities();
  if (tab === "ablation") renderAblation();
}

function jumpToFrame(frameId) {
  const idx = state.frames.findIndex((f) => f.frame_id === frameId);
  if (idx >= 0) {
    stopPlayback();
    state.currentIndex = idx;
    switchTab("ops");
    renderCurrentFrame();
  } else {
    toast(`Frame ${frameId} not found`);
  }
}

/* Initial Data Load */
async function loadAll() {
  const [ov, fr, ent, alS, alB] = await Promise.all([
    api("/api/overview"),
    api("/api/frames"),
    api("/api/entities"),
    api("/api/alerts?mode=stateful"),
    api("/api/alerts?mode=stateless"),
  ]);

  state.frames = fr.frames;
  state.filteredFrames = fr.frames;
  state.entities = ent.entities;
  state.statefulAlerts = alS.alerts;
  state.statelessAlerts = alB.alerts;
  state.rules = ov.rules;
  state.ablation = ov.ablation;

  if (state.currentIndex >= state.frames.length) state.currentIndex = 0;

  // Summary + KPIs
  $("#executive-summary").textContent = ov.summary.summary;
  $("#summary-engine-label").textContent = `AI Patrol Summary • Engine: ${ov.summary.engine.toUpperCase()}`;
  $("#kpi-frames").textContent = ov.kpis.total_frames;
  $("#kpi-entities").textContent = ov.kpis.tracked_entities;
  $("#kpi-alerts").textContent = `${ov.kpis.open_alerts} / ${ov.kpis.critical_alerts}`;
  $("#kpi-noise").textContent = `-${ov.kpis.alert_reduction_pct}%`;
  $("#kpi-tokens").textContent = `-${ov.kpis.vlm_cost_savings_pct}%`;
  $("#kpi-latency").textContent = `${ov.kpis.avg_fts_query_ms} ms`;

  // Index stats
  $("#idx-stats").textContent = `${fr.count} frames (${fr.query_ms} ms)`;

  renderTimeline();
  renderCurrentFrame();
  renderOpsAlerts();
  renderIndexTable(state.filteredFrames);
  renderEntities();
  renderAblation();
}

/* Timeline & Live Ops Viewport */
function renderTimeline() {
  const track = $("#timeline-track");
  if (!state.frames.length) {
    track.innerHTML = "";
    return;
  }
  $("#tl-start").textContent = state.frames[0].telemetry.timestamp.slice(0, 5);
  $("#tl-end").textContent = state.frames[state.frames.length - 1].telemetry.timestamp.slice(0, 5);

  track.innerHTML = state.frames
    .map((f, i) => {
      const h = Math.max(18, Math.min(100, f.risk_score));
      let sev = "sev-low";
      if (f.risk_score >= 85) sev = "sev-critical";
      else if (f.risk_score >= 65) sev = "sev-high";
      else if (f.risk_score >= 45) sev = "sev-medium";
      return `<div class="tl-bar ${sev} ${i === state.currentIndex ? "active" : ""}" style="height:${h}%" data-idx="${i}" title="${esc(f.frame_id)} ${esc(f.telemetry.timestamp)} — ${esc(f.summary_log)}"></div>`;
    })
    .join("");

  track.querySelectorAll(".tl-bar").forEach((bar) => {
    bar.addEventListener("click", () => {
      stopPlayback();
      state.currentIndex = Number(bar.dataset.idx);
      renderCurrentFrame();
    });
  });
}

function renderPropertyMap(activeZone) {
  const zonesG = $("#map-zones");
  const markerG = $("#map-drone-marker");
  const items = Object.entries(ZONE_MAP_POS).filter(([k]) =>
    ["dock_pad", "main_gate", "garage", "north_perimeter", "side_gate"].includes(k)
  );
  zonesG.innerHTML = items
    .map(([key, p]) => {
      const isActive = key === activeZone;
      const fill = isActive ? "#4d9df6" : "#3a4a5e";
      const dy = isActive ? (p.y < 50 ? -17 : 26) : (p.y < 50 ? -9 : 16);
      return `
        <g>
          <circle cx="${p.x}" cy="${p.y}" r="${isActive ? 7 : 4.5}" fill="${fill}" opacity="${isActive ? 0.95 : 0.8}" />
          <text x="${p.x}" y="${p.y + dy}" text-anchor="middle" fill="${isActive ? "#eef3f8" : "#8091a5"}" stroke="#101720" stroke-width="3" style="paint-order:stroke;" font-family="JetBrains Mono, monospace" font-size="8.5" font-weight="${isActive ? "600" : "400"}">${p.label}</text>
        </g>`;
    })
    .join("");

  const pos = ZONE_MAP_POS[activeZone] || ZONE_MAP_POS.dock_pad;
  if (!state.flightTrail) state.flightTrail = [];
  const lastPt = state.flightTrail[state.flightTrail.length - 1];
  if (!lastPt || lastPt.x !== pos.x || lastPt.y !== pos.y) {
    state.flightTrail.push({ x: pos.x, y: pos.y });
    if (state.flightTrail.length > 8) state.flightTrail.shift();
  }
  const trailEl = $("#map-flight-trail");
  if (trailEl) {
    trailEl.setAttribute("points", state.flightTrail.map((p) => `${p.x},${p.y}`).join(" "));
  }
  markerG.innerHTML = `
    <circle cx="${pos.x}" cy="${pos.y}" r="8" class="radar-ping" />
    <circle cx="${pos.x}" cy="${pos.y}" r="14" fill="rgba(77,157,246,0.16)" stroke="#4d9df6" stroke-width="1.2" />
    <circle cx="${pos.x}" cy="${pos.y}" r="3.5" fill="#ffffff" />
  `;
}

function renderCurrentFrame() {
  const f = state.frames[state.currentIndex];
  if (!f) return;

  const img = $("#vp-img");
  img.src = f.image_url;
  img.classList.toggle("thermal-hint", Boolean(f.telemetry.thermal_mode));

  $("#hud-frame-id").textContent = f.frame_id;
  $("#hud-mode").textContent = f.telemetry.thermal_mode ? "NIGHT / THERMAL" : "EO DAYLIGHT";
  $("#hud-zone").textContent = f.telemetry.zone.replaceAll("_", " ").toUpperCase();
  $("#hud-time").textContent = f.telemetry.timestamp;
  $("#hud-alt").textContent = `ALT ${f.telemetry.altitude_m.toFixed(1)}m`;
  $("#hud-bat").textContent = `BAT ${f.telemetry.battery_pct.toFixed(0)}%`;
  $("#hud-caption").textContent = f.description;

  const riskEl = $("#hud-risk");
  riskEl.textContent = `RISK ${f.risk_score}`;
  riskEl.className = "hud-pill";
  if (f.risk_score >= 80) riskEl.classList.add("risk-high");
  else if (f.risk_score >= 50) riskEl.classList.add("risk-med");

  // Bounding boxes
  const showBoxes = $("#toggle-bboxes").checked;
  const layer = $("#bbox-layer");
  if (!showBoxes || !f.bboxes || !f.bboxes.length) {
    layer.innerHTML = "";
  } else {
    layer.innerHTML = f.bboxes
      .map(
        (b) => `
      <div class="bbox ${esc(b.kind)}" style="left:${b.x}%;top:${b.y}%;width:${b.w}%;height:${b.h}%;">
        <span class="bbox-tag">${esc(b.label)} ${Math.round(b.confidence * 100)}%</span>
      </div>`
      )
      .join("");
  }

  // Timeline highlight
  $("#tl-current").textContent = `Frame ${state.currentIndex + 1} of ${state.frames.length} • ${f.frame_id}`;
  $$("#timeline-track .tl-bar").forEach((b, i) => b.classList.toggle("active", i === state.currentIndex));

  // Telemetry grid
  const t = f.telemetry;
  $("#tel-dock").textContent = t.dock_status.toUpperCase();
  const sysEl = $("#system-status");
  if (sysEl) {
    const label = t.dock_status ? `DOCK-01 ${t.dock_status.toUpperCase()}` : "DOCK-01 READY";
    const dotColor = t.dock_status === "returning" ? "var(--accent-amber)" : t.dock_status === "airborne" ? "var(--accent-blue)" : "var(--accent-emerald)";
    sysEl.innerHTML = `<span class="status-dot" style="background:${dotColor};"></span><span>${esc(label)}</span>`;
  }
  $("#tel-alt").textContent = `${t.altitude_m.toFixed(1)} m`;
  $("#tel-bat").textContent = `${t.battery_pct.toFixed(0)}%`;
  $("#tel-bat").style.color = t.battery_pct <= 25 ? "var(--accent-red)" : t.battery_pct <= 45 ? "var(--accent-amber)" : "var(--accent-emerald)";
  $("#tel-wind").textContent = `${t.wind_mps.toFixed(1)} m/s`;
  $("#tel-wind").style.color = t.wind_mps >= 10 ? "var(--accent-amber)" : "var(--text-primary)";
  $("#tel-speed").textContent = `${t.speed_mps.toFixed(1)} m/s`;
  $("#tel-sig").textContent = `${t.signal_dbm} dBm`;
  $("#tel-hdg").textContent = `${Math.round(t.heading_deg)}°`;
  $("#tel-coords").textContent = `${t.latitude.toFixed(5)}, ${t.longitude.toFixed(5)}`;
  $("#tel-log-line").innerHTML = `<strong>Log:</strong> ${esc(f.summary_log)}`;

  const notesEl = $("#tel-episode-notes");
  notesEl.innerHTML = (f.episode_notes || [])
    .map((n) => `<div class="note-box"><strong>Temporal Context:</strong> ${esc(n)}</div>`)
    .join("");

  // Detections box
  $("#det-count").textContent = `${f.detections.length} item${f.detections.length === 1 ? "" : "s"}`;
  $("#frame-detections-box").innerHTML = f.detections
    .map(
      (d) => `
    <div style="display:flex;justify-content:space-between;align-items:center;padding:7px 0;border-bottom:1px solid var(--border-subtle);">
      <div>
        <div style="font-weight:500;font-size:13px;">${esc(d.label)}</div>
        <div class="mono" style="font-size:10.5px;color:var(--text-muted);">${esc(d.category)} &bull; action: ${esc(d.action)} &bull; ${esc(d.entity_key)}</div>
      </div>
      <span class="sev-badge ${d.category === "hazard" ? "high" : d.category === "person" ? "critical" : "low"}">${Math.round(d.confidence * 100)}%</span>
    </div>`
    )
    .join("");

  renderPropertyMap(t.zone);
}

function renderAlertCard(a, showActions = true) {
  const chips = (a.evidence_frame_ids || [])
    .map((fid) => `<button class="chip ev-jump" data-fid="${esc(fid)}">${esc(fid)}</button>`)
    .join("");
  const actions = showActions
    ? `<div style="display:flex;gap:5px;">
        ${a.status === "open" ? `<button class="btn btn-sm alert-act" data-id="${esc(a.alert_id)}" data-status="acknowledged">Ack</button>` : ""}
        ${a.status !== "resolved" ? `<button class="btn btn-sm alert-act" data-id="${esc(a.alert_id)}" data-status="resolved">Resolve</button>` : `<span class="mono" style="font-size:10.5px;color:var(--accent-emerald);">RESOLVED</span>`}
      </div>`
    : `<span class="mono" style="font-size:10.5px;color:var(--text-muted);">${esc(a.rule_name)}</span>`;

  return `
    <article class="alert-item ${esc(a.status)}">
      <div class="alert-head">
        <span class="sev-badge ${esc(a.severity)}">${esc(a.severity)}</span>
        <span class="mono" style="font-size:11px;color:var(--text-muted);">${esc(a.timestamp.slice(0, 5))} &bull; ${esc(a.zone.replaceAll("_", " "))}</span>
      </div>
      <h3 class="alert-title">${esc(a.title)}</h3>
      <p class="alert-msg">${esc(a.message)}</p>
      <div class="alert-rec"><strong>Action:</strong> ${esc(a.recommendation)}</div>
      <div class="alert-foot">
        <div class="frame-chips">${chips}</div>
        ${actions}
      </div>
    </article>`;
}

function bindAlertHandlers(container) {
  container.querySelectorAll(".ev-jump").forEach((b) =>
    b.addEventListener("click", () => jumpToFrame(b.dataset.fid))
  );
  container.querySelectorAll(".alert-act").forEach((b) =>
    b.addEventListener("click", async () => {
      await api(`/api/alerts/${encodeURIComponent(b.dataset.id)}`, {
        method: "PATCH",
        body: JSON.stringify({ status: b.dataset.status }),
      });
      toast(`Alert marked ${b.dataset.status}`);
      await loadAll();
    })
  );
}

function renderOpsAlerts() {
  const sev = $("#ops-alert-filter").value;
  const list = sev === "all" ? state.statefulAlerts : state.statefulAlerts.filter((a) => a.severity === sev);
  const el = $("#ops-alerts-list");
  el.innerHTML = list.length ? list.map((a) => renderAlertCard(a, true)).join("") : `<div style="color:var(--text-muted);font-size:13px;">No alerts match this filter.</div>`;
  bindAlertHandlers(el);
}

/* Playback */
function startPlayback() {
  if (state.playing) return;
  state.playing = true;
  $("#btn-play").textContent = "Pause";
  const delay = Number($("#select-speed").value);
  state.timer = setInterval(() => {
    state.currentIndex = (state.currentIndex + 1) % state.frames.length;
    renderCurrentFrame();
  }, delay);
}

function stopPlayback() {
  state.playing = false;
  $("#btn-play").textContent = "Play Patrol";
  if (state.timer) clearInterval(state.timer);
  state.timer = null;
}

/* Frame Index Table */
function renderIndexTable(frames) {
  const body = $("#idx-table-body");
  if (!frames.length) {
    body.innerHTML = `<tr><td colspan="7" style="text-align:center;color:var(--text-muted);padding:24px;">No indexed frames matched your query.</td></tr>`;
    return;
  }
  body.innerHTML = frames
    .map(
      (f) => `
    <tr style="cursor:pointer;" data-jump="${esc(f.frame_id)}">
      <td><img class="thumb" src="${esc(f.image_url)}" alt="${esc(f.frame_id)}" loading="lazy" /></td>
      <td class="mono" style="font-weight:600;color:var(--accent-blue);white-space:nowrap;">${esc(f.frame_id)}</td>
      <td class="mono" style="white-space:nowrap;">${esc(f.telemetry.timestamp)}</td>
      <td>${esc(f.telemetry.zone.replaceAll("_", " "))}</td>
      <td>
        <div style="font-weight:500;">${esc(f.summary_log)}</div>
        <div style="font-size:11.5px;color:var(--text-muted);margin-top:2px;">${esc(f.description)}</div>
      </td>
      <td><div class="frame-chips">${f.tags.slice(0, 4).map((t) => `<span class="chip">${esc(t)}</span>`).join("")}</div></td>
      <td><span class="sev-badge ${f.risk_score >= 80 ? "critical" : f.risk_score >= 60 ? "high" : f.risk_score >= 40 ? "medium" : "low"}">${f.risk_score}</span></td>
    </tr>`
    )
    .join("");
  body.querySelectorAll("tr[data-jump]").forEach((tr) =>
    tr.addEventListener("click", () => jumpToFrame(tr.dataset.jump))
  );
}

async function runIndexSearch() {
  const params = new URLSearchParams();
  const q = $("#idx-query").value.trim();
  const zone = $("#idx-zone").value;
  const obj = $("#idx-object").value;
  const tf = $("#idx-from").value;
  const tt = $("#idx-to").value;
  if (q) params.set("q", q);
  if (zone !== "all") params.set("zone", zone);
  if (obj !== "all") params.set("object_type", obj);
  if (tf) params.set("time_from", tf);
  if (tt) params.set("time_to", tt);

  const res = await api(`/api/frames?${params.toString()}`);
  state.filteredFrames = res.frames;
  $("#idx-stats").textContent = `${res.count} result${res.count === 1 ? "" : "s"} (${res.query_ms} ms)`;
  renderIndexTable(res.frames);
}

/* Entity Memory */
function renderEntities() {
  const real = state.entities.filter((e) => e.category !== "environment" && e.category !== "drone_event");
  $("#ent-count").textContent = `${real.length} tracked entities`;
  const body = $("#ent-table-body");
  body.innerHTML = real
    .map(
      (e) => `
    <tr>
      <td><strong>${esc(e.label)}</strong><div class="mono" style="font-size:10.5px;color:var(--text-muted);">${esc(e.entity_key)}</div></td>
      <td>${esc(e.category)}</td>
      <td><span class="sev-badge ${esc(e.risk_level)}">${esc(e.risk_level)}</span></td>
      <td class="mono">${e.visit_episodes} visit${e.visit_episodes === 1 ? "" : "s"} / ${e.sighting_count}x</td>
      <td class="mono">${esc(e.first_seen.slice(0, 5))}–${esc(e.last_seen.slice(0, 5))}</td>
      <td class="mono">${e.max_dwell_minutes.toFixed(1)} min</td>
      <td>${esc(e.zones_visited.map((z) => z.replaceAll("_", " ")).join(", "))}</td>
      <td><div class="frame-chips">${e.frame_ids.map((fid) => `<button class="chip ent-jump" data-fid="${esc(fid)}">${esc(fid)}</button>`).join("")}</div></td>
      <td style="font-size:12px;color:var(--text-secondary);">${esc(e.notes)}</td>
    </tr>`
    )
    .join("");
  body.querySelectorAll(".ent-jump").forEach((b) =>
    b.addEventListener("click", () => jumpToFrame(b.dataset.fid))
  );
}

/* Ablation Lab & Rules */
function renderAblation() {
  const ab = state.ablation;
  if (!ab) return;
  const maxAlerts = Math.max(ab.stateless.alert_count, ab.stateful.alert_count, 1);
  const maxTok = Math.max(ab.stateless.vlm_tokens_est, 1);

  $("#ablation-charts").innerHTML = `
    <div class="bar-row">
      <div class="bar-label"><span>Stateless Baseline Alerts (raw per-frame)</span><span class="mono">${ab.stateless.alert_count} (${ab.stateless.duplicate_alerts} dupes)</span></div>
      <div class="bar-track"><div class="bar-fill baseline" style="width:${(ab.stateless.alert_count / maxAlerts) * 100}%"></div></div>
    </div>
    <div class="bar-row">
      <div class="bar-label"><span>Stateful Temporal Agent Alerts (merged)</span><span class="mono">${ab.stateful.alert_count} (0 dupes)</span></div>
      <div class="bar-track"><div class="bar-fill proposed" style="width:${(ab.stateful.alert_count / maxAlerts) * 100}%"></div></div>
    </div>
    <div class="bar-row" style="margin-top:18px;">
      <div class="bar-label"><span>Naive Every-Frame VLM Tokens</span><span class="mono">${ab.stateless.vlm_tokens_est.toLocaleString()} tok (${ab.stateless.escalated_frames} frames)</span></div>
      <div class="bar-track"><div class="bar-fill baseline" style="width:100%"></div></div>
    </div>
    <div class="bar-row">
      <div class="bar-label"><span>Two-Tier Hybrid VLM Tokens</span><span class="mono">${ab.stateful.vlm_tokens_est.toLocaleString()} tok (${ab.stateful.escalated_frames} escalated)</span></div>
      <div class="bar-track"><div class="bar-fill proposed" style="width:${(ab.stateful.vlm_tokens_est / maxTok) * 100}%"></div></div>
    </div>
    <div class="metric-grid" style="margin-top:16px;">
      <div class="metric-cell"><div class="metric-k">Noise Reduced</div><div class="metric-v" style="color:var(--accent-emerald);">-${ab.gains.alert_noise_reduction_pct}%</div></div>
      <div class="metric-cell"><div class="metric-k">Token Savings</div><div class="metric-v" style="color:var(--accent-emerald);">-${ab.gains.vlm_token_savings_pct}%</div></div>
      <div class="metric-cell"><div class="metric-k">Missed Events Caught</div><div class="metric-v" style="color:var(--accent-blue);">+${ab.gains.cross_frame_recall_gain}</div></div>
    </div>
    <div style="margin-top:12px;font-size:12px;color:var(--text-secondary);">
      <strong>Why it wins:</strong> Stateless baseline spams duplicate alerts across loitering frames and fires noise on passing daytime vans while completely missing repeat vehicle visits (${ab.stateful.repeat_vehicles_detected}) and telemetry safety events (${ab.stateful.drone_safety_alerts}).
    </div>
  `;

  const preview = $("#ablation-alert-preview");
  const list = state.compareMode === "stateful" ? state.statefulAlerts : state.statelessAlerts;
  preview.innerHTML = list.map((a) => renderAlertCard(a, false)).join("");
  bindAlertHandlers(preview);

  // Rules
  const rg = $("#rules-grid");
  rg.innerHTML = state.rules
    .map(
      (r) => `
    <div class="rule-card">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
        <strong style="font-size:13px;">${esc(r.name)}</strong>
        <label style="display:inline-flex;align-items:center;gap:5px;font-size:12px;cursor:pointer;">
          <input type="checkbox" class="rule-toggle" data-rid="${esc(r.rule_id)}" ${r.enabled ? "checked" : ""} /> Enabled
        </label>
      </div>
      <div style="font-size:12px;color:var(--text-secondary);">${esc(r.description)}</div>
      <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
        <span class="mono" style="font-size:10.5px;color:var(--text-muted);">${esc(r.rule_id)}</span>
        <select class="select rule-sev" data-rid="${esc(r.rule_id)}" style="padding:3px 7px;font-size:11.5px;">
          ${["critical", "high", "medium", "low"].map((s) => `<option value="${s}" ${r.severity === s ? "selected" : ""}>${s}</option>`).join("")}
        </select>
      </div>
    </div>`
    )
    .join("");

  rg.querySelectorAll(".rule-toggle").forEach((chk) =>
    chk.addEventListener("change", async () => {
      await api(`/api/rules/${encodeURIComponent(chk.dataset.rid)}`, {
        method: "PATCH",
        body: JSON.stringify({ enabled: chk.checked }),
      });
      toast(`Rule ${chk.dataset.rid} ${chk.checked ? "enabled" : "disabled"} — alerts recomputed`);
      await loadAll();
    })
  );

  rg.querySelectorAll(".rule-sev").forEach((sel) =>
    sel.addEventListener("change", async () => {
      await api(`/api/rules/${encodeURIComponent(sel.dataset.rid)}`, {
        method: "PATCH",
        body: JSON.stringify({ severity: sel.value }),
      });
      toast(`Severity updated for ${sel.dataset.rid}`);
      await loadAll();
    })
  );
}

/* Follow-up Q&A Chat */
function appendChatMessage(role, text, meta = "", citations = [], steps = []) {
  const log = $("#chat-log");
  const chips = citations.length
    ? `<div class="frame-chips" style="margin-top:8px;">${citations.map((fid) => `<button class="chip chat-jump" data-fid="${esc(fid)}">Evidence: ${esc(fid)}</button>`).join("")}</div>`
    : "";
  const stepsHtml = steps.length
    ? `<div style="font-size:11px;color:var(--text-muted);margin-top:6px;"><em>Trace:</em> ${esc(steps.join(" → "))}</div>`
    : "";
  const div = document.createElement("div");
  div.className = `msg ${role}`;
  div.innerHTML = `<div>${esc(text)}</div>${stepsHtml}${chips}${meta ? `<div class="msg-meta">${esc(meta)}</div>` : ""}`;
  log.appendChild(div);
  div.querySelectorAll(".chat-jump").forEach((b) =>
    b.addEventListener("click", () => jumpToFrame(b.dataset.fid))
  );
  log.scrollTop = log.scrollHeight;
}

async function askQuestion(q) {
  const trimmed = q.trim();
  if (!trimmed) return;
  appendChatMessage("user", trimmed);
  $("#chat-input").value = "";
  try {
    const res = await api("/api/chat", { method: "POST", body: JSON.stringify({ question: trimmed }) });
    $("#chat-engine-tag").textContent = res.engine.toUpperCase();
    appendChatMessage(
      "agent",
      res.answer,
      `Engine: ${res.engine} • Confidence: ${Math.round(res.confidence * 100)}%`,
      res.evidence_frame_ids || [],
      res.reasoning_steps || []
    );
  } catch (err) {
    appendChatMessage("agent", `Query failed: ${err.message}`);
  }
}

/* Simulation & Automated Test Suite */
async function runTests() {
  const btn = $("#btn-run-tests");
  btn.disabled = true;
  btn.textContent = "Running…";
  $("#test-summary").textContent = "Executing python3 -m unittest discover -s tests -v …";
  try {
    const res = await api("/api/tests/run", { method: "POST" });
    const color = res.passed ? "var(--accent-emerald)" : "var(--accent-red)";
    $("#test-summary").innerHTML = `<span style="color:${color};font-weight:600;">${res.passed ? "ALL PASSED" : "FAILED"}</span> &bull; ${res.cases.filter((c) => c.status === "pass").length}/${res.total} checks passed in ${res.duration_ms} ms`;
    $("#test-cases").innerHTML = res.cases
      .map(
        (c) => `
      <div class="test-item">
        <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${esc(c.name)}</span>
        <span class="sev-badge ${c.status === "pass" ? "low" : "critical"}">${esc(c.status)}</span>
      </div>`
      )
      .join("");
    const raw = $("#test-raw");
    raw.style.display = "block";
    raw.textContent = res.raw_output;
    toast(res.passed ? `All ${res.total} verification tests passed` : "Some tests failed — see log");
  } catch (err) {
    $("#test-summary").innerHTML = `<span style="color:var(--accent-red);font-weight:600;">ERROR</span> &bull; ${esc(err.message)}`;
    toast(`Test runner error: ${err.message}`);
  } finally {
    btn.disabled = false;
    btn.textContent = "Run Tests Now";
  }
}

/* Event Bindings */
function init() {
  $$(".nav-tab").forEach((b) => b.addEventListener("click", () => switchTab(b.dataset.tab)));
  $("#btn-jump-critical").addEventListener("click", () => {
    switchTab("ops");
    $("#ops-alert-filter").value = "critical";
    renderOpsAlerts();
  });
  $("#btn-prev").addEventListener("click", () => {
    stopPlayback();
    if (!state.frames.length) return;
    state.currentIndex = (state.currentIndex - 1 + state.frames.length) % state.frames.length;
    renderCurrentFrame();
  });
  $("#btn-next").addEventListener("click", () => {
    stopPlayback();
    if (!state.frames.length) return;
    state.currentIndex = (state.currentIndex + 1) % state.frames.length;
    renderCurrentFrame();
  });
  $("#btn-play").addEventListener("click", () => (state.playing ? stopPlayback() : startPlayback()));
  $("#select-speed").addEventListener("change", () => {
    if (state.playing) {
      stopPlayback();
      startPlayback();
    }
  });
  $("#toggle-bboxes").addEventListener("change", renderCurrentFrame);
  $("#ops-alert-filter").addEventListener("change", renderOpsAlerts);

  $("#btn-reset").addEventListener("click", async () => {
    await api("/api/reset", { method: "POST" });
    state.currentIndex = 0;
    toast("Database reset to default 24-hour patrol");
    await loadAll();
  });

  // Search
  $("#btn-idx-search").addEventListener("click", runIndexSearch);
  $("#idx-query").addEventListener("keydown", (e) => { if (e.key === "Enter") runIndexSearch(); });
  $("#btn-idx-clear").addEventListener("click", async () => {
    $("#idx-query").value = "";
    $("#idx-zone").value = "all";
    $("#idx-object").value = "all";
    $("#idx-from").value = "";
    $("#idx-to").value = "";
    await runIndexSearch();
  });
  $$(".quick-q").forEach((b) =>
    b.addEventListener("click", () => {
      $("#idx-query").value = b.dataset.q;
      runIndexSearch();
    })
  );

  // Ablation toggle
  $("#btn-compare-stateful").addEventListener("click", () => {
    state.compareMode = "stateful";
    $("#btn-compare-stateful").classList.add("btn-primary");
    $("#btn-compare-stateless").classList.remove("btn-primary");
    renderAblation();
  });
  $("#btn-compare-stateless").addEventListener("click", () => {
    state.compareMode = "stateless";
    $("#btn-compare-stateless").classList.add("btn-primary");
    $("#btn-compare-stateful").classList.remove("btn-primary");
    renderAblation();
  });

  // Chat
  appendChatMessage(
    "agent",
    "I have indexed the 24-hour drone patrol in SQLite FTS5 and built a Temporal Scene Graph across all entities. Ask me about repeat vehicles, midnight alerts, objects seen, or battery health.",
    "Ready • Citation-grounded mode"
  );
  $("#chat-form").addEventListener("submit", (e) => {
    e.preventDefault();
    askQuestion($("#chat-input").value);
  });
  $$(".prompt-btn").forEach((b) => b.addEventListener("click", () => askQuestion(b.dataset.q)));

  // Simulator
  $$(".sim-preset").forEach((b) =>
    b.addEventListener("click", () => {
      const p = PRESETS[b.dataset.preset];
      $("#sim-time").value = p.time;
      $("#sim-zone").value = p.zone;
      $("#sim-alt").value = p.alt;
      $("#sim-bat").value = p.bat;
      $("#sim-desc").value = p.desc;
    })
  );
  $("#sim-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {
      timestamp: $("#sim-time").value.trim(),
      zone: $("#sim-zone").value,
      altitude_m: Number($("#sim-alt").value || 18),
      battery_pct: Number($("#sim-bat").value || 80),
      description: $("#sim-desc").value.trim(),
    };
    const res = await api("/api/frames", { method: "POST", body: JSON.stringify(payload) });
    await loadAll();
    const alertHtml = res.triggered_alerts.length
      ? res.triggered_alerts.map((a) => renderAlertCard(a, false)).join("")
      : `<div style="font-size:12.5px;color:var(--text-secondary);">Frame indexed cleanly with no new critical alert.</div>`;
    $("#sim-result").innerHTML = `
      <div style="padding:10px 12px;border-radius:var(--radius-sm);background:var(--accent-emerald-soft);color:var(--accent-emerald);font-size:12.5px;margin-bottom:10px;">
        Ingested <strong>${esc(res.frame.frame_id)}</strong>: ${esc(res.frame.summary_log)} &nbsp;
        <button class="chip" id="sim-jump-new" style="color:var(--text-primary);">Inspect in Live Ops</button>
      </div>
      ${alertHtml}
    `;
    const jmp = $("#sim-jump-new");
    if (jmp) jmp.addEventListener("click", () => jumpToFrame(res.frame.frame_id));
    bindAlertHandlers($("#sim-result"));
    toast(`Ingested ${res.frame.frame_id} (${res.triggered_alerts.length} alert(s) linked)`);
  });

  $("#btn-run-tests").addEventListener("click", runTests);

  const liveBtn = $("#btn-live-stream");
  if (liveBtn) {
    liveBtn.addEventListener("click", async () => {
      try {
        if (state.liveStreaming) {
          await api("/api/stream/pause", { method: "POST" });
          toast("Live backend stream paused");
        } else {
          const speedVal = Number($("#select-speed").value || 1800);
          const mult = speedVal <= 500 ? 4 : speedVal <= 950 ? 2 : 1;
          await api("/api/stream/start", { method: "POST", body: JSON.stringify({ speed: mult }) });
          toast(`Live backend stream started (${mult}x)`);
        }
      } catch (err) {
        toast(`Stream control failed: ${err.message}`);
      }
    });
  }

  loadAll()
    .then(() => {
      syncAnnotatedLink();
      connectWebSocket();
    })
    .catch((err) => {
      console.error(err);
      toast(`Failed to load agent data: ${err.message}`);
    });
}

/* Real-time Mission Control: Clock, Sparklines, Live Console & WebSocket */
const sparkData = { alt: [], bat: [], wind: [], sig: [] };
let liveEventCount = 0;
let liveTickCount = 0;
let autoStartedLive = false;

function startLiveClock() {
  const el = $("#live-clock");
  if (!el) return;
  const update = () => {
    try {
      const now = new Date();
      const ist = now.toLocaleTimeString("en-IN", {
        timeZone: "Asia/Kolkata",
        hour12: false,
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      });
      el.textContent = `${ist} IST`;
    } catch {
      el.textContent = new Date().toISOString().slice(11, 19) + " UTC";
    }
  };
  update();
  setInterval(update, 1000);
}

function appendLiveLog(tag, cls, message) {
  const box = $("#live-event-log");
  if (!box) return;
  liveEventCount += 1;
  const cnt = $("#live-log-count");
  if (cnt) cnt.textContent = `${liveEventCount} event${liveEventCount === 1 ? "" : "s"}`;

  const ts = new Date().toLocaleTimeString("en-IN", {
    timeZone: "Asia/Kolkata",
    hour12: false,
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
  const row = document.createElement("div");
  row.className = "log-row";
  row.innerHTML = `<span class="log-ts">${esc(ts)}</span><span class="log-tag ${esc(cls)}">${esc(tag)}</span><span class="log-msg">${esc(message)}</span>`;
  box.prepend(row);
  while (box.children.length > 40) {
    box.removeChild(box.lastChild);
  }
}

function pushSpark(key, value, elId, valId, fmt, minFloor, maxCeil) {
  const arr = sparkData[key];
  arr.push(Number(value));
  if (arr.length > 24) arr.shift();
  const valEl = $(valId);
  if (valEl) valEl.textContent = fmt(value);
  const poly = $(elId);
  if (!poly || arr.length < 2) return;
  const lo = minFloor !== undefined ? Math.min(minFloor, ...arr) : Math.min(...arr);
  const hi = maxCeil !== undefined ? Math.max(maxCeil, ...arr) : Math.max(...arr);
  const span = Math.max(0.1, hi - lo);
  const pts = arr
    .map((v, i) => {
      const x = (i / (arr.length - 1)) * 120;
      const y = 24 - ((v - lo) / span) * 20;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
  poly.setAttribute("points", pts);
}

function flashAlertViewport() {
  const vp = $("#viewport-wrap");
  if (!vp) return;
  vp.classList.remove("live-alert-flash");
  void vp.offsetWidth;
  vp.classList.add("live-alert-flash");
}

function syncAnnotatedLink() {
  const link = $("#btn-annotated-jpg");
  const f = state.frames[state.currentIndex];
  if (link && f) {
    link.href = `/api/frames/${encodeURIComponent(f.frame_id)}/annotated.jpg`;
  }
}

function updateLiveButton(running) {
  state.liveStreaming = Boolean(running);
  const btn = $("#btn-live-stream");
  if (btn) {
    btn.textContent = state.liveStreaming ? "Pause Stream" : "Live Stream";
    btn.classList.toggle("btn-primary", state.liveStreaming);
  }
  const badge = $("#hud-live-badge");
  if (badge) {
    badge.innerHTML = state.liveStreaming
      ? '<span class="live-dot"></span>LIVE FEED'
      : '<span class="live-dot" style="animation:none;opacity:.5;"></span>PAUSED';
  }
}

function setWsStatus(label, color) {
  const lbl = $("#ws-label");
  const dot = $("#ws-dot");
  if (lbl) lbl.textContent = label;
  if (dot) dot.style.background = color;
}

function applyTelemetryTick(tick) {
  liveTickCount += 1;
  if ($("#tel-alt")) $("#tel-alt").textContent = `${Number(tick.altitude_m).toFixed(1)} m`;
  if ($("#tel-bat")) $("#tel-bat").textContent = `${Number(tick.battery_pct).toFixed(1)}%`;
  if ($("#tel-wind")) $("#tel-wind").textContent = `${Number(tick.wind_mps).toFixed(1)} m/s`;
  if ($("#tel-speed")) $("#tel-speed").textContent = `${Number(tick.speed_mps).toFixed(1)} m/s`;
  if ($("#tel-sig")) $("#tel-sig").textContent = `${tick.signal_dbm} dBm`;
  if ($("#tel-hdg")) $("#tel-hdg").textContent = `${Number(tick.heading_deg).toFixed(0)}°`;
  if ($("#tel-coords")) $("#tel-coords").textContent = `${Number(tick.latitude).toFixed(5)}, ${Number(tick.longitude).toFixed(5)}`;
  if ($("#hud-alt")) $("#hud-alt").textContent = `ALT ${Number(tick.altitude_m).toFixed(1)}m`;
  if ($("#hud-bat")) $("#hud-bat").textContent = `BAT ${Number(tick.battery_pct).toFixed(0)}%`;

  if ($("#link-fps") && tick.fps !== undefined) $("#link-fps").textContent = `${Number(tick.fps).toFixed(1)} fps`;
  if ($("#link-ping") && tick.latency_ms !== undefined) $("#link-ping").textContent = `${tick.latency_ms} ms`;
  if ($("#link-sat") && tick.satellites !== undefined) $("#link-sat").textContent = `${tick.satellites} locked`;
  if ($("#link-kbps") && tick.uplink_kbps !== undefined) $("#link-kbps").textContent = `${Number(tick.uplink_kbps).toLocaleString()} kbps`;
  if ($("#link-ticks")) $("#link-ticks").textContent = String(liveTickCount);

  pushSpark("alt", tick.altitude_m, "#spark-alt", "#spark-alt-val", (v) => `${Number(v).toFixed(1)}`, 0, 26);
  pushSpark("bat", tick.battery_pct, "#spark-bat", "#spark-bat-val", (v) => `${Number(v).toFixed(0)}%`, 0, 100);
  pushSpark("wind", tick.wind_mps, "#spark-wind", "#spark-wind-val", (v) => `${Number(v).toFixed(1)}`, 0, 15);
  pushSpark("sig", tick.signal_dbm, "#spark-sig", "#spark-sig-val", (v) => `${v}`, -80, -40);

  appendLiveLog(
    "TICK",
    "tick",
    `${tick.frame_id} ${tick.zone} | ALT ${Number(tick.altitude_m).toFixed(1)}m • BAT ${Number(tick.battery_pct).toFixed(1)}% • WIND ${Number(tick.wind_mps).toFixed(1)}m/s • ${tick.signal_dbm}dBm`
  );
}

let _wsReconnectTimer = null;
function connectWebSocket() {
  if (!("WebSocket" in window)) return;
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  const url = `${proto}//${window.location.host}/ws/live`;
  const ws = new WebSocket(url);

  ws.onopen = () => {
    setWsStatus("LIVE WS", "var(--accent-emerald)");
    appendLiveLog("SYS", "sys", "Connected to real-time WebSocket hub (/ws/live)");
    if (!autoStartedLive) {
      autoStartedLive = true;
      ws.send(JSON.stringify({ action: "start", speed: 1 }));
    }
  };

  ws.onmessage = async (evt) => {
    let msg;
    try {
      msg = JSON.parse(evt.data);
    } catch {
      return;
    }
    const { type, data } = msg;
    if (type === "stream_status") {
      updateLiveButton(data.running);
    } else if (type === "telemetry_tick") {
      applyTelemetryTick(data);
    } else if (type === "patrol_cursor") {
      if (typeof data.index === "number" && data.index >= 0 && data.index < state.frames.length) {
        state.currentIndex = data.index;
        renderCurrentFrame();
        syncAnnotatedLink();
        appendLiveLog("FRAME", "frame", `Tracking ${data.frame_id} at ${String(data.zone || "").replaceAll("_", " ")} (risk ${data.risk_score})`);
      }
    } else if (type === "frame_ingested") {
      await loadAll();
      if (data.frame?.frame_id) {
        const idx = state.frames.findIndex((f) => f.frame_id === data.frame.frame_id);
        if (idx >= 0) {
          state.currentIndex = idx;
          renderCurrentFrame();
        }
      }
      syncAnnotatedLink();
      appendLiveLog("FRAME", "frame", `Ingested ${data.frame?.frame_id}: ${data.frame?.summary_log || ""}`);
      toast(`Live frame ingested: ${data.frame?.frame_id || "new frame"}`);
    } else if (type === "alert_triggered") {
      const a = data.alert;
      flashAlertViewport();
      appendLiveLog("ALERT", "alert", `[${String(a?.severity || "").toUpperCase()}] ${a?.title || ""} — ${a?.recommendation || ""}`);
      toast(`LIVE ALERT [${String(a?.severity || "").toUpperCase()}]: ${a?.title || ""}`);
      await loadAll();
    } else if (type === "scenario_injected") {
      appendLiveLog("SYS", "sys", `Scenario triggered: ${data.label || data.scenario} (${data.new_alert_count || 0} new alert)`);
    } else if (type === "alert_updated" || type === "rules_updated" || type === "reset") {
      await loadAll();
      syncAnnotatedLink();
      appendLiveLog("SYS", "sys", `State synchronized (${type})`);
    }
  };

  ws.onclose = () => {
    setWsStatus("WS OFFLINE", "var(--accent-amber)");
    appendLiveLog("SYS", "sys", "WebSocket disconnected — reconnecting in 3s…");
    clearTimeout(_wsReconnectTimer);
    _wsReconnectTimer = setTimeout(connectWebSocket, 3000);
  };

  ws.onerror = () => {
    setWsStatus("WS ERROR", "var(--accent-red)");
    ws.close();
  };
}

document.addEventListener("click", async (e) => {
  if (e.target && (e.target.closest("#btn-prev") || e.target.closest("#btn-next") || e.target.closest("#timeline-track"))) {
    setTimeout(syncAnnotatedLink, 20);
  }
  const scBtn = e.target && e.target.closest(".live-scenario-btn");
  if (scBtn) {
    const scenario = scBtn.dataset.scenario;
    try {
      scBtn.disabled = true;
      await api(`/api/stream/scenario/${encodeURIComponent(scenario)}`, { method: "POST" });
    } catch (err) {
      toast(`Scenario error: ${err.message}`);
    } finally {
      scBtn.disabled = false;
    }
  }
  if (e.target && e.target.closest("#btn-clear-log")) {
    const box = $("#live-event-log");
    if (box) box.innerHTML = "";
    liveEventCount = 0;
    if ($("#live-log-count")) $("#live-log-count").textContent = "0 events";
  }
});

document.addEventListener("DOMContentLoaded", () => {
  startLiveClock();
  init();
});


