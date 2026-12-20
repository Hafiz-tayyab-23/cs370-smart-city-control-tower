"use strict";
// Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
let state,
  pending = false,
  selected = "all";
const $ = (id) => document.getElementById(id),
  colors = ["#43c9b3", "#789ee8", "#c99bdc"];
const esc = (v) =>
  String(v).replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
let requests = 0;
async function api(path, body) {
  requests++;
  document.body.classList.add("busy");
  try {
    const r = await fetch(
      path,
      body
        ? {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
          }
        : {},
    );
    const data = await r.json();
    if (!r.ok) throw Error(data.error || r.statusText);
    return data;
  } finally {
    requests--;
    if (!requests) document.body.classList.remove("busy");
  }
}
function error(e) {
  $("error").textContent = e.message || e;
  $("error").hidden = false;
}
async function control(action, extra = {}) {
  try {
    state = await api("/api/control", { action, ...extra });
    $("error").hidden = true;
    render();
  } catch (e) {
    error(e);
  }
}
const point = (p) => [34 + p[1] * 24, 34 + p[0] * 24];
function pathline(path) {
  return path.map((p) => point(p).join(",")).join(" ");
}
function drawMap() {
  if (!state) return;
  const s = state.city,
    terrain = ["#283d4a", "#29463e", "#66523c", "#275976"],
    names = ["road", "grass", "mud", "ford"];
  let svg = "";
  for (let n = 0; n < 23; n++) {
    svg += `<text x="${34 + n * 24}" y="15" fill="#6c8495" font-size="8" text-anchor="middle">${n}</text><text x="12" y="${37 + n * 24}" fill="#6c8495" font-size="8">${n}</text>`;
  }
  s.grid.forEach((row, r) =>
    row.forEach((t, c) => {
      svg += `<rect class="cell" x="${23 + c * 24}" y="${23 + r * 24}" width="22" height="22" rx="2" fill="${t < 0 ? "#080f18" : terrain[t]}" data-tooltip="(${r}, ${c}) · ${t < 0 ? "obstacle" : names[t]}"/>`;
    }),
  );
  if ($("risk").checked && state.risk_overlay) {
    for (const road of state.risk_overlay) {
      const [x,y]=point(road.cell);
      svg += `<rect x="${x-11}" y="${y-11}" width="22" height="22" rx="2" fill="#e68455" opacity="${road.probability*.7}" data-tooltip="P(delay)=${road.probability.toFixed(3)} / seeded BN observations"/>`;
    }
  }
  for (const v of state.vehicles) {
    if (selected !== "all" && selected !== v.vehicle_id) continue;
    const color = colors[Number(v.vehicle_id.slice(1))];
    if ($("traveled").checked)
      svg += `<polyline points="${pathline(v.path)}" fill="none" stroke="${color}" stroke-width="3" opacity=".55" stroke-linejoin="round"/>`;
    if ($("planned").checked)
      svg += `<polyline points="${pathline(v.planned)}" fill="none" stroke="${color}" stroke-width="2" stroke-dasharray="4 4" opacity=".85"/>`;
  }
  for (const [cell, fee] of s.tolls) {
    const [x, y] = point(cell);
    svg += `<text x="${x}" y="${y + 4}" text-anchor="middle" font-size="10" fill="#e6b264" data-tooltip="Toll (${cell}) · ${fee} budget units per entry">T</text>`;
  }
  s.stops.forEach((p, i) => {
    const [x, y] = point(p);
    const delivered = state.parcels.filter(
      (q) =>
        q.destination.toString() === p.toString() && q.status === "delivered",
    ).length;
    svg += `<circle cx="${x}" cy="${y}" r="7" fill="#111c29" stroke="#88b3bc" stroke-width="1.5" data-tooltip="Stop ${i} (${p}) · ${delivered} completed"/><text x="${x}" y="${y + 3}" fill="#c3dbe0" font-size="7" text-anchor="middle">${i}</text>`;
  });
  {
    const [x, y] = point(s.depot);
    svg += `<path d="M${x},${y - 10} l10,10 -10,10 -10,-10 Z" fill="#185c55" stroke="#76dbca" stroke-width="1.5" data-tooltip="Depot (${s.depot}) · one service vehicle per slot"/>`;
  }
  {
    const [x, y] = point(state.rival);
    svg += `<path d="M${x},${y - 8} l8,8 -8,8 -8,-8 Z" fill="#e6b264" stroke="#ffdb9d" data-tooltip="Shared blocker (${state.rival})"/>`;
  }
  // Small visual offsets distinguish co-located vehicles; cell coordinates remain authoritative.
  state.vehicles.forEach((v, i) => {
    let [x, y] = point(v.position);
    const stolen = state.parcels.filter(
      (p) => p.status === "stolen" && p.owner === v.vehicle_id,
    ).length;
    const same = state.vehicles.filter(
      (q) => q.position.toString() === v.position.toString(),
    );
    if (same.length > 1) {
      x += (i - 1) * 7;
      y += i * 3 - 3;
    }
    svg += `<g class="vehicle" data-vehicle="${v.vehicle_id}" data-tooltip="${v.vehicle_id} (${v.position}) · ${esc(v.status)} · ${v.onboard.length}/6 onboard · ${stolen} stolen"><circle cx="${x}" cy="${y}" r="8" fill="${colors[i]}" stroke="${stolen ? "#ed7f85" : "#07111b"}" stroke-width="2"/><text x="${x}" y="${y + 3}" text-anchor="middle" fill="#08151d" font-size="7" font-weight="700">${i}</text></g>`;
  });
  $("citymap").innerHTML = svg;
}
function table(headers, rows) {
  return `<table><thead><tr>${headers.map((x) => `<th>${esc(x)}</th>`).join("")}</tr></thead><tbody>${rows.map((row) => `<tr>${row.map((x) => `<td>${esc(x)}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
}
function render() {
  if (!state) return;
  const m = state.metrics;
  $("clock").textContent =
    `SLOT ${state.slot} · ${String(state.tick).padStart(4, "0")} / 1920`;
  $("day").textContent = String(state.scenario.day + 1).padStart(2, "0");
  $("status").textContent = state.status.replaceAll("_", " ").toUpperCase();
  $("map-status").textContent =
    state.status === "running" ? "RUNNING" : "PAUSED / REPLAY";
  $("disruption").textContent = `DISRUPTIONS / ${state.disruption}`;
  const kpis = [
    [
      "Delivered",
      `${m.delivered} / ${m.requested}`,
      "actual parcel handovers",
      "teal",
    ],
    ["Pending", m.pending, "includes stolen and undelivered", ""],
    [
      "On-time rate",
      `${(100 * m.on_time_rate).toFixed(1)}%`,
      "of all requested parcels",
      "",
    ],
    [
      "Route cost",
      m.route_cost.toLocaleString(),
      "terrain units · excludes service",
      "",
    ],
    ["Interceptions", m.interceptions, `${m.slips} slips recorded`, "amber"],
    [
      "Fleet utilization",
      `${(m.utilization * 100).toFixed(1)}%`,
      "movement + service + window wait",
      "",
    ],
  ];
  $("kpis").innerHTML = kpis
    .map(
      ([label, value, note, c]) =>
        `<div class="kpi"><span class="label">${label}</span><strong class="${c}">${value}</strong><small>${note}</small></div>`,
    )
    .join("");
  $("configuration-badge").textContent=state.scenario.configuration;
  $("risk").disabled=!state.risk_overlay;
  $("integration-note").textContent=`${state.scenario.configuration} / ${state.solver_runs?.length || 0} real CSP solves / ${m.pending} pending. Synthetic Bayesian observations in C2; deterministic command mode.`;
  drawMap();
  $("fleet-cards").innerHTML = state.vehicles
    .map(
      (v, i) =>
        `<div class="fleet-card" data-vehicle="${v.vehicle_id}"><div class="row"><strong style="color:${colors[i]}">${v.vehicle_id}</strong><span>${esc(v.status)}</span></div><div class="row"><small>${esc(v.capabilities.join(" / "))}</small><small>${v.onboard.length}/6 onboard</small></div><div class="capacity"><span style="width:${(v.onboard.length / 6) * 100}%;background:${colors[i]}"></span></div></div>`,
    )
    .join("");
  const filter = $("event-filter").value,
    ev = state.events
      .filter(
        (e) =>
          (filter === "all" || e.kind === filter) &&
          (selected === "all" || e.vehicle === selected || e.vehicle === null),
      )
      .slice(-80)
      .reverse();
  $("eventcount").textContent =
    `${state.events.length} recorded events · ${selected === "all" ? "all vehicles" : selected + " + shared events"} · recent first`;
  $("events").innerHTML =
    ev
      .map(
        (e) =>
          `<div class="event ${e.severity}"><span class="time">${e.tick}</span><span>${e.vehicle || "—"}</span><span class="type">${esc(e.kind)}</span><span class="description">${esc(e.description)}</span></div>`,
      )
      .join("") || '<div class="integrity">No events match this filter.</div>';
  $("fleet-table").innerHTML = table(
    [
      "Vehicle",
      "Capabilities",
      "Onboard",
      "Completed",
      "Free capacity",
      "Location",
      "Cost",
      "Budget",
      "Status",
    ],
    state.vehicles.map((v) => [
      v.vehicle_id,
      v.capabilities.join(", "),
      v.onboard.length,
      v.completed,
      6 - v.onboard.length,
      `(${v.position})`,
      v.cost,
      v.budget,
      v.status,
    ]),
  );
  const pf = $("parcel-filter").value;
  $("parcel-table").innerHTML = table(
    [
      "Parcel ID",
      "Class",
      "Destination",
      "Window",
      "Status",
      "Owner",
      "Completed tick",
    ],
    state.parcels
      .filter((p) => pf === "all" || p.status === pf)
      .map((p) => [
        p.parcel_id,
        p.parcel_class,
        `(${p.destination})`,
        `${p.earliest}–${p.latest}`,
        p.status,
        p.owner || "—",
        p.completed ?? "—",
      ]),
  );
  const h = state.history;
  const sampled = h.filter(
    (_, i) => i % Math.max(1, Math.floor(h.length / 180)) === 0,
  );
  const pts = sampled
    .map(
      (p) =>
        `${35 + (p.tick / 1920) * 360},${145 - (p.delivered / Math.max(1, m.requested)) * 120}`,
    )
    .join(" ");
  $("progresschart").innerHTML =
    `<svg viewBox="0 0 420 175"><path d="M35 20 V145 H405" fill="none" stroke="#304252"/><path d="M35 85 H405 M35 25 H405" stroke="#203241" stroke-dasharray="3 4"/><text x="5" y="30" fill="#7e96a9" font-size="10">${m.requested}</text><text x="15" y="150" fill="#7e96a9" font-size="10">0</text><polyline points="${pts}" fill="none" stroke="#38c7b2" stroke-width="2"/><text x="35" y="165" fill="#7e96a9" font-size="10">0</text><text x="355" y="165" fill="#7e96a9" font-size="10">1920 units</text></svg>`;
  $("progress-note").textContent =
    `${m.on_time} on-time completions · ${m.pending} still pending`;
  const max = Math.max(1, ...state.vehicles.map((v) => v.cost));
  $("costchart").innerHTML = state.vehicles
    .map(
      (v, i) =>
        `<div class="bar-row"><span>${v.vehicle_id}</span><div class="bar-track"><span style="width:${(v.cost / max) * 100}%;background:${colors[i]}"></span></div><span>${v.cost}</span></div>`,
    )
    .join("");
  const stats = state.search_stats;
  $("searchchart").textContent = stats.length
    ? `${stats.length} real four-ply decisions. Expanded nodes: ${stats.reduce((s, x) => s + x.expanded_nodes, 0).toLocaleString()}. Search time: ${stats.reduce((s, x) => s + x.runtime_seconds, 0).toFixed(3)} s. Policy: ${state.scenario.algorithm}.`
    : "Reference blocker selected. No Minimax or Alpha-Beta search measurements exist for this execution.";
  $("outcome").textContent =
    `${state.status}. ${m.delivered}/${m.requested} delivered; ${m.on_time} on time. Stolen: ${state.parcels.filter((p) => p.status === "stolen").length}. Depot stock: ${state.parcels.filter((p) => p.status === "depot").length}. Pending parcels remain failures to complete; this run is not a CSP feasibility certificate.`;
}
document.querySelectorAll("[data-view]").forEach(
  (b) =>
    (b.onclick = () => {
      document
        .querySelectorAll(".view")
        .forEach((v) => (v.hidden = v.id !== b.dataset.view));
      document
        .querySelectorAll("[data-view]")
        .forEach((x) => x.classList.toggle("active", x === b));
    }),
);
for (const action of ["run", "pause", "resume", "step"])
  $(action).onclick = () => control(action);
$("reset").onclick = () =>
  control("reset", {
    scenario: {
      seed: Number($("seed").value),
      day: Number($("dayindex").value),
      workload: $("workload").value,
      configuration: $("configuration").value,
      execution: $("execution").value,
      algorithm: $("algorithm").value,
      disruptions: $("disruptions").checked,
      risk_aware: false,
    },
  });
for (const id of ["planned", "traveled", "risk", "event-filter", "parcel-filter"])
  $(id).onchange = render;
$("focus").onchange = () => {
  selected = $("focus").value;
  render();
};
document.body.addEventListener("click", (e) => {
  const v = e.target.closest("[data-vehicle]");
  if (v) {
    selected = v.dataset.vehicle;
    $("focus").value = selected;
    render();
  }
  const c = e.target.closest("[data-command]");
  if (c) $("command").value = c.dataset.command;
});
$("citymap").addEventListener("pointermove", (e) => {
  const target = e.target.closest("[data-tooltip]");
  $("tooltip").hidden = !target;
  if (target) $("tooltip").textContent = target.dataset.tooltip;
});
$("citymap").addEventListener("pointerleave", () => {
  $("tooltip").hidden = true;
});
$("command-form").onsubmit = async (e) => {
  e.preventDefault();
  try {
    const result = await api("/api/dispatch", { command: $("command").value });
    $("command-result").textContent = JSON.stringify(result, null, 2);
    state = await api("/api/state");
    render();
  } catch (err) {
    error(err);
  }
};
$("load-experiments").onclick = async () => {
  try {
    const e = await api("/api/experiments");
    if (e.configurations) {
      $("experiment-summary").innerHTML = Object.entries(e.configurations).map(([name,c]) =>
        `<p>${esc(name)} / ${c.completed_days} measured days / ${c.incomplete_delivery_days} with pending / ${c.execution_errors || 0} execution errors</p>` +
        (c.summary ? table(["Metric","Mean","95% confidence interval","Days"],
          ["on_time_rate","completion_rate","route_cost","interceptions","pending","runtime_seconds"].map(k=> {
            const v=c.summary[k]; return [k, v.mean.toFixed(3),v.ci95?.map(x=>x.toFixed(3)).join(" - ") || "n/a",v.n];
          })) : "Summary withheld because execution errors occurred")
      ).join("") + "<small>Paired seeded days. All pending/failed days retained. Cost alone is not a service-quality measure.</small>";
    } else $("experiment-summary").textContent = e.status;
    const b = await api("/api/task1");
    $("historical-search")?.remove();
    const node = document.createElement("div");
    node.id = "historical-search";
    node.className = "panel spaced";
    node.innerHTML =
      '<div class="panel-title"><h2>Task 1 historical standalone benchmarks</h2><span>Not fleet performance</span></div>' +
      table(
        [
          "State",
          "Depth",
          "Algorithm",
          "Expanded",
          "Leaves",
          "Cutoffs",
          "Median ms",
        ],
        (b.rows || []).map((r) => [
          r.state,
          r.depth,
          r.algorithm,
          r.expanded_nodes,
          r.evaluated_leaves,
          r.cutoffs,
          (r.runtime_median_seconds * 1000).toFixed(2),
        ]),
      );
    $("analytics").append(node);
  } catch (err) {
    error(err);
  }
};
async function poll() {
  if (pending) return;
  pending = true;
  try {
    state =
      state?.status === "running"
        ? await api("/api/control", {
            action: "advance",
            events: Number($("speed").value),
          })
        : await api("/api/state");
    render();
  } catch (e) {
    error(e);
  } finally {
    pending = false;
  }
}
poll();
setInterval(poll, 700);
