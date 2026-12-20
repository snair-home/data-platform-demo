// Loads three mart CSVs into DuckDB-WASM and drives the dashboard with SQL.
// DuckDB-WASM and Chart.js are served from ./vendor (copied from npm at build time).
import * as duckdb from "./vendor/duckdb/duckdb-browser.mjs";

const $ = (id) => document.getElementById(id);
const TABLES = ["mart_daily_summary", "mart_hourly_profile", "mart_borough_flows"];
const abs = (p) => new URL(p, document.baseURI).href;

let conn;
const charts = {};

const esc = (s) => String(s).replace(/'/g, "''");
const num = (v) => (typeof v === "bigint" ? Number(v) : v);
const fmt = (n, d = 0) =>
  n === null || n === undefined || Number.isNaN(n) ? "–" : Number(n).toLocaleString(undefined, { maximumFractionDigits: d, minimumFractionDigits: d });

async function rows(sql) {
  const table = await conn.query(sql);
  const dateCols = table.schema.fields.filter((f) => /^Date/.test(String(f.type))).map((f) => f.name);
  return table.toArray().map((r) => {
    const o = r.toJSON();
    for (const k of Object.keys(o)) o[k] = num(o[k]);
    // SUM() of integers is a 128-bit decimal in Arrow; turn any such object into a plain number.
    for (const k of Object.keys(o)) {
      const v = o[k];
      if (v !== null && typeof v === "object" && !(v instanceof Date)) o[k] = Number(v);
    }
    // Arrow returns DATE columns as epoch milliseconds; show them as ISO dates.
    for (const k of dateCols) if (typeof o[k] === "number") o[k] = new Date(o[k]).toISOString().slice(0, 10);
    return o;
  });
}

function setStatus(text, isError = false) {
  const el = $("status");
  el.textContent = text;
  el.classList.toggle("err", isError);
}

async function startDuckDB() {
  const worker = new Worker(abs("vendor/duckdb/duckdb-browser-eh.worker.js"));
  const db = new duckdb.AsyncDuckDB(new duckdb.VoidLogger(), worker);
  await db.instantiate(abs("vendor/duckdb/duckdb-eh.wasm"));
  conn = await db.connect();
  for (const name of TABLES) {
    const res = await fetch(abs(`data/${name}.csv`));
    if (!res.ok) throw new Error(`Could not load ${name}.csv (${res.status})`);
    await db.registerFileBuffer(`${name}.csv`, new Uint8Array(await res.arrayBuffer()));
    await conn.query(`CREATE VIEW ${name} AS SELECT * FROM read_csv('${name}.csv', header = true, auto_detect = true)`);
  }
}

function where() {
  const parts = [];
  const from = $("f-from").value, to = $("f-to").value;
  if (from) parts.push(`pickup_date >= DATE '${esc(from)}'`);
  if (to) parts.push(`pickup_date <= DATE '${esc(to)}'`);
  if ($("f-borough").value !== "All") parts.push(`pickup_borough = '${esc($("f-borough").value)}'`);
  if ($("f-payment").value !== "All") parts.push(`payment_type_desc = '${esc($("f-payment").value)}'`);
  return parts.length ? "WHERE " + parts.join(" AND ") : "";
}

function css(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

function draw(id, type, labels, data, label, color) {
  charts[id]?.destroy();
  charts[id] = new Chart($(id), {
    type,
    data: { labels, datasets: [{ label, data, borderColor: color, backgroundColor: color, pointRadius: 0, tension: 0.2, borderWidth: 2 }] },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { ticks: { color: css("--muted"), maxTicksLimit: 10 }, grid: { color: css("--line") } },
        y: { ticks: { color: css("--muted") }, grid: { color: css("--line") }, beginAtZero: true },
      },
    },
  });
}

const PAYMENT_COLORS = {
  "Credit card": "#6ea0ff",
  "Flex Fare": "#f2c14e",
  "Cash": "#7ccbb5",
  "No charge": "#b79ced",
  "Dispute": "#e88a8a",
  "Other": "#aeb9c6",
};

