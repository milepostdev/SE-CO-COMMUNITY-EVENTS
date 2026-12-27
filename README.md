# Southeast Colorado community events

A public calendar of community and school events in seven counties.

- West: Otero, Crowley, Bent
- East: Cheyenne, Kiowa, Prowers, Baca

## How it updates

Every morning, with two backup runs later in the day, `scripts/update_events.py` reads three public feeds from the
[Kiowa County Press](https://kiowacountypress.net) (community events, school sports schedules and
school calendars). It adds new events and fills in missing start times. It never deletes anything.
If a feed is down, the site keeps what it already has.

Concerts, fairs, auctions, hunting seasons and cancellations are not in those feeds. They are reviewed
once a week and edited in the data files.

The tests in `tests/test_data.py` check the data files on every publish. If an entry is broken, the
update stops and the site stays as it was.

## Add or remove an event

Use `add.html` on the site. It has two tabs, Add and Remove. Anyone with the page can make changes, up to 60 a day.
There is no sign-in or approval step, and changes show up right away.

- The page saves each change with a small Google script, `relay/Code.gs`. Setup steps are at the top of that file.
- The calendar reads those changes when it loads and adds them to `data/events.json` on the spot (`shared.js`).
- Each time the workflow runs, it checks new changes and copies them into the data files. `data/synced.json` holds
  the number of the last change copied, so none is used twice.
- If the script is down, the calendar still loads with everything copied so far.

Until `config.js` has the script's address, only the site owner can make changes: the page opens a filled-in GitHub
issue, and issues from any other account are ignored.

To undo a bad change, add or remove the event again, or revert its Update events commit.

From a computer, `python scripts/apply_request.py` does the same. Do not delete lines from
`data/events.json` by hand, because the daily refresh could add them back. To correct a detail, edit its
line there: `date` is `YYYY-MM-DD`, `time` is 24-hour or `null`, `status` is `Scheduled`, `Check first` or `Canceled`.

### Removed events and duplicates

`data/removed.json` lists removed events. The refresh never adds them back, even if they are worded
differently. If someone adds one again on purpose, it comes off that list.

`scripts/matching.py` decides when two listings are the same event: Eads @ Swink and Swink vs. Eads, or
4th of July Fireworks and Fourth of July Firework Show. Every route uses it, and the tests stop an update that
has the same event twice. `shared.js` has a copy of the rules for the form, and a test checks that both agree.

## Other data files

`data/seasons.json` holds hunting seasons. The site turns each one into an opening day and a last day.
Check these against Colorado Parks and Wildlife each year.

`data/annual.json` holds yearly events that do not have a date yet.

## Run it locally

    python -m unittest discover tests
    python scripts/update_events.py
    python -m http.server
