#!/usr/bin/env python3
"""Refresh data/events.json from the Kiowa County Press public feeds.

Rules: add new events, fill in missing details, never delete anything, never add a duplicate
(see matching.py) and never bring back an event listed in data/removed.json.
A feed that fails is skipped and reported in data/status.json.
Standard library only.
"""
import datetime as dt
import html
import json
import pathlib
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

from matching import is_removed, same_event

ROOT = pathlib.Path(__file__).resolve().parent.parent
EVENTS = ROOT / "data" / "events.json"
STATUS = ROOT / "data" / "status.json"
REMOVED = ROOT / "data" / "removed.json"
# Keep in step with KINDS in app.js. A type missing there shows only under Everything.
TYPES = {"School sports", "College sports", "Community", "Concert", "School event", "Graduation", "Festival",
         "Fair or rodeo", "Racing", "Holiday", "Auction", "Outdoors"}
FIELDS = {"date", "end", "time", "title", "sport", "teams", "town", "county", "area", "type", "status", "note", "source"}
TZ = ZoneInfo("America/Denver")
BASE = "https://kiowacountypress.net/taxonomy/term/{}/feed"
FEEDS = {"events": BASE.format(768), "sports": BASE.format(1272), "schools": BASE.format(1275)}
SOURCE = "Kiowa County Press"

COUNTY_TOWNS = {
    "Otero": ["La Junta", "Rocky Ford", "Swink", "Manzanola", "Fowler", "Cheraw"],
    "Bent": ["Las Animas", "Hasty", "McClave"],
    "Crowley": ["Ordway", "Crowley", "Olney Springs", "Sugar City"],
    "Prowers": ["Lamar", "Holly", "Granada", "Wiley", "Hartman", "Bristol"],
    "Baca": ["Springfield", "Walsh", "Pritchett", "Two Buttes", "Vilas", "Campo"],
    "Kiowa": ["Eads", "Haswell", "Sheridan Lake"],
    "Cheyenne": ["Cheyenne Wells", "Kit Carson", "Arapahoe", "Wild Horse"],
}
TOWNS = {t: c for c, ts in COUNTY_TOWNS.items() for t in ts}
WEST = {"Otero", "Bent", "Crowley"}
# School name in the schedules -> town where its home games are played.
SCHOOLS = {s: s for s in [
    "La Junta", "Rocky Ford", "Swink", "Manzanola", "Fowler", "Cheraw", "Las Animas", "McClave",
    "Lamar", "Holly", "Granada", "Wiley", "Springfield", "Walsh", "Eads", "Cheyenne Wells", "Kit Carson"]}
SCHOOLS.update({"Crowley County": "Ordway", "South Baca": "Campo, Vilas or Pritchett", "Plainview": "Sheridan Lake"})
EXTRA_TOWNS = {"Campo, Vilas or Pritchett": "Baca"}

MONTHS = {m: i for i, m in enumerate(
    "January February March April May June July August September October November December".split(), 1)}
SPORT_NAMES = ["basketball", "volleyball", "football", "softball", "baseball", "soccer", "wrestling",
               "track", "golf", "cross country", "tennis"]
SKIP_COMMUNITY = re.compile(
    r"\b(council|commission(er)?s?|board|trustees|work session|offices? closed|closed|hearing|agenda|"
    r"authority|district meeting|no school)\b", re.I)
SCHOOL_EVENT = re.compile(
    r"\b(concert|recital|musical|school play|talent show|homecoming|prom|graduation|commencement|"
    r"christmas program|holiday program|spring program|music program|veterans day program|carnival|art show)\b", re.I)
SKIP_SCHOOL = re.compile(
    r"\b(practice|rehearsal|meeting|committee|fitting|junior high|jh|jr\.? h|middle school|"
    r"junior varsity only|setup|set up|tickets?|orders?|deadline|pictures?)\b", re.I)


def county_of(town):
    return TOWNS.get(town) or EXTRA_TOWNS.get(town)


def area_of(county):
    return "West" if county in WEST else "East"


def clean(text):
    text = html.unescape(re.sub(r"<[^>]+>", "", text))
    return re.sub(r"\s+", " ", text).strip()


def parse_time(text):
    """Pull a leading time off a line. Returns ('HH:MM' or None, remaining text)."""
    m = re.match(r"^(\d{1,2})(?::(\d{2}))?\s*([ap])\.?\s*m\.?\s*(?:[-\u2013\u2014:]\s*)?(.*)$", text, re.I)
    if m:
        hour = int(m[1]) % 12 + (12 if m[3].lower() == "p" else 0)
        return f"{hour:02d}:{int(m[2] or 0):02d}", m[4].strip()
    m = re.match(r"^noon\b\s*[-\u2013\u2014:]?\s*(.*)$", text, re.I)
    return ("12:00", m[1].strip()) if m else (None, text)


