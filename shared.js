"use strict";
// Used by the calendar and by the Add or remove page: places, the check for repeats, and changes people sent in.
// Keep TOWNS, TYPES and the matching rules the same as scripts/update_events.py and scripts/matching.py. Tests compare them.
const TOWNS = {
  "Otero": ["La Junta", "Rocky Ford", "Swink", "Manzanola", "Fowler", "Cheraw"],
  "Bent": ["Las Animas", "Hasty", "McClave"],
  "Crowley": ["Ordway", "Crowley", "Olney Springs", "Sugar City"],
  "Prowers": ["Lamar", "Holly", "Granada", "Wiley", "Hartman", "Bristol"],
  "Baca": ["Springfield", "Walsh", "Pritchett", "Two Buttes", "Vilas", "Campo"],
  "Kiowa": ["Eads", "Haswell", "Sheridan Lake"],
  "Cheyenne": ["Cheyenne Wells", "Kit Carson", "Arapahoe", "Wild Horse"]
};
const TYPES = ["School sports", "College sports", "Community", "Concert", "School event", "Graduation", "Festival", "Fair or rodeo", "Racing", "Holiday", "Auction", "Outdoors"];
const areaOf = county => ["Otero", "Bent", "Crowley"].includes(county) ? "West" : "East";
const countyOf = town => Object.keys(TOWNS).find(c => TOWNS[c].includes(town)) || "";
const today = new Intl.DateTimeFormat("en-CA", { timeZone: "America/Denver" }).format(new Date());

