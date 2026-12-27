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

## Add or fix an event by hand

Edit `data/events.json`. Each event is one line. To add one, copy a line and change it:

- `date` and `end` are `YYYY-MM-DD`. Use `null` for `end` on one-day events.
- `time` is 24-hour, such as `"18:30"`, or `null` if it is not posted.
- `status` is `Scheduled`, `Check first` or `Canceled`.
- Every line except the last needs a comma at the end.

`data/seasons.json` holds hunting seasons. The site turns each one into an opening day and a last day.
Check these against Colorado Parks and Wildlife each year.

`data/annual.json` holds yearly events that do not have a date yet.

## Run it locally

    python -m unittest discover tests
    python scripts/update_events.py
    python -m http.server
