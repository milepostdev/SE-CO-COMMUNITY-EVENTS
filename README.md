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

Use `add.html` on the site. It has two tabs, Add and Remove.

- **Anyone** can press Send. The request goes by email through [Web3Forms](https://web3forms.com) with a link
  to approve it. Nothing changes on the calendar until it is approved. Sending is off, and the button on the
  home page is hidden, until `config.js` has an access key.
- **The site owner** can press the Site owner button, or the link in the email. It opens a filled-in GitHub
  issue. Submitting it changes the calendar and closes the issue. Issues from any other account are ignored.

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
