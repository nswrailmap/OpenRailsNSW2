# OpenRailsNSW API Documentation

## Overview

OpenRailsNSW provides live Sydney Trains vehicle positions using Transport for NSW GTFS Realtime data.

## Live Vehicle API

**Endpoint:** `/api/vehicles`

**Method:** `GET`

Returns current train positions and associated timetable information.

### Example response

```json
{
  "message": "Received 199 vehicle positions.",
  "refresh_seconds": 15,
  "status": "live",
  "updated_at": "2026-12-05T00:15:07+00:00",
  "vehicles": []
}
```

The vehicle count and timestamp will change.

### Vehicle information

Vehicle records may include:

| Field | Description |
|---|---|
| id | Unique vehicle identifier |
| label | Vehicle label |
| latitude | Latitude |
| longitude | Longitude |
| bearing | Direction of travel |
| speed | Current speed (metres per second) |
| route_id | Route identifier |
| route_name | Route short name |
| route_long_name | Route long name |
| route_color | Line colour as a six-digit hex value (without `#`) |
| route_text_color | Suggested text colour for the line colour |
| run_number | TfNSW run number taken from the trip identifier, when available |
| destination | Headsign shown for the trip |
| final_destination | Last stop in the trip's timetable |
| origin | First stop in the trip's timetable |
| trip_id | Trip identifier |
| trip_short_name | Public trip short name, when the feed provides one |
| shape_id | GTFS shape identifier used to draw the route |
| block_id | Block identifier |
| vehicle_category_id | Vehicle category |
| vehicle_category_name | Human-readable fleet name, e.g. `8 car Waratah` |
| set_name | Train set name |
| carriages | Number of carriages |
| agency_id | GTFS agency identifier |
| agency_name | Operator name, e.g. `Sydney Trains` |
| start_date | Trip start date |
| current_stop_sequence | Position of the current stop in the trip |
| stop_id | Current or next stop identifier |
| stop_name | Current or next stop name |
| timestamp | Epoch seconds when the position was reported |
| age_seconds | Seconds since the position was reported |

Some fields may be unavailable.

### `GET /api/journey`

Returns the scheduled route for a tracked trip, using GTFS `shapes.txt` when available and
falling back to the trip's stop coordinates.

**Query parameters:** `trip_id` (required) — the `trip_id` from `/api/vehicles`.

```json
{
  "status": "ok",
  "trip_id": "1234",
  "shape_id": "T1_1a",
  "geometry": "shape",
  "route_id": "T1",
  "route_name": "T1",
  "route_long_name": "North Shore & Western Line",
  "route_color": "F99D1C",
  "agency_name": "Sydney Trains",
  "origin": "Central",
  "destination": "Hornsby",
  "headsign": "Hornsby",
  "points": [[-33.883, 151.207], [-33.87, 151.2]]
}
```

`geometry` is `shape` when the line follows the trip's section of `shapes.txt`, or `stops` when
it connects the scheduled stops instead. Route-level shapes can cover branches and the full
line, so the server clips them to the section between the trip's first and last stops and
falls back to stop coordinates when the shape does not pass near both ends. `points` is a
decimated list of `[latitude, longitude]` pairs. Responses are cached for one hour and return
`503` while the timetable is still loading.

## Station API

Station endpoints return `503` with a `message` while the timetable is still loading
(a minute or so after startup) or if `NSW_OPEN_DATA_API_KEY` is not set.

### `GET /api/stations`

Every station that trains call at: `id`, `name`, `latitude`, `longitude` and `lines` (short line names).

### `GET /api/stations/<station_id>`

Optional query parameter: `limit` (1-60, default 20) caps the number of upcoming trains.

| Field | Description |
|---|---|
| station | `id`, `name`, `latitude`, `longitude`, `accessible` (true, false or null) and `platforms` (`stop_id`, `label`, `accessible`) |
| lines | Lines that stop here: `short_name`, `long_name`, `color`, `text_color` |
| arrivals | Upcoming trains, soonest first (see below) |
| passing | Rare and non-revenue trains (XPT, Xplorer, empty trains, engineering vehicles) that run through without stopping (see below) |
| alerts | Current and upcoming alerts (see below) |
| realtime | `server_time`, `arrivals_updated_at`, `alerts_updated_at`, and `arrivals_error` / `alerts_error` if a feed is failing |

Each **arrival** has: `trip_id`, `vehicle_id`, `route_id`, `route_name`, `route_long_name`, `route_color`,
`route_text_color`, `destination`, `platform`, `time` (epoch seconds), `due_seconds`,
`delay_seconds` (null if unknown), `scheduled_time`, `vehicle_category_id`, `category_name`
(official fleet name, e.g. `8 car Waratah`), `set_name`, `carriages`, `service_type`, `cancelled`
and `terminates`.

Each **passing** entry uses the same fields as an arrival, plus `passing` (`true`), `origin`,
`terminus` and `calling_points`. The realtime feed omits stops a train only passes, so these are
reconstructed from the static timetable and the trip's live delay. `calling_points` is the
ordered route: `station_id`, `name`, `platform` and `time` (epoch seconds).

Each **alert** has: `id`, `header`, `description`, `url`, `cause`, `effect`, `active`, `starts_at`,
`ends_at` and `scope`:

