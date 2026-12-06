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
| destination | Destination |
| trip_id | Trip identifier |
| block_id | Block identifier |
| vehicle_category_id | Vehicle category |
| set_name | Train set name |
| carriages | Number of carriages |
| start_date | Trip start date |
| stop_id | Current or next stop identifier |
| stop_name | Current or next stop name |
| age_seconds | Seconds since the position was reported |

Some fields may be unavailable.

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
| version | Current app version, e.g. `0.3.0-alpha` |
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

## Data refresh

- Live feed refresh interval: 15 seconds.
- Vehicle positions come from Transport for NSW.
- Station arrivals refresh every 20 seconds and alerts every 60 seconds.
- Timetable information comes from static GTFS data, reloaded once a day.

## Project

GitHub: https://github.com/tx-bers/OpenRailsNSW

OpenRailsNSW is an independent project and is not an official Transport for NSW application.