def parse_day(heading, published):
    """'Friday, January 8' -> date, using the article's date to choose the year. Ranges are ignored."""
    m = re.search(r"\b(" + "|".join(MONTHS) + r")\s+(\d{1,2})(?:,\s*(\d{4}))?\s*$", heading)
    if not m or re.search(r"\d\s*[-\u2013]", heading):
        return None
    years = [int(m[3])] if m[3] else [published.year - 1, published.year, published.year + 1]
    options = []
    for year in years:
        try:
            options.append(dt.date(year, MONTHS[m[1]], int(m[2])))
        except ValueError:
            pass
    return min(options, key=lambda d: abs((d - published).days)) if options else None


def articles(xml_text):
    """Yield (title, link, published date, [(date, line), ...]) for each feed item."""
    for item in ET.fromstring(xml_text).iter("item"):
        title = clean(item.findtext("title") or "")
        body = item.findtext("description") or ""
        stamp = re.search(r'datetime="(\d{4}-\d{2}-\d{2})', body)
        if not stamp:
            continue
        published = dt.date.fromisoformat(stamp[1])
        start = body.find("field--name-body")
        day, lines = None, []
        for tag, inner in re.findall(r"<(h2|h3|li)\b[^>]*>(.*?)</\1>", body[start:] if start >= 0 else "", re.S):
            if tag == "li":
                if day:
                    lines.append((day, clean(inner)))
            else:
                day = parse_day(clean(inner), published)
        yield title, (item.findtext("link") or "").strip(), published, lines


def team(name):
    # Late-season listings add rankings and records: "#19 Wiley (Class 1A) - 12-6".
    name = re.sub(r"^#\d+\s*", "", re.sub(r"\s*[(\[].*$", "", name)).strip(" .")
    name = re.sub(r"\s+(High School|HS)$", "", name)
    if re.search(r"campo|vilas|pritchett|south baca", name, re.I):
        return "South Baca"
    return name


def merge_teams(old, new):
    if not old or old == new:
        return new
    return "Girls and boys" if {old, new} == {"Girls", "Boys"} or "Girls and boys" in (old, new) else new


def problems(e):
    """What is wrong with an event, as a list of short messages. Empty means it is fine to publish."""
    out = []
    missing = FIELDS - set(e)
    if missing:
        return ["missing " + ", ".join(sorted(missing))]
    if any(v is not None and not isinstance(v, str) for v in e.values()):
        return ["every value must be text or null"]
    if set(e) - {"link"} - FIELDS:
        out.append("unknown fields")
    try:
        if not re.fullmatch(r"\d{4}-\d\d-\d\d", e["date"] or "") or e["end"] and not re.fullmatch(r"\d{4}-\d\d-\d\d", e["end"]):
            raise ValueError
        start = dt.date.fromisoformat(e["date"])
        if e["end"] and dt.date.fromisoformat(e["end"]) < start:
            out.append("the last day is before the first")
    except ValueError:
        out.append("bad date")
    if e["time"] is not None and not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", e["time"]):
        out.append("bad time")
    if e["type"] not in TYPES:
        out.append("unknown type")
    if e["status"] not in ("Scheduled", "Check first", "Canceled"):
        out.append("unknown status")
    if not (e["title"] or "").strip() or not e["source"] or not e["town"]:
        out.append("title, town and source are required")
    if any(len(v or "") > 500 for v in e.values()):
        out.append("text is too long")
    if e.get("link") and not re.fullmatch(r"https?://\S+", e["link"]):
        out.append("bad link")
    if e["county"] not in COUNTY_TOWNS:
        out.append("not one of the seven counties")
    elif e["area"] != area_of(e["county"]) or (county_of(e["town"]) or e["county"]) != e["county"]:
        out.append("town, county and area do not agree")
    return out


class Book:
    def __init__(self, events, today, removed=()):
        self.events = events
        self.removed = list(removed)
        self.today = today.isoformat()
        self.added = self.changed = 0

    def find(self, event):
        # An exact name wins over a loose match.
        return min((e for e in self.events if same_event(e, event)),
                   key=lambda e: e["title"] != event["title"], default=None)

    def put(self, new, earliest=False):
        """Add an event, or fill in the one already listed. Never adds a duplicate or a removed event."""
        county = county_of(new["town"])
        new = {"date": None, "end": None, "time": None, "title": None, "sport": None, "teams": None, "town": None,
               "county": county, "area": area_of(county), "type": None, "status": "Scheduled", "note": "", "source": SOURCE, **new}
        e = self.find(new)
        if e is None:
            if new["date"] >= self.today and not is_removed(new, self.removed):
                self.events.append(new)
                self.added += 1
            return
        before = json.dumps(e, sort_keys=True)
        if new["teams"] and not is_removed(new, self.removed):
            e["teams"] = merge_teams(e.get("teams"), new["teams"])
        if new["time"] and (not e.get("time") or earliest and new["time"] < e["time"]):
            e["time"] = new["time"]
        if new.get("link") and not e.get("link"):
            e["link"] = new["link"]
        self.changed += before != json.dumps(e, sort_keys=True)


def add_game(book, day, sport, away, home, teams, link, time=None):
    if home not in SCHOOLS or away == home:
        return
    title = f"{away} at {home}"
    book.put({"date": day.isoformat(), "title": title, "sport": sport, "town": SCHOOLS[home], "type": "School sports",
              "teams": teams, "link": link, "time": time})