- `station` - the alert names this station or one of its platforms
- `mentioned` - the alert text names the station but has no stop id
- `line` - the alert applies to a line that stops here

## Statistics API

### `GET /api/stats`

Public, privacy-friendly visit totals. The counter stores a salted SHA-256 hash of the
request IP address and user agent; raw addresses are never stored.

| Field | Description |
|---|---|
| version | Current app version, e.g. `0.7.0-alpha` |
| views | Total page views |
| visitors | Unique visitors across all time |
| today_views | Page views today (Sydney time) |
| today_visitors | Unique visitors today (Sydney time) |
| tracking_since | ISO timestamp of the first recorded visit |
| day | Current Sydney date |

### `GET /api/stats/badge`

Returns [shields.io endpoint](https://shields.io/badges/endpoint-badge) JSON for the
visitor counter. Optional query parameter `metric`:

- `visitors` (default) — unique website visitors
- `views` — total page views
- `today` — unique visitors today

This is what the visitors badge in the README uses.

## Heritage events API

Published events power the scrolling banner and the blurred event popup on the map.
Admin endpoints require an `X-Admin-Token` header matching `EVENTS_ADMIN_TOKEN` on the
server. They return `503` when no token is configured and `401` when the token is wrong.
These endpoints are used by the Telegram bot; the website does not expose admin controls or
store the admin token. Requests that arrive through the public Funnel (or any non-loopback
interface) are refused with `403`, so moderation only works from the server itself.

### `GET /api/events`

Public list of published, non-expired events. Returns up to 10 items.

```json
{
  "count": 1,
  "server_time": 1796540400,
  "events": [
    {
      "id": 1,
      "title": "Celebrate a century beneath the city at Underground 100",
      "banner": "Underground 100: V sets return for St James centenary events this December",
      "summary": "St James Station marks 100 years of underground rail with heritage trains and displays this December.",
      "url": "https://www.transport.nsw.gov.au/news-and-events/media-releases/…",
      "category": "heritage",
      "source": "transport.nsw.gov.au",
      "image_url": "https://…",
      "location": "St James Station",
      "date_text": "December 2026",
      "published_at": 1796530000,
      "starts_at": null,
      "ends_at": null
    }
  ]
}
```

### `GET /api/events/admin`

Returns drafts, published and archived events (up to 100), including `status` and `ai`.

### `POST /api/events/draft`

Body: `{"url": "https://…"}`. Fetches the article, asks the local AI (with cloud
fallbacks) for a JSON summary and stores it as a draft. Takes up to a minute with a local
model. Returns `201` with `{"event": {…}}`.

### `POST /api/events`

Creates an event directly. Body must include `title`, `summary` and `url`; optional
`banner`, `category`, `source`, `location`, `date_text`, `status` (`draft` or `published`).

### `POST /api/events/<id>/publish`

Publishes a draft or re-publishes an archived event.

### `PATCH /api/events/<id>`

Edits a draft before publishing. Accepts any of `title`, `banner`, `summary`, `category`,
`location` and `date_text`. Returns the updated event.

### `POST /api/events/<id>/archive`

Moves an event out of the public banner without deleting it.

### `DELETE /api/events/<id>`

Deletes an event permanently.

## API key checker

### `POST /api/key/test`

Body: `{"key": "your-tfnsW-key"}`. Makes one request to the live Transport for NSW feed
with that key and reports whether it was accepted. The key is not stored on the server.
Rate-limited to 10 checks per minute per client.

```json
{ "ok": true, "message": "Key works — Transport for NSW accepted it.", "status": 200 }
```

## AI provider tester

### `POST /api/ai/test`

Tests a visitor-supplied AI provider without storing the key. The server makes one small
request to the provider and reports whether the key and model work. Rate-limited to 12 tests
per minute per client.

Body:

```json
{
  "provider": "openai",
  "model": "gpt-4o-mini",
  "key": "your-key",
  "base_url": "https://api.example.com/v1"
}
```

`provider` is one of `openai`, `gemini`, `openrouter` or `custom`. `base_url` is only used for
`custom` and must be a public `http` or `https` OpenAI-compatible endpoint. The key is never
written to disk or logs.

```json
{ "ok": true, "message": "OpenAI accepted the key and model 'gpt-4o-mini'.", "status": 200 }
```

### `POST /api/ai/ask`

Uses the visitor's own AI provider to approximate a train's position after it has stopped
reporting for more than five minutes. The key is used for this one request and is never
stored or logged. Rate-limited to 8 requests per minute per client.

Body:

```json
{
  "provider": "openai",
  "model": "gpt-4o-mini",
  "key": "your-key",
  "base_url": "",
  "prompt": "A live Sydney train has stopped reporting…"
}
```

`prompt` is capped at 4,500 characters. The response contains the generated text:

```json
{ "ok": true, "text": "The train is most likely between…", "provider": "OpenAI" }
```

Errors return `ok: false` with a short `message`, and `429` when the client is rate-limited.

## Data refresh

- Live feed refresh interval: 15 seconds.
- Vehicle positions come from Transport for NSW.
- Station arrivals refresh every 20 seconds and alerts every 60 seconds.
- Timetable information comes from static GTFS data, reloaded once a day.

## Project

GitHub: https://github.com/tx-bers/OpenRailsNSW

OpenRailsNSW is an independent project and is not an official Transport for NSW application.