async function drawTipsByBorough() {
  const BOROUGHS = ["Manhattan", "Queens", "Brooklyn", "Bronx", "Staten Island"];
  const rowsData = await rows(`
    SELECT pickup_borough AS b,
           100 * sum(tip_total) / nullif(sum(fare_total), 0) AS pct,
           sum(trips) AS n
    FROM mart_daily_summary
    WHERE payment_type_desc = 'Credit card'
    GROUP BY 1`);
  const data = rowsData
    .filter((r) => BOROUGHS.includes(r.b))
    .sort((a, b2) => b2.pct - a.pct);
  charts["c-tips"]?.destroy();
  charts["c-tips"] = new Chart($("c-tips"), {
    type: "bar",
    data: {
      labels: data.map((r) => r.b),
      datasets: [{
        label: "Tip % of fare",
        data: data.map((r) => r.pct),
        backgroundColor: css("--accent3"),
      }],
    },
    options: {
      indexAxis: "y",
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: (c) => `${c.parsed.x.toFixed(1)}% of fare · ${fmt(data[c.dataIndex].n)} card trips`,
          },
        },
      },
      scales: {
        x: { ticks: { color: css("--muted"), callback: (v) => v + "%" }, grid: { color: css("--line") }, beginAtZero: true },
        y: { ticks: { color: css("--muted") }, grid: { display: false } },
      },
    },
  });
}

async function drawHourHeatmap() {
  const DAYNAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
  const data = await rows(`SELECT day_of_week AS d, hour_of_day AS h, sum(trips) AS trips FROM mart_hourly_profile GROUP BY 1, 2`);
  const totals = {};
  for (const r of data) totals[r.d] = (totals[r.d] || 0) + r.trips;
  const share = {};
  let maxShare = 0;
  for (const r of data) {
    share[`${r.d}-${r.h}`] = (100 * r.trips) / totals[r.d];
    maxShare = Math.max(maxShare, share[`${r.d}-${r.h}`]);
  }
  const tbl = document.createElement("table");
  tbl.className = "heat";
  const head = document.createElement("tr");
  head.append(document.createElement("th"));
  for (let h = 0; h < 24; h++) {
    head.append(Object.assign(document.createElement("th"), { textContent: h % 3 === 0 ? `${h}` : "" }));
  }
  tbl.append(head);
  for (let d = 1; d <= 7; d++) {
    const tr = document.createElement("tr");
    tr.append(Object.assign(document.createElement("th"), { textContent: DAYNAMES[d - 1] }));
    for (let h = 0; h < 24; h++) {
      const v = share[`${d}-${h}`] || 0;
      const td = document.createElement("td");
      const intensity = Math.max(0.04, v / maxShare);
      td.style.background = `color-mix(in srgb, var(--accent2) ${Math.round(intensity * 100)}%, transparent)`;
      td.title = `${DAYNAMES[d - 1]} ${h}:00\u2013${h + 1}:00 \u2014 ${v.toFixed(1)}% of ${DAYNAMES[d - 1]} trips`;
      tr.append(td);
    }
    tbl.append(tr);
  }
  const legend = document.createElement("div");
  legend.className = "heat-legend";
  legend.innerHTML = `<span>0%</span><span class="swatch"></span><span>${maxShare.toFixed(0)}% of the day's trips</span>`;
  const el = $("c-heat");
  el.replaceChildren(tbl, legend);
}

