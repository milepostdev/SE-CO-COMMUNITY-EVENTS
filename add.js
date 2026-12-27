"use strict";
// Keep TOWNS the same as COUNTY_TOWNS in scripts/update_events.py. A test checks it.
const TOWNS = {
  "Otero": ["La Junta", "Rocky Ford", "Swink", "Manzanola", "Fowler", "Cheraw"],
  "Bent": ["Las Animas", "Hasty", "McClave"],
  "Crowley": ["Ordway", "Crowley", "Olney Springs", "Sugar City"],
  "Prowers": ["Lamar", "Holly", "Granada", "Wiley", "Hartman", "Bristol"],
  "Baca": ["Springfield", "Walsh", "Pritchett", "Two Buttes", "Vilas", "Campo"],
  "Kiowa": ["Eads", "Haswell", "Sheridan Lake"],
  "Cheyenne": ["Cheyenne Wells", "Kit Carson", "Arapahoe", "Wild Horse"]
};
const WEST = ["Otero", "Bent", "Crowley"];
// What people see, the type used in data/events.json, and an example name.
const KINDS = [
  ["Community", "Community", "Spring craft fair"],
  ["Game or meet", "School sports", "Eads at Swink"],
  ["School event", "School event", "Lamar High School homecoming"],
  ["Concert or show", "Concert", "Spring band concert"],
  ["Festival or parade", "Festival", "Main Street parade"],
  ["Fair or rodeo", "Fair or rodeo", "County fair and rodeo"],
  ["Auction or sale", "Auction", "Farm equipment auction"],
  ["Race", "Racing", "Saturday night races"],
  ["Holiday", "Holiday", "4th of July fireworks"],
  ["Hunting or outdoors", "Outdoors", "Kids fishing derby"]];

const $ = s => document.querySelector(s);
const val = id => $("#" + id).value.trim().replace(/\s+/g, " ");
const today = new Intl.DateTimeFormat("en-CA", { timeZone: "America/Denver" }).format(new Date());
const long = iso => new Intl.DateTimeFormat("en-US", { timeZone: "UTC", weekday: "long", month: "long", day: "numeric", year: "numeric" })
  .format(new Date(iso + "T12:00:00Z"));
const usDate = iso => iso.replace(/(\d+)-(\d+)-(\d+)/, "$2/$3/$1");
const clock = t => { const [h, m] = t.split(":"); return `${h % 12 || 12}:${m} ${h < 12 ? "AM" : "PM"}`; };
const remember = (k, v) => { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch { /* private window */ } };
const REPO = "https://github.com/milepostdev/SE-CO-COMMUNITY-EVENTS";
const REASONS = ["It was canceled", "It is listed twice", "It is not a real or public event", "Something else"];
let listed = [], mode = "add", picked = null;

const kind = () => KINDS[document.querySelector("[name=kind]:checked")?.value];
const isGame = () => kind()?.[1] === "School sports";
const place = () => {
  const town = $("#town").value;
  if (town !== "other") return { town, county: Object.keys(TOWNS).find(c => TOWNS[c].includes(town)) || "" };
  return { town: val("place"), county: $("#county").value };
};

function radio(name, value, text, extra) {
  const label = document.createElement("label"), input = document.createElement("input"), span = document.createElement("span");
  Object.assign(input, { type: "radio", name, value });
  span.textContent = text;
  if (extra) { const small = document.createElement("small"); small.textContent = extra; span.append(small); }
  label.append(input, span);
  return label;
}
function build() {
  KINDS.forEach(([name], i) => $("#kinds").append(radio("kind", i, name)));
  REASONS.forEach(name => $("#reasons").append(radio("reason", name, name)));
  for (const [county, towns] of Object.entries(TOWNS)) {
    const group = document.createElement("optgroup");
    group.label = `${county} County`;
    towns.forEach(t => group.append(new Option(t)));
    $("#town").append(group);
    $("#county").append(new Option(county));
  }
  $("#town").append(new Option("Somewhere else", "other"));
  const last = remember("add-town");
  if (last && Object.values(TOWNS).flat().includes(last)) $("#town").value = last;
  $("#date").min = $("#end").min = today;
}

