"use strict";
const COUNTIES = [ // name, area, x, y, width, height on a simplified map
  ["Cheyenne", "East", 125, 0, 175, 52], ["Kiowa", "East", 105, 52, 195, 48],
  ["Crowley", "West", 20, 52, 85, 48], ["Otero", "West", 0, 100, 105, 76],
  ["Bent", "West", 105, 100, 85, 76], ["Prowers", "East", 190, 100, 110, 76],
  ["Baca", "East", 160, 176, 140, 60]];
const KINDS = {
  sports: ["School sports", "College sports"],
  community: ["Community", "Concert", "School event", "Graduation"],
  big: ["Festival", "Fair or rodeo", "Racing", "Holiday"],
  auctions: ["Auction"],
  outdoors: ["Hunting", "Outdoors"]};
const PAGE = 40;
const $ = s => document.querySelector(s);
const state = { area: "", county: "", kind: "", q: "", shown: PAGE };
let events = [], annual = [], seasons = [];

const noon = iso => new Date(iso + "T12:00:00Z");
const fmt = (iso, o) => new Intl.DateTimeFormat("en-US", { timeZone: "UTC", ...o }).format(noon(iso));
const addDays = (iso, n) => new Date(noon(iso).getTime() + n * 864e5).toISOString().slice(0, 10);

function el(tag, cls, text) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text != null) n.textContent = text;
  return n;
}
function dayName(iso) {
  const long = fmt(iso, { weekday: "long", month: "long", day: "numeric" });
  const year = iso.slice(0, 4) !== today.slice(0, 4) ? ", " + iso.slice(0, 4) : "";
  if (iso === today) return "Today, " + fmt(iso, { month: "long", day: "numeric" });
  if (iso === addDays(today, 1)) return "Tomorrow, " + fmt(iso, { month: "long", day: "numeric" }) + year;
  return long + year;
}
function clock(t) {
  const [h, m] = t.split(":").map(Number);
  return `${h % 12 || 12}:${String(m).padStart(2, "0")} ${h < 12 ? "AM" : "PM"}`;
}
const inPlace = e => e.area === "All" || (!state.area || e.area === state.area) && (!state.county || e.county === state.county);
const hasText = e => {
  const hay = [e.title, e.town, e.county, e.type, e.sport, e.note, e.month].filter(Boolean).join(" ").toLowerCase();
  return state.q.toLowerCase().split(/\s+/).every(w => hay.includes(w));
};

function row(e) {
  const wide = e.area === "All" ? "wide" : e.area;
  const li = el("li", `${wide} ${e.status.replace(" ", "-")}`);
  li.append(el("span", "time" + (e.time ? "" : " none"), e.time ? clock(e.time) : e.end || e.area === "All" ? "All day" : "No time yet"));
  const body = el("div");
  const title = el("div", "title");
  if (/^https:\/\//.test(e.link || "")) {
    const a = el("a", "", e.title); a.href = e.link; a.rel = "noopener"; title.append(a);
  } else title.textContent = e.title;
  body.append(title);
  const where = el("div", "where");
  where.append(el("span", "town", e.town), e.area === "All" ? "" : ` in ${e.county} County`);
  body.append(where);
  const facts = [];
  if (e.sport) facts.push([e.teams, e.sport.toLowerCase()].filter(Boolean).join(" ").replace(/^./, c => c.toUpperCase()));
  if (e.type === "Graduation" || e.type === "Concert") facts.push(e.type);
  if (e.end) facts.push(`Runs through ${fmt(e.end, { month: "long", day: "numeric" })}`);
  if (e.note) facts.push(e.note.replace(/\.$/, ""));
  if (facts.length) body.append(el("div", "where", facts.join(". ")));
  if (e.status !== "Scheduled") body.append(el("span", "flag", e.status === "Check first" ? "Check before you go" : e.status));
  li.append(body);
  return li;
}

// Each season becomes an opening day and a last day, shown in every county.
function seasonDays(s) {
  const day = (date, title, note) => ({ date, title, note, end: null, time: null, sport: null, teams: null, town: "All seven counties",
    county: "", area: "All", type: "Hunting", status: "Scheduled", source: s.source, link: s.link });
  const days = [day(s.opens, `${s.name} season opens`, s.closes ? `Runs through ${fmt(s.closes, { month: "long", day: "numeric" })}`
    : "Closing date depends on the license")];
  if (s.closes) days.push(day(s.closes, `Last day of ${s.name.toLowerCase()} season`, ""));
  return days;
}
function drawSeasons() {
  const open = seasons.filter(s => s.opens <= today && s.closes && s.closes >= today);
  $("#open").hidden = state.kind !== "outdoors" || !open.length;
  $("#open-list").replaceChildren(...open.map(s =>
    el("li", "", `${s.name}, through ${fmt(s.closes, { month: "long", day: "numeric" })}`)));
}