async function drawSpeedByHour() {
  const data = await rows(`
    SELECT hour_of_day AS h,
           sum(avg_speed_mph * trips) FILTER (day_of_week <= 5) / sum(trips) FILTER (day_of_week <= 5) AS wd,
           sum(avg_speed_mph * trips) FILTER (day_of_week > 5) / sum(trips) FILTER (day_of_week > 5) AS we
    FROM mart_hourly_profile GROUP BY 1 ORDER BY 1`);
  charts["c-speed"]?.destroy();
  charts["c-speed"] = new Chart($("c-speed"), {
    type: "line",
    data: {
      labels: data.map((r) => `${r.h}:00`),
      datasets: [
        { label: "Weekday", data: data.map((r) => r.wd), borderColor: css("--accent"), backgroundColor: css("--accent"), pointRadius: 0, tension: 0.3, borderWidth: 2 },
        { label: "Weekend", data: data.map((r) => r.we), borderColor: "#f2c14e", backgroundColor: "#f2c14e", pointRadius: 0, tension: 0.3, borderWidth: 2 },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      plugins: {
        legend: { display: true, labels: { color: css("--muted") } },
        tooltip: { callbacks: { label: (c) => `${c.dataset.label}: ${c.parsed.y.toFixed(1)} mph` } },
      },
      scales: {
        x: { ticks: { color: css("--muted"), maxTicksLimit: 12 }, grid: { color: css("--line") } },
        y: { ticks: { color: css("--muted"), callback: (v) => v + " mph" }, grid: { color: css("--line") }, beginAtZero: true },
      },
    },
  });
}

async function drawPaymentMix() {
  const mix = await rows(`
    SELECT strftime(date_trunc('week', pickup_date), '%Y-%m-%d') AS wk,
           payment_type_desc AS pay, sum(trips) AS trips
    FROM mart_daily_summary GROUP BY 1, 2 ORDER BY 1`);
  const weeks = [...new Set(mix.map((r) => r.wk))].sort();
  const totals = Object.fromEntries(weeks.map((w) => [w, 0]));
  for (const r of mix) totals[r.wk] += r.trips;
  const types = Object.keys(PAYMENT_COLORS).filter((t) => mix.some((r) => r.pay === t));
  const datasets = types.map((t) => ({
    label: t,
    backgroundColor: PAYMENT_COLORS[t],
    data: weeks.map((w) => {
      const r = mix.find((x) => x.wk === w && x.pay === t);
      return r ? (100 * r.trips) / totals[w] : 0;
    }),
  }));
  charts["c-paymix"]?.destroy();
  charts["c-paymix"] = new Chart($("c-paymix"), {
    type: "bar",
    data: { labels: weeks, datasets },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      plugins: { legend: { display: true, labels: { color: css("--muted") } } },
      scales: {
        x: { stacked: true, ticks: { color: css("--muted"), maxTicksLimit: 10 }, grid: { color: css("--line") } },
        y: { stacked: true, max: 100, ticks: { color: css("--muted"), callback: (v) => v + "%" }, grid: { color: css("--line") } },
      },
    },
  });
}

async function refresh() {
  const w = where();
  const [k] = await rows(`
    SELECT sum(trips) AS trips,
           sum(fare_total) / nullif(sum(trips), 0) AS avg_fare,
           sum(avg_distance_mi * trips) / nullif(sum(trips), 0) AS avg_dist,
           100 * sum(tip_total) FILTER (payment_type_desc = 'Credit card')
               / nullif(sum(fare_total) FILTER (payment_type_desc = 'Credit card'), 0) AS tip_pct
    FROM mart_daily_summary ${w}`);
  $("k-trips").textContent = fmt(k.trips);
  $("k-fare").textContent = k.avg_fare == null ? "–" : "$" + fmt(k.avg_fare, 2);
  $("k-dist").textContent = fmt(k.avg_dist, 2);
  $("k-tip").textContent = k.tip_pct == null ? "–" : fmt(k.tip_pct, 1) + "%";

  const daily = await rows(`
    SELECT CAST(pickup_date AS VARCHAR) AS d, sum(trips) AS trips
    FROM mart_daily_summary ${w} GROUP BY 1 ORDER BY 1`);
  draw("c-daily", "line", daily.map((r) => r.d), daily.map((r) => r.trips), "Trips", "#f0997a");
}