def add_wrestling(book, day, text, link, time):
    m = re.search(r"(?:@|\bat\b)\s*([A-Z][A-Za-z ]+?)(?:,.*)?$", text)
    town = m and m[1].strip()
    if town not in TOWNS:
        return
    teams = "Girls" if re.search(r"girls", text, re.I) else "Boys" if re.search(r"boys", text, re.I) else None
    title = f"Meet in {town}"
    book.put({"date": day.isoformat(), "title": title, "sport": "Wrestling", "town": town, "type": "School sports",
              "teams": teams, "link": link, "time": time}, earliest=True)


def read_sports(book, xml_text):
    for title, link, _, lines in articles(xml_text):
        low = title.lower()
        sport = next((s for s in SPORT_NAMES if s in low), None)
        if not sport or "schedule" not in low:
            continue
        teams = "Girls" if "girls" in low else "Boys" if "boys" in low else None
        for day, line in lines:
            time, text = parse_time(line)
            if sport == "wrestling":
                add_wrestling(book, day, text, link, time)
                continue
            m = re.match(r"^(.+?)\s+@\s+(.+)$", text)
            if m:
                add_game(book, day, sport.capitalize(), team(m[1]), team(m[2]), teams, link, time)


def read_events(book, xml_text):
    for title, link, _, lines in articles(xml_text):
        if "events calendar" not in title.lower():
            continue
        for day, line in lines:
            time, text = parse_time(line)
            if SKIP_COMMUNITY.search(text):
                continue
            tail = text.rsplit(",", 1)[-1].strip()
            town = tail if tail in TOWNS else None
            name = text.rsplit(",", 1)[0].strip() if town else text
            if not town:
                town = next((t for t in sorted(TOWNS, key=len, reverse=True)
                             if re.search(rf"\b{re.escape(t)}\b(?! County)", text)), None)
            if town and name:
                book.put({"date": day.isoformat(), "title": name, "town": town, "type": "Community",
                          "link": link, "time": time})


def read_schools(book, xml_text):
    for title, link, _, lines in articles(xml_text):
        m = re.match(r"^(.+?) School Calendar", title)
        school = m and m[1]
        if school not in SCHOOLS:
            continue
        for day, line in lines:
            time, text = parse_time(line)
            if SKIP_SCHOOL.search(text):
                continue
            if re.search(r"wrestling", text, re.I):
                add_wrestling(book, day, text, link, time)
            elif re.search(r"basketball|bball|hsbb", text, re.I):
                # Only used to fill in a start time for a home game already listed.
                if time and not re.search(r"@|\bat\b(?! (cw|home))", text, re.I):
                    for e in book.events:
                        if (e["date"] == day.isoformat() and e.get("sport") == "Basketball"
                                and e["title"].endswith(f" at {school}") and not e.get("time")):
                            e["time"] = time
                            book.changed += 1
            elif SCHOOL_EVENT.search(text) and not re.search(r"@", text):
                kind = "Graduation" if re.search(r"graduation|commencement", text, re.I) else "School event"
                name = text if school.lower() in text.lower() else f"{school} School: {text}"
                book.put({"date": day.isoformat(), "title": name, "town": SCHOOLS[school], "type": kind,
                          "link": link, "time": time})


READERS = {"sports": read_sports, "events": read_events, "schools": read_schools}


def fetch(url):
    request = urllib.request.Request(url, headers={
        "User-Agent": "SECOCommunityEvents/1.0 (+https://github.com/milepostdev/SE-CO-COMMUNITY-EVENTS)"})
    with urllib.request.urlopen(request, timeout=45) as reply:
        return reply.read().decode("utf-8", "replace")


def sort_key(e):
    return e["date"], e.get("time") or "99", e["town"], e["title"]


def save(path, name, rows):
    path.write_text('{"%s": [\n' % name + ",\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n]}\n")


def run(get=fetch, events_path=EVENTS, status_path=STATUS, now=None, removed_path=REMOVED):
    now = now or dt.datetime.now(TZ)
    book = Book(json.loads(events_path.read_text())["events"], now.date(), json.loads(removed_path.read_text())["removed"])
    report = {}
    for name, reader in READERS.items():
        snapshot = json.dumps(book.events)
        try:
            text = get(FEEDS[name])
            reader(book, text)
            report[name] = "ok"
        except Exception as error:  # one bad feed must not stop the others
            book.events = json.loads(snapshot)
            report[name] = f"failed: {type(error).__name__}"
            print(f"{name}: {error}", file=sys.stderr)
    worked = [n for n, r in report.items() if r == "ok"]
    old = json.loads(status_path.read_text()) if status_path.exists() else {}
    status = {"lastTried": now.isoformat(timespec="minutes"),
              "lastUpdated": now.isoformat(timespec="minutes") if worked else old.get("lastUpdated"),
              "feeds": report, "added": book.added, "changed": book.changed}
    if worked:
        book.events.sort(key=sort_key)
        save(events_path, "events", book.events)
    status_path.write_text(json.dumps(status, indent=1) + "\n")
    print(status)
    return bool(worked)


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
