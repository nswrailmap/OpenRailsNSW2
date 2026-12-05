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
| lat | Latitude |
| lon | Longitude |
| bearing | Direction of travel |
| speed | Current speed |
| route | Route information |
| destination | Destination |
| trip | Trip identifier |
| block_id | Block identifier |
| vehicle_category_id | Vehicle category |
| set_name | Train set name |
| carriages | Number of carriages |
| start_date | Trip start date |
| stop | Stop information |

Some fields may be unavailable.

## Data refresh

- Live feed refresh interval: 15 seconds.
- Vehicle positions come from Transport for NSW.
- Timetable information comes from static GTFS data.

## Project

GitHub: https://github.com/tx-bers/OpenRailsNSW

OpenRailsNSW is an independent project and is not an official Transport for NSW application.