function draw() {
  drawSeasons();
  document.querySelectorAll("[data-area]").forEach(b => b.setAttribute("aria-pressed", b.dataset.area === state.area));
  document.querySelectorAll("[data-kind]").forEach(b => b.setAttribute("aria-pressed", b.dataset.kind === state.kind));
  document.querySelectorAll("#map g").forEach(g => {
    const on = state.county ? g.dataset.county === state.county : state.area === g.dataset.side;
    g.setAttribute("class", `${g.dataset.side}${on ? " on" : state.county || state.area ? " off" : ""}`);
    g.setAttribute("aria-pressed", g.dataset.county === state.county);
  });

  const found = events.filter(e => (e.end || e.date) >= today && inPlace(e) && hasText(e)
    && (!state.kind || KINDS[state.kind].includes(e.type)))
    .map(e => ({ ...e, day: e.date < today ? today : e.date }))
    .sort((a, b) => a.day.localeCompare(b.day) || (a.time || "99").localeCompare(b.time || "99") || a.town.localeCompare(b.town));
  const place = state.county ? `${state.county} County` : state.area ? `the ${state.area} side` : "all seven counties";
  $("#count").textContent = found.length
    ? `${found.length} upcoming ${found.length === 1 ? "event" : "events"} in ${place}`.replace("in the", "on the")
    : "Nothing matches. Try another county, or clear the search.";

  const list = $("#list");
  list.replaceChildren();
  let day, ul;
  for (const e of found.slice(0, state.shown)) {
    if (e.day !== day) {
      day = e.day;
      const box = el("section", "day");
      ul = el("ul");
      box.append(el("h2", "", dayName(day)), ul);
      list.append(box);
    }
    ul.append(row(e));
  }
  $("#more").hidden = found.length <= state.shown;

  const box = $("#annual-list");
  box.replaceChildren();
  const waiting = annual.filter(e => inPlace(e) && hasText(e));
  for (const month of [...new Set(waiting.map(e => e.month))]) {
    const ulm = el("ul");
    waiting.filter(e => e.month === month).forEach(e =>
      ulm.append(el("li", "", `${e.title}, ${e.town}${e.when ? ` (${e.when})` : ""}`)));
    box.append(el("h3", "", month), ulm);
  }
  $("#annual").hidden = !waiting.length;
}

function set(change) {
  Object.assign(state, { shown: PAGE }, change);
  const place = state.county || state.area;
  history.replaceState(null, "", place ? "#" + place.toLowerCase() : location.pathname + location.search);
  try { localStorage.setItem("place", place); } catch { /* private window */ }
  draw();
}
function fromPlace(name) {
  name = (name || "").toLowerCase();
  const c = COUNTIES.find(x => x[0].toLowerCase() === name);
  if (c) return { county: c[0], area: "" };
  return { county: "", area: name === "west" ? "West" : name === "east" ? "East" : "" };
}

function buildMap() {
  const NS = "http://www.w3.org/2000/svg";
  for (const [name, side, x, y, w, h] of COUNTIES) {
    const g = document.createElementNS(NS, "g");
    Object.entries({ "data-county": name, "data-side": side, role: "button", tabindex: 0, "aria-label": `${name} County` })
      .forEach(([k, v]) => g.setAttribute(k, v));
    const r = document.createElementNS(NS, "rect");
    Object.entries({ x, y, width: w, height: h }).forEach(([k, v]) => r.setAttribute(k, v));
    const t = document.createElementNS(NS, "text");
    t.setAttribute("x", x + w / 2); t.setAttribute("y", y + h / 2 + 1); t.textContent = name;
    g.append(r, t);
    const pick = () => set(state.county === name ? { county: "", area: "" } : { county: name, area: "" });
    g.addEventListener("click", pick);
    g.addEventListener("keydown", ev => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); pick(); } });
    $("#map").append(g);
  }
}

async function load(name) {
  const r = await fetch(`data/${name}.json`, { cache: "no-cache" });
  if (!r.ok) throw new Error(name);
  return r.json();
}

async function start() {
  $("#add-link").hidden = !FORM_URL;
  buildMap();
  document.querySelectorAll("[data-area]").forEach(b => b.addEventListener("click", () => set({ area: b.dataset.area, county: "" })));
  document.querySelectorAll("[data-kind]").forEach(b => b.addEventListener("click", () => set({ kind: b.dataset.kind })));
  $("#search").addEventListener("input", ev => set({ q: ev.target.value.trim() }));
  $("#more").addEventListener("click", () => { state.shown += PAGE; draw(); });
  let saved = "";
  try { saved = localStorage.getItem("place"); } catch { /* private window */ }
  Object.assign(state, fromPlace(decodeURIComponent(location.hash.slice(1)) || saved));
  window.addEventListener("hashchange", () => { Object.assign(state, fromPlace(location.hash.slice(1))); draw(); });
  try {
    const [e, a, s] = await Promise.all([load("events"), load("annual"), load("seasons")]);
    seasons = s.seasons;
    const extra = seasons.flatMap(seasonDays);
    events = e.events.concat(extra);
    withChanges(e.events).then(list => { if (list !== e.events) { events = list.concat(extra); draw(); } });
    annual = a.events;
  } catch {
    $("#count").textContent = "The events could not load. Check your connection and refresh the page.";
    return;
  }
  draw();
  try {
    const s = await load("status");
    if (s.lastUpdated) $("#updated").append(` Updated ${fmt(s.lastUpdated.slice(0, 10), { month: "long", day: "numeric", year: "numeric" })}.`);
  } catch { /* the date is only a nicety */ }
}
start();
