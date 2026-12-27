"""Checks for duplicate matching, removals and requests. Run: python -m unittest discover tests"""
import datetime as dt
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
import apply_request as a
import matching as m
import update_events as u


def ev(title, town="Lamar", date="2027-03-05", **more):
    county = u.county_of(town)
    return {"date": date, "end": None, "time": None, "title": title, "sport": None, "teams": None, "town": town, "county": county,
            "area": u.area_of(county), "type": "Community", "status": "Scheduled", "note": "", "source": "Test", **more}


def game(title, town="Swink", **more):
    return ev(title, town, sport="Basketball", type="School sports", **more)


class Matching(unittest.TestCase):
    def same(self, *pairs):
        for x, y in pairs:
            with self.subTest(x=x["title"], y=y["title"]):
                self.assertTrue(m.same_event(x, y) and m.same_event(y, x))

    def different(self, *pairs):
        for x, y in pairs:
            with self.subTest(x=x["title"], y=y["title"]):
                self.assertFalse(m.same_event(x, y) or m.same_event(y, x))

    def test_same_event_worded_differently(self):
        self.same(
            (game("Eads at Swink"), game("EADS vs. Swink Lions")), (game("Eads at Swink"), game("Boys basketball: Swink High School v Eads HS")),
            (game("Walsh at South Baca", "Vilas"), game("Walsh @ Campo/Vilas/Pritchett", "Campo, Vilas or Pritchett")),
            (ev("4th of July Fireworks"), ev("Lamar Fourth of July Firework Show", time="21:00")),
            (ev("Graduation: Lamar High School"), ev("Lamar HS Commencement Ceremony")),
            (ev("Lamar Tarantula Fest"), ev("The 5th Annual Tarantula Festival 2027")),
            (ev("Bingo Lion\u2019s Club"), ev("Lions Club Bingo")), (ev("Spring Craft & Gift Fair"), ev("spring craft and gift fair")),
            (ev("Fall calf and yearling sale"), ev("Calf and Yearling Sale")), (ev("Concert: Nu Blu"), ev("Nu Blu, country and bluegrass concert")),
            (ev("Bingo", time="19:00"), ev("Eagles Bingo", time="19:00")), (ev("Snow Goose Festival", end="2027-03-07"), ev("Snow Goose Fest", date="2027-03-06")))

    def test_different_events(self):
        self.different(
            (game("Eads at Swink"), game("Holly at Swink")), (game("Eads at Swink"), game("Eads at Swink", date="2027-03-06")),
            (game("Eads at Swink"), {**game("Eads at Swink"), "sport": "Volleyball"}),
            (ev("Lamar Eagles Bingo"), ev("Lamar Elks Bingo")), (ev("Lamar Eagles Bingo", time="19:00"), ev("Lamar Elks Bingo", time="19:00")),
            (ev("Veterans Coffee Talk", "La Junta"), ev("Veterans Coffee Talk", "Las Animas")),
            (ev("Lamar Days Parade"), ev("Lamar Days Rod Run and Car Show")), (ev("County Fair"), ev("County Fair Parade")),
            (ev("Spring Band Concert"), ev("Spring Choir Concert")), (ev("Lamar High School Graduation"), ev("Lamar Community College Graduation")),
            (game("Lamar at La Junta", "La Junta"), game("Lamar Community College at Otero College", "La Junta")))

    def test_feed_never_repeats_or_restores(self):
        book = u.Book([ev("Lions Club Bingo")], dt.date(2027, 1, 1), [{**game("Eads at Swink", teams="Boys"), "every": False},
                                                                      {**ev("Eagles Bingo"), "every": True}])
        for e in (ev("Bingo Lion's Club"), ev("Eagles Bingo", date="2027-04-02"), game("Swink vs Eads", teams="Boys")):
            book.put(e)
        self.assertEqual(book.added, 0)
        book.put(game("Eads at Swink", teams="Girls"))
        self.assertEqual(book.added, 1, "the girls game was not removed")
        book.put(game("Eads at Swink", teams="Boys"))
        self.assertEqual(book.events[-1]["teams"], "Girls")


