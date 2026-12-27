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

Use `add.html` on the site. It has two tabs, Add and Remove. Changes go straight to the calendar in about two
minutes, with no approval step.

The page sends each change to a small relay, `relay/Code.gs`, because a public page cannot safely hold a key to
this repository. The relay starts the workflow, which checks the event and saves it.
Setup steps are at the top of that file. Until `config.js` has the relay's address, only the site owner can make
changes: the page opens a filled-in GitHub issue, and issues from any other account are ignored.

Anyone who has the page can add or remove events, up to 60 changes a day. To undo a bad change, revert its
Update events commit.

From a computer, `python scripts/apply_request.py` does the same. Do not delete lines from
`data/events.json` by hand, because the daily refresh could add them back. To correct a detail, edit its
line there: `date` is `YYYY-MM-DD`, `time` is 24-hour or `null`, `status` is `Scheduled`, `Check first` or `Canceled`.

### Removed events and duplicates

`data/removed.json` lists removed events. The refresh never adds them back, even if they are worded
differently. If the owner adds one again on purpose, it comes off that list.

`scripts/matching.py` decides when two listings are the same event: Eads @ Swink and Swink vs. Eads, or
4th of July Fireworks and Fourth of July Firework Show. Every route uses it, and the tests stop an update that
has the same event twice.

## Other data files

`data/seasons.json` holds hunting seasons. The site turns each one into an opening day and a last day.
Check these against Colorado Parks and Wildlife each year.

`data/annual.json` holds yearly events that do not have a date yet.

## Run it locally

    python -m unittest discover tests
    python scripts/update_events.py
    python -m http.server