// ---- Is it the same event? A copy of scripts/matching.py ----
const Same = (() => {
  const list = s => new Set(s.split(" "));
  const SYN = { fest: "festival", xmas: "christmas", bbq: "barbecue", commencement: "graduation", grad: "graduation", fourth: "4th",
    independence: "4th", vet: "veteran", sr: "senior", jr: "junior", firework: "fireworks" };
  const FILLER = list("a an and the of at in on for to with by from annual yearly event presents presented live performance ceremony high school hs colorado co county town city downtown");
  const PARTS = list("parade rodeo dance race run walk 5k 10k fireworks breakfast lunch dinner supper sale auction bingo cards carnival derby tournament meeting market raffle tour workshop class movie game");
  const MEETS = ["wrestling", "track", "golf", "cross country"];
  const SCHOOLS = ["La Junta", "Rocky Ford", "Swink", "Manzanola", "Fowler", "Cheraw", "Las Animas", "McClave", "Lamar", "Holly", "Granada",
    "Wiley", "Springfield", "Walsh", "Eads", "Cheyenne Wells", "Kit Carson", "Crowley County", "Plainview"].map(s => s.toLowerCase());
  const pieces = t => t.match(/[a-z0-9]+/g) || [];
  const noS = w => w.replace(/s+$/, "");
  const loose = t => pieces(t.toLowerCase().replace(/['\u2019]/g, "")).map(noS).join(" ");
  function team(name) {
    const low = name.toLowerCase();
    if (/campo|vilas|pritchett|south baca/.test(low)) return "south baca";
    if (/college|\blcc\b|\bocc\b|\boc\b/.test(low)) {
      if (low.includes("lamar") || low.includes("lcc")) return "lamar college";
      if (low.includes("otero") || /\boc/.test(low)) return "otero college";
    } else {
      const s = SCHOOLS.find(x => new RegExp(`\\b${x}\\b`).test(low));
      if (s) return s;
    }
    return loose(low.replace(/[([].*$|#\d+|\b(high school|hs|school)\b/g, " "));
  }
  function pair(title) {
    const text = title.replace(/^[\w' ]*\b(basketball|volleyball|football|softball|baseball|soccer|wrestling|tennis|golf)\b\s*[:,-]?\s*/i, "");
    const m = text.split(/\s+(?:@|at|vs?\.?|versus)\s+/i);
    if (m.length !== 2) return "";
    const [a, b] = m.map(team).sort();
    return a && b && a !== b ? `${a}|${b}` : "";
  }
  function words(e) {
    const skip = new Set([...FILLER, ...loose(e.town).split(" "), ...e.town.toLowerCase().split(/\s+/)]);
    const text = e.title.toLowerCase().replace(/['\u2019]/g, "").replace(/&/g, " and ")
      .replace(/\bjuly (4th|4|fourth)\b|\b(4th|fourth) of july\b|\bindependence day\b/g, " 4th ").replace(/\b\d+(st|nd|rd|th) annual\b|\b20\d\d\b/g, " ");
    const out = new Set();
    for (let w of pieces(text)) {
      w = Object.hasOwn(SYN, w) ? SYN[w] : w;
      if (!PARTS.has(w) && w.length > 3 && !w.endsWith("ss")) w = noS(w);
      w = Object.hasOwn(SYN, w) ? SYN[w] : w;
      if (!skip.has(w)) out.add(w);
    }
    return out;
  }
  // Letters two words share, counted the way Python's difflib does.
  function shared(a, b) {
    let best = 0, x = 0, y = 0;
    for (let i = 0; i < a.length; i++) for (let j = 0; j < b.length; j++) {
      let k = 0;
      while (i + k < a.length && j + k < b.length && a[i + k] === b[j + k]) k++;
      if (k > best) [best, x, y] = [k, i, j];
    }
    return best && best + shared(a.slice(0, x), b.slice(0, y)) + shared(a.slice(x + best), b.slice(y + best));
  }
  const alike = (a, b) => a === b || Math.min(a.length, b.length) >= 5 && 2 * shared(a, b) / (a.length + b.length) >= 0.85;
  function sameWords(a, b) {
    if (loose(a.title) === loose(b.title)) return true;
    const x = [...words(a)], y = [...words(b)];
    if (!x.length || !y.length) return false;
    const onlyX = x.filter(w => !y.some(v => alike(w, v))), onlyY = y.filter(w => !x.some(v => alike(w, v)));
    if (!onlyX.length && !onlyY.length) return true;
    const common = Math.min(x.length - onlyX.length, y.length - onlyY.length);
    if (!common) return false;
    const part = [...onlyX, ...onlyY].some(w => PARTS.has(w));
    if (!onlyX.length || !onlyY.length) return !!a.time && a.time === b.time || common >= 2 && !part;
    return common / (common + onlyX.length + onlyY.length) >= 0.75 && !part;
  }
  function listing(a, b) {
    const [s, t] = [a, b].map(e => (e.sport || "").toLowerCase());
    if (s && t && s !== t) return false;
    const p = pair(a.title), q = pair(b.title);
    if ((s || t) && p && q) return p === q;
    if (a.town !== b.town) return false;
    return MEETS.includes(s) && s === t || sameWords(a, b);
  }
  return (a, b) => a.date <= (b.end || b.date) && b.date <= (a.end || a.date) && listing(a, b);
})();

// ---- Changes people sent in ----
// The form saves changes with the Google script in relay/Code.gs. GitHub copies them into data/events.json a few times
// a day. Until then, the page adds them itself, so a change shows up right away.
function okEvent(e) {
  const day = d => typeof d === "string" && /^\d{4}-\d\d-\d\d$/.test(d) && !isNaN(new Date(d + "T12:00:00Z"));
  return !!e && typeof e === "object" && Object.values(e).every(v => v === null || typeof v === "string" && v.length <= 500)
    && day(e.date) && (e.end === null || day(e.end) && e.end >= e.date) && (e.time === null || /^([01]\d|2[0-3]):[0-5]\d$/.test(e.time))
    && !!e.title?.trim() && !!e.town && !!e.source && TYPES.includes(e.type) && ["Scheduled", "Check first", "Canceled"].includes(e.status)
    && typeof e.note === "string" && Object.hasOwn(TOWNS, e.county) && e.area === areaOf(e.county) && (countyOf(e.town) || e.county) === e.county
    && (!e.link || /^https?:\/\/\S+$/.test(e.link));
}
function applyChanges(events, changes, last) {
  let out = events.slice();
  for (const c of changes.filter(c => c && c.id > last).sort((a, b) => a.id - b.id)) {
    const e = c.event;
    if (c.action === "add" && okEvent(e)) {
      if ((e.end || e.date) >= today && !out.some(x => Same(x, e))) out.push(e);
    } else if (c.action === "remove" && e && typeof e === "object") {
      out = out.filter(x => !(x.title === e.title && x.town === e.town && (!e.sport || x.sport === e.sport)
        && (x.date === e.date || e.every === true && (x.end || x.date) >= today)));
    }
  }
  return out.sort((a, b) => a.date.localeCompare(b.date));
}
// Events with the newest changes added. Without the Google script, it gives back what GitHub has.
async function withChanges(events) {
  if (!FORM_URL) return events;
  try {
    const [r, s] = await Promise.all([fetch(FORM_URL, { signal: AbortSignal.timeout(15000) }), fetch("data/synced.json", { cache: "no-cache" })]);
    const [{ changes }, { last }] = await Promise.all([r.json(), s.json()]);
    return applyChanges(events, changes, last);
  } catch { return events; }
}
