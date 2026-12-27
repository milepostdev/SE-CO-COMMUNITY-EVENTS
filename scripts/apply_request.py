#!/usr/bin/env python3
"""Add or remove events, with the duplicate and removed-event checks applied.

By hand:
    python scripts/apply_request.py add '{"date": "2027-03-01", ...}'
    python scripts/apply_request.py remove '{"date": "2027-03-01", "title": "Bingo", "town": "Lamar"}'
In GitHub Actions (site.yml), it copies in the changes made with the form, then handles the site
owner's open issues titled Add event or Remove event:
    python scripts/apply_request.py queue issues.json replies.json
"""
import datetime as dt
import json
import os
import pathlib
import re
import sys

import update_events as u
from matching import is_removed


class Data:
    def __init__(self, folder=u.ROOT / "data", today=None):
        self.folder = folder
        self.today = (today or dt.datetime.now(u.TZ).date()).isoformat()
        self.events = json.loads((folder / "events.json").read_text())["events"]
        self.removed = json.loads((folder / "removed.json").read_text())["removed"]
        synced = folder / "synced.json"
        self.synced = json.loads(synced.read_text())["last"] if synced.exists() else 0

    def save(self):
        self.events.sort(key=u.sort_key)
        u.save(self.folder / "events.json", "events", self.events)
        u.save(self.folder / "removed.json", "removed", self.removed)
        (self.folder / "synced.json").write_text(json.dumps({"last": self.synced}) + "\n")

    def add(self, e, by_person=False):
        """by_person: someone asked for this event on purpose, which overrides an earlier removal."""
        bad = u.problems(e)
        if bad:
            return False, "Not added: " + ", ".join(bad) + "."
        if (e["end"] or e["date"]) < self.today:
            return False, "Not added: that date has passed."
        twin = u.Book(self.events, dt.date.fromisoformat(self.today)).find(e)
        if twin:
            return False, f"Not added: already on the calendar as {twin['title']}, {twin['town']}, {twin['date']}."
        gone = is_removed(e, self.removed)
        if gone and not by_person:
            return False, f"Not added: {gone['title']} was removed on {gone['removedOn']}."
        while gone:
            self.removed.remove(gone)
            gone = is_removed(e, self.removed)
        self.events.append(e)
        return True, f"Added {e['title']}, {e['town']}, {e['date']}."

    def remove(self, want):
        every = want.get("every") is True
        hits = [e for e in self.events if e["title"] == want.get("title") and e["town"] == want.get("town")
                and (e.get("sport") or None) == (want.get("sport") or e.get("sport") or None)
                and (e["date"] == want.get("date") or every and (e["end"] or e["date"]) >= self.today)]
        if not hits:
            return False, "Not removed: no event has exactly that name, town and date. It may already be gone."
        for e in hits[:1] if every else hits:
            self.removed.append({k: e.get(k) for k in ("date", "end", "time", "title", "sport", "teams", "town", "county")}
                                | {"every": every, "removedOn": self.today})
        self.events = [e for e in self.events if e not in hits]
        return True, (f"Removed {hits[0]['title']}, {hits[0]['town']}, "
                      f"{hits[0]['date'] if len(hits) == 1 else str(len(hits)) + ' dates'}. It will not be added again automatically.")


def handle(data, issue, owner):
    """One issue -> reply text, or None if it is not a request from the owner."""
    if issue["author"]["login"].lower() != owner.lower():
        return None
    action = re.match(r"(add|remove) event\b", issue["title"], re.I)
    if not action:
        return None
    block = re.search(r"```json\s*(\{.*?\})\s*```", issue["body"] or "", re.S)
    try:
        want = json.loads(block[1])
    except (TypeError, ValueError):
        return "Nothing changed: the event details could not be read. Send it again from the site."
    return (data.add(want, by_person=True) if action[1].lower() == "add" else data.remove(want))[1]


def script_url():
    """The Google script's address, from config.js. Empty when the form is off."""
    return re.search(r'FORM_URL = "(.*?)"', (u.ROOT / "config.js").read_text())[1]


def pull(data, get=u.fetch, url=None):
    """Copy in changes made with the form since the last time. Each change is handled once."""
    url = script_url() if url is None else url
    if not url:
        return
    try:
        changes = [c for c in json.loads(get(url))["changes"] if c["id"] > data.synced]
    except Exception as e:  # the script being down must not stop the site
        print("Could not read the form's changes:", type(e).__name__)
        return
    for c in sorted(changes, key=lambda c: c["id"]):
        want = c.get("event")
        if c.get("action") not in ("add", "remove") or not isinstance(want, dict):
            print("Skipped a change that could not be read.")
        else:
            print((data.add(want, by_person=True) if c["action"] == "add" else data.remove(want))[1])
        data.synced = c["id"]


def main(args):
    data = Data()
    if args[0] == "queue":
        pull(data)
        owner = os.environ["GITHUB_REPOSITORY_OWNER"]
        replies = []
        for issue in sorted(json.loads(pathlib.Path(args[1]).read_text()), key=lambda i: i["number"]):
            text = handle(data, issue, owner)
            if text:
                print(issue["number"], text)
                replies.append({"number": issue["number"], "text": text})
        data.save()
        pathlib.Path(args[2]).write_text(json.dumps(replies))
        return 0
    want = json.loads(args[1])
    ok, text = data.add(want) if args[0] == "add" else data.remove(want)
    print(text)
    if ok:
        data.save()
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("add", "remove", "queue"):
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1:]))
