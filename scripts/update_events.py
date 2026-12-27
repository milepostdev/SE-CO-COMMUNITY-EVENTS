#!/usr/bin/env python3
"""Refresh data/events.json from the Kiowa County Press public feeds.

Rules: add new events, fill in missing details, never delete anything.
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

ROOT = pathlib.Path(__file__).resolve().parent.parent
EVENTS = ROOT / "data" / "events.json"
STATUS = ROOT / "data" / "status.json"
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


def same_name(text):
    """Loose form of a name, so Lion's Club and Lions Club count as one event."""
    words = re.sub(r"['\u2019]", "", text.lower())
    return " ".join(w.rstrip("s") for w in re.findall(r"[a-z0-9]+", words))


class Book:
    def __init__(self, events, today):
        self.events = events
        self.today = today.isoformat()
        self.added = self.changed = 0

    def find(self, **want):
        for e in self.events:
            if all(same_name(e["title"]) == same_name(v) if k == "title" else e.get(k) == v
                   for k, v in want.items()):
                return e
        return None

    def put(self, match, new):
        e = self.find(**match)
        if e is None:
            if match["date"] < self.today:
                return None
            new = {k: v for k, v in new.items() if k != "earliest"}
            county = county_of(new["town"])
            e = {"date": match["date"], "end": None, "time": None, "teams": None, "status": "Scheduled",
                 "note": "", "source": SOURCE, "county": county, "area": area_of(county), **new}
            self.events.append(e)
            self.added += 1
            return e
        before = json.dumps(e, sort_keys=True)
        if new.get("teams"):
            e["teams"] = merge_teams(e.get("teams"), new["teams"])
        if new.get("time") and (not e.get("time") or new.get("earliest") and new["time"] < e["time"]):
            e["time"] = new["time"]
        if new.get("link") and not e.get("link"):
            e["link"] = new["link"]
        self.changed += before != json.dumps(e, sort_keys=True)
        return e


def add_game(book, day, sport, away, home, teams, link, time=None):
    if home not in SCHOOLS or away == home:
        return
    title = f"{away} at {home}"
    book.put({"date": day.isoformat(), "title": title, "sport": sport},
             {"title": title, "sport": sport, "town": SCHOOLS[home], "type": "School sports",
              "teams": teams, "link": link, "time": time})


def add_wrestling(book, day, text, link, time):
    m = re.search(r"(?:@|\bat\b)\s*([A-Z][A-Za-z ]+?)(?:,.*)?$", text)
    town = m and m[1].strip()
    if town not in TOWNS:
        return
    teams = "Girls" if re.search(r"girls", text, re.I) else "Boys" if re.search(r"boys", text, re.I) else None
    title = f"Meet in {town}"
    new = {"title": title, "sport": "Wrestling", "town": town, "type": "School sports",
           "teams": teams, "link": link, "time": time}
    book.put({"date": day.isoformat(), "title": title, "sport": "Wrestling"}, {**new, "earliest": True})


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
                book.put({"date": day.isoformat(), "title": name, "town": town},
                         {"title": name, "sport": None, "town": town, "type": "Community",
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
                book.put({"date": day.isoformat(), "title": name},
                         {"title": name, "sport": None, "town": SCHOOLS[school], "type": kind,
                          "link": link, "time": time})


READERS = {"sports": read_sports, "events": read_events, "schools": read_schools}


def fetch(url):
    request = urllib.request.Request(url, headers={
        "User-Agent": "SECOCommunityEvents/1.0 (+https://github.com/milepostdev/SE-CO-COMMUNITY-EVENTS)"})
    with urllib.request.urlopen(request, timeout=45) as reply:
        return reply.read().decode("utf-8", "replace")


def sort_key(e):
    return e["date"], e.get("time") or "99", e["town"], e["title"]


def run(get=fetch, events_path=EVENTS, status_path=STATUS, now=None):
    now = now or dt.datetime.now(TZ)
    book = Book(json.loads(events_path.read_text())["events"], now.date())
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
        rows = ",\n".join(json.dumps(e, ensure_ascii=False) for e in book.events)
        events_path.write_text('{"events": [\n' + rows + "\n]}\n")
    status_path.write_text(json.dumps(status, indent=1) + "\n")
    print(status)
    return bool(worked)


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
