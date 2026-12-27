/**
 * Saves the add and remove requests from the events site. It runs in Google Apps Script (script.google.com), free,
 * in the site owner's account. It holds no passwords or keys and cannot reach anything else in the account.
 *
 * Setup:
 * 1. script.google.com > New project. Replace what is there with this file and save.
 * 2. Deploy > New deployment > Web app. Execute as: Me. Who has access: Anyone.
 * 3. Put the web app address, which ends in /exec, in config.js.
 * After changing this file: Deploy > Manage deployments > Edit > New version. The address stays the same.
 */
const PER_DAY = 60;
const KEEP = 300; // GitHub copies changes into the calendar a few times a day, so old ones are only a spare.

/** The site and GitHub read the saved changes here. */
function doGet() { return reply({ ok: true, changes: saved() }); }

/** The form sends one change here. */
function doPost(e) { return reply(save((e && e.postData && e.postData.contents) || "")); }

function saved() {
  const all = PropertiesService.getScriptProperties().getProperties();
  return Object.keys(all).filter(k => k.startsWith("change-")).map(k => JSON.parse(all[k])).sort((a, b) => a.id - b.id);
}

function save(text) {
  if (!text || text.length > 2500) return { ok: false, error: "bad" };
  let ask;
  try { ask = JSON.parse(text); } catch (err) { return { ok: false, error: "bad" }; }
  if (!ask || ask.trap || !["add", "remove"].includes(ask.action) || !ask.event || typeof ask.event !== "object") return { ok: false, error: "bad" };

  const props = PropertiesService.getScriptProperties(), lock = LockService.getScriptLock();
  lock.waitLock(15000);
  try {
    const day = new Date().toISOString().slice(0, 10), used = (props.getProperty("used") || "").split(" ");
    const count = used[0] === day ? Number(used[1]) : 0;
    if (count >= PER_DAY) return { ok: false, error: "busy" };
    const id = Math.max(Date.now(), Number(props.getProperty("last") || 0) + 1); // always larger than the one before
    const next = { used: day + " " + (count + 1), last: String(id) };
    next["change-" + id] = JSON.stringify({ id: id, action: ask.action, event: ask.event });
    const old = saved();
    old.slice(0, Math.max(0, old.length + 1 - KEEP)).forEach(c => props.deleteProperty("change-" + c.id));
    props.setProperties(next);
    return { ok: true, id: id };
  } finally { lock.releaseLock(); }
}

function reply(data) {
  return ContentService.createTextOutput(JSON.stringify(data)).setMimeType(ContentService.MimeType.JSON);
}
