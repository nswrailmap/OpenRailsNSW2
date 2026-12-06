# 🚆 OpenRailsNSW

[![Version](https://img.shields.io/badge/version-0.3.0--alpha-orange?style=flat-square)](https://github.com/tx-bers/OpenRailsNSW)
[![Status](https://img.shields.io/badge/status-alpha-orange?style=flat-square)](#project-status)
[![GitHub stars](https://img.shields.io/github/stars/tx-bers/OpenRailsNSW?style=flat-square&logo=github)](https://github.com/tx-bers/OpenRailsNSW/stargazers)
[![Forks](https://img.shields.io/github/forks/tx-bers/OpenRailsNSW?style=flat-square&logo=github)](https://github.com/tx-bers/OpenRailsNSW/forks)
[![Website](https://img.shields.io/badge/website-live-2ea44f?style=flat-square&logo=googlechrome&logoColor=white)](https://krsrv.tail416182.ts.net/)
[![Website visitors](https://img.shields.io/endpoint?url=https%3A%2F%2Fkrsrv.tail416182.ts.net%2Fapi%2Fstats%2Fbadge&style=flat-square)](https://krsrv.tail416182.ts.net/)
[![Last commit](https://img.shields.io/github/last-commit/tx-bers/OpenRailsNSW?style=flat-square&logo=git)](https://github.com/tx-bers/OpenRailsNSW/commits/main)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)](#technology)

**An independent live Sydney rail tracking project.**

OpenRailsNSW is a web-based railway tracking platform that displays live Sydney Trains vehicle positions on an interactive map.

🌐 **Live website:** https://krsrv.tail416182.ts.net/

![OpenRailsNSW live map](docs/screenshot.jpg)

## Features

- Live Sydney Trains vehicle positions
- Interactive map powered by Leaflet
- Vehicle information and tracking
- Train set and carriage information where available
- Multi-select fleet filter with live running counts
- Station pages: upcoming trains with delays and platforms, service alerts, platforms, accessibility and lines
- Rare-train spotting: XPT, Xplorer, Endeavour, empty trains and engineering vehicles that pass through without stopping
- Station search and map markers
- Public API for accessing vehicle data and site statistics

## Project status

**Alpha 0.3.0** — early but usable. The live map, station pages, alerts and
rare-train spotting all work. Expect rough edges and breaking changes while the
project is in alpha.

### Working

- Live vehicle positions and fleet/carriage information
- Station pages with arrivals, platforms, disruptions and accessibility
- Passing services for rare, non-revenue and engineering trains
- Multi-select fleet filter with per-set running counts
- Public JSON API and a live website visitor counter

### Planned

- Historical running and reliability data
- More detailed route and stopping-pattern views
- Better mobile layout and saved filter preferences
- Automated deployments and uptime monitoring

# ToDo list for ORNSW

## KEYS
- ☑️ = done
- ❔️ = unsure
- ❌️ = canceled/delayed
- 🔶️ = semi working
- ❎️ = to be added

## ■
- ☑️Add tracking api for base map
- 🔶️Station info
- ☑️Fleets
- ☑️Car count
- ❎️Rare trains notification
- ❎️Pull rare trains from various sources
- ❎️Add selection for "favourite train sets" in a banner
- ❔️Add freight trains
- ❎️Add maintenance center areas
- ❎️Add level crossings
- ❔️Add Predicted routes for some runs (example from fmc to enfield to Sydenham and exiting)
- ❔️Add different map styles
- ❌️Mobile app
- ❎️Train speeds
- 🔶️Predicted times
- ❎️Custom markers around rail corridors
- 🔶️Track work info
- ❎️Aproxximate from stations /  in stations or depots
- ❔️Tracking time out counter, reasons
- ❎️Ui theming
- ❎️Run history
- ❎️Add heritage events
[  ] 



### Known limitations

- The timetable takes a few seconds to load after the service starts.
- The realtime feed omits stops a train only passes, so passing services are
  reconstructed from the static timetable and the trip's live delay.
- Some non-revenue trips carry no realtime stop updates and may not appear.
- The app is designed for a single Gunicorn worker because the timetable is cached
  in memory.

## Live statistics

| Metric | Source |
|---|---|
| Website visitors | `/api/stats` — first-party counter on the live site |
| Page views and visitors today | `/api/stats` |
| GitHub stars and forks | GitHub |
| Website status | live badge and manual checks |

The visitor counter is privacy-friendly. It stores a salted SHA-256 hash of the
request IP address and user agent — never the raw address — and only exposes
aggregate totals through the public API.

## Technology

- Python
- Flask
- Gunicorn
- SQLite (visitor analytics)
- JavaScript
- Leaflet
- OpenStreetMap
- Transport for NSW GTFS Realtime

## API

OpenRailsNSW provides several endpoints:

| Endpoint | Description |
|---|---|
| `/api/vehicles` | Live vehicle positions |
| `/api/status` | Feed status and current version |
| `/api/stations` | List of stations |
| `/api/stations/<id>` | Station info, upcoming trains and alerts |
| `/api/stats` | Website visitors, views and today's totals |
| `/api/stats/badge` | shields.io badge data for the visitor counter |
| `/api/info` | Project information |

See [API.md](API.md) for documentation.

## Running on a server

The live feed, timetable and station data are cached inside the Python process, so run a
single Gunicorn worker with threads. Several workers would each poll Transport for NSW
and download the timetable separately:

```
gunicorn -w 1 --threads 4 -b 127.0.0.1:5000 app:app
```

Station information needs `NSW_OPEN_DATA_API_KEY` and access to the *Realtime Trip Update v2* and
*Realtime - Alerts - v2* APIs on your Open Data application. See `.env.example`.

Visitor analytics are stored in `data/analytics.db` by default. Set `ANALYTICS_DB` to
override the location.

## Contributing

Contributions are welcome!

1. Fork this repository.
2. Create a new branch.
3. Make your changes.
4. Submit a Pull Request.

See [CONTRIBUTING.md](CONTRIBUTING.md) for details.

## Project Documentation

- [API Documentation](API.md)
- [Contribution Guidelines](CONTRIBUTING.md)
- [AI Project Information](llms.txt)

## Data Source

Live railway information is sourced from Transport for NSW GTFS Realtime services.

OpenRailsNSW is an independent project and is not affiliated with Transport for NSW.

## Licence

Check the repository's licence file for permitted use and redistribution.



<sup><sub>yes this is vibe coded lmao</sub></sup>