// Show and hide the boxes that depend on other answers.
function shape() {
  const k = kind();
  $("#game").hidden = !isGame();
  $("#title-label").textContent = isGame() ? "Teams or meet name" : "Event name";
  $("#title-hint").textContent = `For example, ${k ? k[2] : KINDS[0][2]}`;
  $("#end-box").hidden = !$("#multi").checked;
  $("#end").min = $("#date").value || today;
  $("#other").hidden = $("#town").value !== "other";
  // Help people spot an event that is already on the calendar.
  const { town, county } = place(), date = $("#date").value;
  const same = town && date ? listed.filter(e => e.town === town && e.county === county && e.date <= date && (e.end || e.date) >= date) : [];
  const box = $("#same");
  box.hidden = !same.length;
  box.replaceChildren();
  if (same.length) {
    const p = document.createElement("p"), ul = document.createElement("ul");
    p.textContent = `Already on the calendar in ${town} that day:`;
    same.forEach(e => { const li = document.createElement("li"); li.textContent = e.title + (e.time ? `, ${clock(e.time)}` : ""); ul.append(li); });
    box.append(p, ul);
  }
}

function problems() {
  const out = [], need = (id, bad, text) => bad && out.push([id, text]);
  const date = $("#date").value, end = $("#end").value;
  need("kind", !kind(), "Pick the closest one.");
  need("sport", isGame() && !$("#sport").value, "Choose a sport.");
  need("title", val("title").length < 3, isGame() ? "Enter the teams or the meet name." : "Enter the event name.");
  need("date", !date || date < today, date ? "That date has passed. Enter today or later." : "Enter the date.");
  if ($("#multi").checked) need("end", !end || end <= date, end ? "The last day must be after the first day." : "Enter the last day.");
  need("town", !$("#town").value, "Choose a town.");
  if ($("#town").value === "other") {
    need("place", !val("place"), "Enter the name of the place.");
    need("county", !$("#county").value, "Choose a county.");
  }
  return out;
}
const target = id => ["kind", "pick", "reason"].includes(id) ? $(`[name=${id}]`) || $("#find") : $("#" + id);
function mark(id, text) {
  const box = $(`#${id}-error`), input = target(id);
  box.textContent = text;
  box.hidden = !text;
  const hint = $(`#${id}-hint`) ? `${id}-hint` : "";
  const by = [text && `${id}-error`, hint].filter(Boolean).join(" ");
  by ? input.setAttribute("aria-describedby", by) : input.removeAttribute("aria-describedby");
  text ? input.setAttribute("aria-invalid", "true") : input.removeAttribute("aria-invalid");
}
const CHECKED = ["kind", "sport", "title", "date", "end", "town", "place", "county"];

// The same shape as one line of data/events.json.
function entry() {
  const { town, county } = place(), src = val("source"), teams = $("#teams").value;
  const web = src.match(/(https?:\/\/|www\.)\S+/i)?.[0] || (/^[\w-]+(\.[\w-]+)+(\/\S*)?$/.test(src) ? src : "");
  const link = web && (/^http/i.test(web) ? web : "https://" + web), host = src.replace(web, "").replace(/[\s,:;-]+$/, "").trim();
  const line = {
    date: $("#date").value, end: $("#multi").checked ? $("#end").value : null, time: $("#time").value.slice(0, 5) || null, title: val("title"),
    sport: isGame() ? $("#sport").value : null, teams: isGame() && teams || null,
    town, county, area: WEST.includes(county) ? "West" : "East",
    type: isGame() && /men/i.test(teams) ? "College sports" : kind()[1],
    status: "Scheduled", note: [val("venue"), val("note")].filter(Boolean).join(". "),
    source: host || "Submitted through this site" };
  if (link) line.link = link;
  return line;
}
function message(e) {
  return {
    "Event": e.title, "Kind": [e.type, e.teams, e.sport].filter(Boolean).join(", "),
    "Date": usDate(e.date) + (e.end ? ` to ${usDate(e.end)}` : ""), "Start time": e.time ? clock(e.time) : "Not given",
    "Where": `${e.town}, ${e.county} County (${e.area})`, "Building or address": val("venue") || "Not given",
    "Host or link": val("source") || "Not given", "Notes": val("note") || "None" };
}

