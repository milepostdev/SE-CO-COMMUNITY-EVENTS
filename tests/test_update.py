"""Checks for the updater, using small made-up feeds. Run: python -m unittest discover tests"""
import datetime as dt
import html
import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
import matching
import update_events as u


def feed(*items):
    out = "".join(
        f"<item><title>{html.escape(t)}</title><link>https://example.org/x</link><description>"
        + html.escape(f'<time datetime="{d}T05:00:00-07:00"></time><div class="field--name-body">{b}</div>')
        + "</description></item>" for t, d, b in items)
    return f"<rss><channel>{out}</channel></rss>"


SPORTS = feed(
    ("Southeast Colorado high school girls basketball schedule - January 4-9, 2027", "2027-01-02",
     "<h2>Class 1A</h2><h3>Friday, January 8</h3><ul><li>Eads @ Swink</li><li>Swink @ Limon</li></ul>"),
    ("Southeast Colorado high school boys basketball schedule - January 4-9, 2027", "2027-01-02",
     "<h2>Class 1A</h2><h3>Friday, January 8</h3><ul><li>Eads @ Swink</li>"
     "<li>Walsh (1A) @ South Baca [Campo/Vilas/Pritchett]</li></ul>"),
    ("Southeast Colorado high school wrestling schedule - January 4-9, 2027", "2027-01-02",
     "<h2>Friday, January 8</h2><ul><li>9 a.m. \u2014 Eads High School Girls Wrestling at Lamar</li>"
     "<li>McClave High School Girls Wrestling at Goodland, Ks</li></ul>"))
COMMUNITY = feed(("Southeast Colorado Events Calendar", "2026-12-25",
    "<h2>Friday, January 1</h2><ul><li>Cheyenne County Offices Closed</li></ul><h2>Sunday, January 3</h2>"
    "<ul><li>6:00 p.m. - Eads Community Bingo, Eads</li><li>7:00 p.m. - Lamar City Council Meeting, Lamar</li></ul>"))
SCHOOLS = feed(("Swink School Calendar January 4-10", "2027-01-01",
    "<h2>January 4-6</h2><ul><li>Concert</li></ul><h2>Friday, January 8</h2><ul>"
    "<li>4:00 p.m. High School Basketball vs Eads</li><li>6:30 p.m. Winter Concert</li>"
    "<li>5:00 p.m. Junior High Concert Practice</li></ul>"))


class Updater(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.events = pathlib.Path(folder.name, "events.json")
        self.status = pathlib.Path(folder.name, "status.json")
        self.removed = self.status.with_name("removed.json")
        self.removed.write_text('{"removed": []}')
        self.events.write_text('{"events": []}')

    def go(self, feeds):
        def get(url):
            value = feeds[{v: k for k, v in u.FEEDS.items()}[url]]
            if isinstance(value, Exception):
                raise value
            return value
        ok = u.run(get, self.events, self.status, dt.datetime(2027, 1, 1, 6, tzinfo=u.TZ), self.removed)
        return ok, json.loads(self.events.read_text())["events"]

    def test_all_feeds(self):
        feeds = {"sports": SPORTS, "events": COMMUNITY, "schools": SCHOOLS}
        ok, events = self.go(feeds)
        self.assertTrue(ok)
        by = {e["title"]: e for e in events}
        self.assertEqual(set(by), {"Eads at Swink", "Walsh at South Baca", "Meet in Lamar",
                                   "Eads Community Bingo", "Swink School: Winter Concert"})
        self.assertEqual(by["Eads at Swink"]["teams"], "Girls and boys")
        self.assertEqual(by["Eads at Swink"]["time"], "16:00")
        self.assertEqual(by["Eads at Swink"]["area"], "West")
        self.assertEqual(by["Walsh at South Baca"]["county"], "Baca")
        self.assertEqual(by["Meet in Lamar"]["time"], "09:00")
        self.assertEqual(by["Eads Community Bingo"]["date"], "2027-01-03")
        self.assertEqual(self.go(feeds)[1], events, "a second run must change nothing")

    def test_names(self):
        self.assertEqual(u.team("#19 Wiley (Class 1A) \u2013 12-6"), "Wiley")
        self.assertEqual(u.team("Elkhart (1A I)"), "Elkhart")
        self.assertEqual(matching.same_name("Bingo Springfield Lion\u2019s Club"), matching.same_name("Bingo Springfield Lions Club"))

    def test_bad_feed_keeps_the_rest(self):
        ok, events = self.go({"sports": OSError("down"), "events": COMMUNITY, "schools": "not xml"})
        self.assertTrue(ok)
        self.assertEqual(len(events), 1)

    def test_all_feeds_down_changes_nothing(self):
        before = self.events.read_text()
        ok, _ = self.go(dict.fromkeys(u.FEEDS, OSError("down")))
        self.assertFalse(ok)
        self.assertEqual(self.events.read_text(), before)


if __name__ == "__main__":
    unittest.main()