@unittest.skipUnless(shutil.which("node"), "needs Node.js")
class Browser(unittest.TestCase):
    """shared.js must give the same answers as the Python code."""

    def js(self, code, value):
        text = "const FORM_URL='';" + (u.ROOT / "shared.js").read_text() + f";const x={json.dumps(value)};console.log(JSON.stringify({code}))"
        return json.loads(subprocess.run(["node", "-e", text], capture_output=True, text=True, check=True).stdout)

    def test_same_answers(self):
        titles = ["4th of July Fireworks", "Lamar Fourth of July Firework Show", "Graduation: Lamar High School", "Lamar HS Commencement Ceremony", "Bingo",
                  "Lamar Eagles Bingo", "Lamar Elks Bingo", "Spring Craft & Gift Fair", "spring craft and gift fiar", "County Fair", "County Fair Parade", "Constructor Show"]
        events = [ev(t, time=c) for t in titles for c in (None, "19:00")] + [game(t, w) for w in ("Swink", "Eads") for t in
                 ("Eads at Swink", "Swink vs. Eads HS", "Lamar CC at Otero College", "Walsh @ Campo/Vilas/Pritchett", "South Baca v Walsh Eagles (4-1)", "Holly at Swink")]
        events += [e for e in json.loads(u.EVENTS.read_text())["events"]][::4]
        want = [[m.same_event(x, y) for y in events] for x in events]
        self.assertEqual(self.js("x.map(a => x.map(b => Same(a, b)))", events), want)

    def test_same_checks_and_changes(self):
        good = ev("New thing", date="2099-03-05")
        bad = [{**good, **b} for b in ({}, {"date": "March 5"}, {"county": "Kit Carson"}, {"time": "7pm"}, {"link": "javascript:alert(1)"}, {"type": 5}, {"end": "2099-03-01"},
                                       {"title": " "}, {"area": "East", "county": "Otero"}, {"town": "Eads"}, {"note": None})]
        self.assertEqual(self.js("x.map(okEvent)", bad), [not u.problems(e) and e["note"] is not None for e in bad])
        gone = {k: good[k] for k in ("date", "title", "town", "sport")}
        changes = [{"id": 1, "action": "remove", "event": gone}, {"id": 3, "action": "remove", "event": gone}, {"id": 2, "action": "add", "event": good},
                   {"id": 4, "action": "add", "event": ev("The New Thing", date="2099-03-05")}, {"id": 5, "action": "add", "event": good}, {"id": 6, "action": "add", "event": bad[1]}]
        for last, titles in ((0, ["The New Thing"]), (3, ["The New Thing"]), (4, ["New thing"]), (5, [])):
            self.assertEqual(self.js(f"applyChanges([], x, {last}).map(e => e.title)", changes), titles)


class Requests(unittest.TestCase):
    def setUp(self):
        self.dir = pathlib.Path(tempfile.mkdtemp())
        u.save(self.dir / "events.json", "events", [ev("Bingo"), ev("Bingo", date="2027-03-12"), ev("Craft Fair")])
        u.save(self.dir / "removed.json", "removed", [])
        self.data = a.Data(self.dir, dt.date(2027, 1, 1))

    def issue(self, title, want, who="Owner"):
        return a.handle(self.data, {"title": title, "body": f"Text\n\n```json\n{json.dumps(want)}\n```", "author": {"login": who}}, "owner")

    def test_remove_then_add(self):
        self.assertIn("Removed", self.issue("Remove event: Craft Fair", {"date": "2027-03-05", "title": "Craft Fair", "town": "Lamar"}))
        self.assertIn("was removed", self.data.add(ev("Craft Fair"))[1])
        self.assertIn("Added", self.issue("Add event: Craft Fair", ev("Craft Fair")))
        self.assertEqual(self.data.removed, [])
        self.assertIn("already on the calendar", self.issue("Add event", ev("The Lamar Craft Fair")))
        self.data.save()
        self.assertEqual(len(a.Data(self.dir).events), 3)

    def test_remove_every_date(self):
        self.assertIn("2 dates", self.issue("Remove event", {"date": "2027-03-05", "title": "Bingo", "town": "Lamar", "every": True}))
        self.assertIn("was removed", self.data.add(ev("Bingo", date="2027-05-07"))[1])

    def test_form_changes_are_copied_once(self):
        changes = [{"id": 30, "action": "add", "event": ev("Craft Fair")}, {"id": 10, "action": "remove", "event": {"date": "2027-03-05", "title": "Craft Fair", "town": "Lamar"}},
                   {"id": 40, "action": "add", "event": ev("Lamar craft fair")}, {"id": 41, "action": "wipe", "event": {}}, {"id": 42, "action": "add", "event": "x"},
                   {"id": 50, "action": "remove", "event": {"date": "2027-03-12", "title": "Bingo", "town": "Lamar"}}]
        get = lambda url: json.dumps({"changes": changes}).encode()
        for _ in range(2):
            a.pull(self.data, get, "https://example.org")
            self.assertEqual([(e["title"], e["date"]) for e in self.data.events], [("Bingo", "2027-03-05"), ("Craft Fair", "2027-03-05")])
            self.assertEqual((self.data.synced, len(self.data.removed)), (50, 1))
        a.pull(self.data, lambda url: b"<html>down</html>", "https://example.org")
        self.assertEqual(len(self.data.events), 2)

    def test_refuses(self):
        self.assertIsNone(self.issue("Remove event", {"title": "Craft Fair"}, who="stranger"))
        self.assertIsNone(self.issue("Question about the site", {}))
        self.assertIn("could not be read", a.handle(self.data, {"title": "Add event", "body": "hi", "author": {"login": "owner"}}, "owner"))
        for bad in ({"date": "March 5"}, {"county": "Kit Carson"}, {"time": "7pm"}, {"link": "javascript:alert(1)"}, {"type": 5}, {"date": "2020-01-01"}):
            with self.subTest(bad):
                self.assertIn("Not added", self.issue("Add event", {**ev("New thing"), **bad}))
        self.assertEqual(len(self.data.events), 3)


if __name__ == "__main__":
    unittest.main()