// ---- Removing ----
const searchText = e => `${e.title} ${e.town} ${e.county} ${e.type} ${e.sport || ""} ${long(e.date)} ${usDate(e.date)} ${usDate(e.date).replace(/\b0/g, "")}`.toLowerCase();
const upcoming = () => listed.filter(e => (e.end || e.date) >= today);
const sameSeries = () => picked ? upcoming().filter(e => e.title === picked.title && e.town === picked.town && e.sport === picked.sport) : [];
function showMatches() {
  const terms = $("#find").value.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const found = upcoming().filter(e => terms.every(w => searchText(e).includes(w)));
  const show = found.slice(0, 6);
  if (picked && !show.includes(picked)) picked = null;
  $("#matches").replaceChildren(...show.map(e => {
    const label = radio("pick", listed.indexOf(e), e.title, `${long(e.date)}${e.time ? `, ${clock(e.time)}` : ""}. ${e.town}${e.teams ? `, ${e.teams.toLowerCase()}` : ""}${e.sport ? ` ${e.sport.toLowerCase()}` : ""}`);
    label.firstChild.checked = e === picked;
    return label;
  }));
  $("#matches-note").textContent = !listed.length ? "Loading the calendar." : !found.length ? "Nothing matches. Try the town or part of the name."
    : found.length > show.length ? `Showing 6 of ${found.length}. Type more to narrow it down.` : "";
  showEvery();
}
function showEvery() {
  const n = sameSeries().length;
  $("#every-box").hidden = n < 2;
  if (n < 2) $("#every").checked = false;
  $("#every-text").textContent = `Remove all ${n} upcoming dates, not just this one`;
}
const reason = () => document.querySelector("[name=reason]:checked")?.value;
function removalProblems() {
  return [!picked && ["pick", "Pick the event to remove."], !reason() && ["reason", "Pick a reason."]].filter(Boolean);
}
const removal = () => ({ date: picked.date, title: picked.title, town: picked.town, sport: picked.sport, every: $("#every").checked });
function removalMessage(e) {
  return { "Event": e.title, "Date": e.every ? `All ${sameSeries().length} upcoming dates` : usDate(e.date), "Where": e.town, "Reason": reason(), "Notes": val("detail") || "None" };
}

// ---- Sending ----
// What each tab checks, sends and says.
const MODES = {
  add: { form: "#form", check: problems, ids: CHECKED, data: entry, words: message, issue: "Add event", button: "Add to the calendar",
    now: "Site owner: add it now", done: "Event sent", more: "Add another event",
    next: "It should be on the calendar in about two minutes. If it was already listed, it will not be added twice." },
  remove: { form: "#remove", check: removalProblems, ids: ["pick", "reason"], data: removal, words: removalMessage, issue: "Remove event",
    button: "Remove from the calendar", now: "Site owner: remove it now", done: "Removal sent", more: "Remove another event",
    next: "It should be off the calendar in about two minutes. It will not be added again automatically." }};
const M = () => MODES[mode];