async function initStatic() {
  drawHourHeatmap();

  await drawSpeedByHour();
  await drawPaymentMix();
  await drawTipsByBorough();

  const flows = await rows(`SELECT pickup_borough, dropoff_borough, trips, avg_fare FROM mart_borough_flows ORDER BY trips DESC LIMIT 10`);
  const tb = $("t-flows").querySelector("tbody");
  tb.replaceChildren();
  for (const f of flows) {
    const tr = document.createElement("tr");
    [f.pickup_borough, f.dropoff_borough, fmt(f.trips), "$" + fmt(f.avg_fare, 2)].forEach((v, i) => {
      const td = document.createElement("td");
      td.textContent = v;
      if (i > 1) td.className = "n";
      tr.append(td);
    });
    tb.append(tr);
  }
}

async function initFilters() {
  const [r] = await rows(`SELECT CAST(min(pickup_date) AS VARCHAR) AS lo, CAST(max(pickup_date) AS VARCHAR) AS hi FROM mart_daily_summary`);
  for (const id of ["f-from", "f-to"]) {
    $(id).min = r.lo;
    $(id).max = r.hi;
  }
  $("f-from").value = r.lo;
  $("f-to").value = r.hi;
  for (const [id, col] of [["f-borough", "pickup_borough"], ["f-payment", "payment_type_desc"]]) {
    const vals = await rows(`SELECT DISTINCT ${col} AS v FROM mart_daily_summary ORDER BY 1`);
    for (const { v } of vals) $(id).append(new Option(v, v));
  }
  for (const id of ["f-from", "f-to", "f-borough", "f-payment"]) {
    $(id).disabled = false;
    $(id).addEventListener("change", () => refresh().catch((e) => setStatus(e.message, true)));
  }
}

function renderResult(data) {
  const t = $("t-result");
  t.replaceChildren();
  if (!data.length) {
    t.append(Object.assign(document.createElement("caption"), { textContent: "No rows." }));
    return;
  }
  const cols = Object.keys(data[0]);
  const head = document.createElement("tr");
  cols.forEach((c) => head.append(Object.assign(document.createElement("th"), { textContent: c })));
  const thead = document.createElement("thead");
  thead.append(head);
  t.append(thead);
  const body = document.createElement("tbody");
  t.append(body);
  for (const r of data.slice(0, 200)) {
    const tr = document.createElement("tr");
    cols.forEach((c) => {
      const v = r[c];
      const td = document.createElement("td");
      td.textContent = typeof v === "number" ? fmt(v, Number.isInteger(v) ? 0 : 2) : v instanceof Date ? v.toISOString().slice(0, 10) : String(v ?? "");
      if (typeof v === "number") td.className = "n";
      tr.append(td);
    });
    body.append(tr);
  }
}

async function runQuery() {
  const qs = $("qstatus");
  qs.classList.remove("err");
  qs.textContent = "Running…";
  const t0 = performance.now();
  try {
    const data = await rows($("q").value);
    renderResult(data);
    qs.textContent = `${data.length} row${data.length === 1 ? "" : "s"} in ${Math.round(performance.now() - t0)} ms` + (data.length > 200 ? " (showing 200)" : "");
  } catch (e) {
    qs.classList.add("err");
    qs.textContent = e.message;
  }
}

async function main() {
  try {
    fetch(abs("data/summary.json"))
      .then((r) => r.json())
      .then((s) => {
        $("datalabel").textContent = `${s.data_label} · refreshed ${s.built_at}`;
      })
      .catch(() => {});
    await startDuckDB();
    await initStatic();
    await initFilters();
    await refresh();
    $("run").disabled = false;
    $("run").addEventListener("click", runQuery);
    $("q").addEventListener("keydown", (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key === "Enter") runQuery();
    });
    await runQuery();
    setStatus("Ready. Change a filter or write your own query below.");
    window.__ready = true;
  } catch (e) {
    console.error(e);
    setStatus("Could not start the in-browser engine: " + e.message + ". The findings above and summary.md still contain the results.", true);
    window.__error = String(e);
  }
}

main();
