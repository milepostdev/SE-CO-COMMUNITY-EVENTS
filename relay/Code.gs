/**
 * Form relay for the events site. It runs in Google Apps Script (script.google.com), free, in the site owner's account.
 *
 * Setup:
 * 1. GitHub: Settings > Developer settings > Personal access tokens > Fine-grained tokens > Generate new token.
 *    Only select repositories: this one. Repository permissions: Actions, Read and write. Nothing else.
 * 2. script.google.com > New project. Replace what is there with this file and save.
 * 3. Project Settings > Script Properties. Add GITHUB_TOKEN (the token) and GROUP_CODE (the word people type in).
 *    Never put either one in a file in this repository.
 * 4. Deploy > New deployment > Web app. Execute as: Me. Who has access: Anyone.
 * 5. Put the web app address, which ends in /exec, in config.js.
 */
const WORKFLOW = "https://api.github.com/repos/milepostdev/SE-CO-COMMUNITY-EVENTS/actions/workflows/site.yml/dispatches";
const PER_DAY = 60;

function doPost(e) {
  return ContentService.createTextOutput(JSON.stringify(handle(e))).setMimeType(ContentService.MimeType.JSON);
}

function doGet() {
  const set = PropertiesService.getScriptProperties();
  const ready = !!set.getProperty("GITHUB_TOKEN") && !!set.getProperty("GROUP_CODE");
  return ContentService.createTextOutput(ready ? "The relay is ready." : "Add GITHUB_TOKEN and GROUP_CODE in Script Properties.");
}

function handle(e) {
  const text = (e && e.postData && e.postData.contents) || "";
  if (!text || text.length > 6000) return { ok: false, error: "bad" };
  let ask;
  try { ask = JSON.parse(text); } catch (err) { return { ok: false, error: "bad" }; }
  if (!ask || ask.trap || !["add", "remove"].includes(ask.action) || typeof ask.event !== "object") return { ok: false, error: "bad" };

  const set = PropertiesService.getScriptProperties(), cache = CacheService.getScriptCache();
  const want = tidy(set.getProperty("GROUP_CODE")), token = set.getProperty("GITHUB_TOKEN");
  if (!want || !token) return { ok: false, error: "setup" };
  // Slow down anyone guessing the code.
  const wrong = Number(cache.get("wrong") || 0);
  if (wrong >= 30) return { ok: false, error: "busy" };
  if (tidy(ask.code) !== want) {
    if (ask.code) cache.put("wrong", String(wrong + 1), 3600);
    return { ok: false, error: "code" };
  }

  const lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try {
    const day = new Date().toISOString().slice(0, 10), used = (set.getProperty("USED") || "").split(" ");
    const count = used[0] === day ? Number(used[1]) : 0;
    if (count >= PER_DAY) return { ok: false, error: "busy" };
    set.setProperty("USED", day + " " + (count + 1));
  } finally { lock.releaseLock(); }

  const reply = UrlFetchApp.fetch(WORKFLOW, {
    method: "post", contentType: "application/json", muteHttpExceptions: true,
    headers: { Authorization: "Bearer " + token, Accept: "application/vnd.github+json" },
    payload: JSON.stringify({ ref: "main", inputs: { request: JSON.stringify({ action: ask.action, event: ask.event }) } }) });
  const code = reply.getResponseCode();
  if (code >= 200 && code < 300) return { ok: true };
  console.error("GitHub said " + code + ": " + reply.getContentText().slice(0, 300));
  return { ok: false, error: "github" };
}

function tidy(text) { return String(text || "").trim().toLowerCase(); }

/** Run this once from the editor. It asks for permission and checks the token without changing the calendar. */
function check() {
  const token = PropertiesService.getScriptProperties().getProperty("GITHUB_TOKEN");
  const reply = UrlFetchApp.fetch(WORKFLOW, { method: "post", contentType: "application/json", muteHttpExceptions: true,
    headers: { Authorization: "Bearer " + token, Accept: "application/vnd.github+json" }, payload: JSON.stringify({ ref: "main" }) });
  console.log(reply.getResponseCode() < 300 ? "The token works. The site is refreshing now." : "The token did not work: " + reply.getContentText());
}