// A GitHub issue with everything filled in. The site only acts on issues from the owner's account.
function issueLink(d) {
  const about = Object.entries(M().words(d)).map(([k, v]) => `${k}: ${v}`).join("\n");
  const body = `${about}\n\nThe site reads the lines below. Change them only if something is wrong.\n\n\`\`\`json\n${JSON.stringify(d, null, 1)}\n\`\`\`\n`;
  return `${REPO}/issues/new?${new URLSearchParams({ title: `${M().issue}: ${d.title}, ${d.town}, ${usDate(d.date)}`, body })}`;
}
function setMode(next) {
  mode = next;
  document.querySelectorAll("[data-mode]").forEach(b => b.setAttribute("aria-pressed", b.dataset.mode === mode));
  for (const [k, m] of Object.entries(MODES)) $(m.form).hidden = k !== mode;
  $("#now").textContent = M().now;
  $("#owner").hidden = !!FORM_URL;
  document.querySelectorAll(".go").forEach(b => { b.hidden = !FORM_URL; });
  $("#failed").hidden = $("#done").hidden = true;
  history.replaceState(null, "", mode === "remove" ? "#remove" : location.pathname + location.search);
}
function valid() {
  $("#failed").hidden = true;
  const bad = M().check();
  M().ids.forEach(id => mark(id, bad.find(b => b[0] === id)?.[1] || ""));
  if (bad.length) target(bad[0][0])?.focus();
  return !bad.length;
}
function fail(text) {
  $("#failed-text").textContent = text;
  $("#failed").hidden = false;
  $("#failed").focus();
}
function askCode(text) {
  $(`${M().form} .go`).before($("#code-box"));
  $("#code-box").hidden = false;
  $("#code-error").textContent = text;
  $("#code-error").hidden = !text;
  $("#code").focus();
}
async function send(ev) {
  ev.preventDefault();
  const button = $(`${M().form} .go`);
  if (button.disabled || !valid() || !FORM_URL) return;
  if (!$("#code-box").hidden && !val("code")) return askCode("Enter the group code.");
  const d = M().data(), m = M(), code = $("#code-box").hidden ? remember("add-code") || "" : val("code");
  button.disabled = true;
  button.textContent = "Sending";
  try {
    // Sent as plain text because the relay cannot answer the extra check browsers make for JSON.
    const r = await fetch(FORM_URL, { method: "POST", signal: AbortSignal.timeout(30000),
      body: JSON.stringify({ code, trap: $("#botcheck").checked, action: mode, event: d }) });
    const reply = await r.json();
    if (reply.error === "code") askCode(code ? "That code did not work. Check it and try again." : "");
    else if (reply.error === "busy") fail("Too many changes were sent today. Try again tomorrow.");
    else if (!reply.ok) throw new Error(reply.error);
    else finish(d, m, code);
  } catch {
    fail(`This may not have been sent. Your answers are still here. Check your connection and press ${m.button} again. Sending it twice does no harm.`);
  }
  button.disabled = false;
  button.textContent = m.button;
}
function finish(d, m, code) {
  remember("add-code", code);
  $("#code-box").hidden = true;
  if (mode === "add") { remember("add-town", $("#town").value); listed.push(d); }
  else { const gone = d.every ? sameSeries() : [picked]; listed = listed.filter(e => !gone.includes(e)); }
  $("#done-title").textContent = m.done;
  $("#done-text").textContent = `${d.title}, ${d.town}, ${d.every ? "all upcoming dates" : long(d.date)}${d.time ? ` at ${clock(d.time)}` : ""}.`;
  $("#done-next").textContent = m.next;
  $("#again").textContent = m.more;
  $(m.form).hidden = true;
  $("#done").hidden = false;
  $("#done").focus();
  scrollTo(0, 0);
}

// Keep the kind, sport and town, since people often add several in a row.
function again() {
  ["title", "date", "time", "end", "venue", "source", "note", "find", "detail"].forEach(id => { $("#" + id).value = ""; });
  $("#multi").checked = false;
  picked = null;
  setMode(mode);
  shape();
  showMatches();
  $(mode === "add" ? "#title" : "#find").focus();
}
async function copy() {
  const text = Object.entries(M().words(M().data())).map(([k, v]) => `${k}: ${v}`).join("\n");
  try { await navigator.clipboard.writeText(text); $("#copy").textContent = "Copied"; }
  catch { $("#copy").textContent = "Could not copy"; }
  setTimeout(() => { $("#copy").textContent = "Copy what I wrote"; }, 2500);
}

build();
shape();
setMode(location.hash === "#remove" ? "remove" : "add");
showMatches();
$("#off").hidden = !!FORM_URL;
document.querySelectorAll("[data-mode]").forEach(b => b.addEventListener("click", () => setMode(b.dataset.mode)));
for (const m of Object.values(MODES)) $(m.form).addEventListener("submit", send);
document.querySelector("main").addEventListener("input", ev => {
  if (ev.target.id === "find") showMatches();
  if (ev.target.name === "pick") { picked = listed[ev.target.value]; showEvery(); }
  if (mode === "add") shape();
  const id = ev.target.name || ev.target.id;
  if (M().ids.includes(id) && !$(`#${id}-error`).hidden) mark(id, M().check().find(b => b[0] === id)?.[1] || "");
});
$("#now").addEventListener("click", () => { if (valid()) window.open(issueLink(M().data()), "_blank", "noopener"); });
window.addEventListener("hashchange", () => setMode(location.hash === "#remove" ? "remove" : "add"));
$("#again").addEventListener("click", again);
$("#copy").addEventListener("click", copy);
fetch("data/events.json", { cache: "no-cache" }).then(r => r.json()).then(d => { listed = d.events; shape(); showMatches(); })
  .catch(() => { $("#matches-note").textContent = "The calendar could not load. Refresh the page to try again."; });
