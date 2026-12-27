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
from matching import is_removed, same_event


def load(name):
    return json.loads((ROOT / "data" / f"{name}.json").read_text())


class Data(unittest.TestCase):
    def place(self, e):
        self.assertIn(e["county"], u.COUNTY_TOWNS)
        self.assertEqual(e["area"], u.area_of(e["county"]))
        self.assertEqual(u.TOWNS.get(e["town"], e["county"]), e["county"])

    def test_events(self):
        events, removed = load("events")["events"], load("removed")["removed"]
        for i, e in enumerate(events):
            with self.subTest(date=e.get("date"), title=e.get("title")):
                self.assertEqual(u.problems(e), [])
                twins = [x["title"] for x in events[i + 1:] if same_event(e, x)]
                self.assertEqual(twins, [], "listed twice")
                self.assertIsNone(is_removed(e, removed), "this event was removed, see data/removed.json")

    def test_annual(self):
        for e in load("annual")["events"]:
            with self.subTest(title=e["title"]):
                self.place(e)

    def test_form_towns_and_types(self):
        js = (ROOT / "shared.js").read_text()
        self.assertEqual(json.loads(re.search(r"const TOWNS = (\{.*?\n\});", js, re.S)[1]), u.COUNTY_TOWNS)
        self.assertEqual(set(json.loads(re.search(r"const TYPES = (\[.*?\]);", js)[1])), u.TYPES)
        js = (ROOT / "add.js").read_text()
        kinds = json.loads(re.search(r"const KINDS = (\[.*?\]\]);", js, re.S)[1])
        self.assertLessEqual({k[1] for k in kinds}, u.TYPES)

    def test_seasons(self):
        for s in load("seasons")["seasons"]:
            with self.subTest(name=s["name"]):
                opens = dt.date.fromisoformat(s["opens"])
                if s["closes"]:
                    self.assertGreaterEqual(dt.date.fromisoformat(s["closes"]), opens)


if __name__ == "__main__":
    unittest.main()
