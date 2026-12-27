"""Checks the published data files, so a bad hand edit stops the site update. Run: python -m unittest discover tests"""
import datetime as dt
import json
import pathlib
import re
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import update_events as u

# Keep in step with KINDS in app.js. A type missing there shows only under Everything.
TYPES = {"School sports", "College sports", "Community", "Concert", "School event", "Graduation", "Festival",
         "Fair or rodeo", "Racing", "Holiday", "Auction", "Outdoors"}


def load(name):
    return json.loads((ROOT / "data" / f"{name}.json").read_text())


class Data(unittest.TestCase):
    def place(self, e):
        self.assertIn(e["county"], u.COUNTY_TOWNS)
        self.assertEqual(e["area"], u.area_of(e["county"]))
        self.assertEqual(u.TOWNS.get(e["town"], e["county"]), e["county"])

    def test_events(self):
        seen = set()
        for e in load("events")["events"]:
            with self.subTest(date=e["date"], title=e["title"]):
                start = dt.date.fromisoformat(e["date"])
                if e["end"]:
                    self.assertGreaterEqual(dt.date.fromisoformat(e["end"]), start)
                if e["time"] is not None:
                    self.assertRegex(e["time"], r"^([01]\d|2[0-3]):[0-5]\d$")
                self.assertIn(e["type"], TYPES)
                self.assertIn(e["status"], {"Scheduled", "Check first", "Canceled"})
                self.assertTrue(e["title"] and e["source"])
                self.assertTrue(re.match(r"https?://", e.get("link") or "https://"))
                self.place(e)
                key = (e["date"], e["title"], e["town"], e["sport"])
                self.assertNotIn(key, seen)
                seen.add(key)

    def test_annual(self):
        for e in load("annual")["events"]:
            with self.subTest(title=e["title"]):
                self.place(e)

    def test_seasons(self):
        for s in load("seasons")["seasons"]:
            with self.subTest(name=s["name"]):
                opens = dt.date.fromisoformat(s["opens"])
                if s["closes"]:
                    self.assertGreaterEqual(dt.date.fromisoformat(s["closes"]), opens)


if __name__ == "__main__":
    unittest.main()
