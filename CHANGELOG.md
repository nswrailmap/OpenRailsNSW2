# Changelog

All notable changes to **OpenRailsNSW** are recorded here. The project is in alpha, so
versions use the `0.x.y-alpha` format and may include breaking changes.

## [0.6.1-alpha] — 9 December 2026

### Added

- Compact train markers that show the TfNSW run number on a chip coloured by the
  train line, replacing the large rectangular train boxes.
- A neutral dot for vehicles without a run number or route, such as non-timetabled
  movements, so they no longer add noise to the map.
- Train popups that show the run number, route, line colour, destination, service
  class, current stop and live position details.
- `run_number`, `route_color` and `route_text_color` fields on `/api/vehicles`.

### Changed

- Markers collapse to small coloured dots at city-wide zoom levels, keeping the map
  readable when zoomed out.
- Mobile train popups auto-pan below the station search and scale to fit narrow
  screens down to 320px wide.

### Fixed

- Clicking a train marker now reliably opens its information popup instead of opening
  and immediately closing it.

## [0.6.0-alpha] — 8 December 2026

### Added

- Mobile layout with a full-screen map and a fixed bottom navigation dock for **Network**,
  **Filters** and **Trains**.
- Sliding bottom sheet that reuses the existing sidebar controls, with a backdrop, drag
  handle, close button and a live train count on the dock.
- Compact train markers that show the route code on small screens while the full route and
  destination stay in the marker popup.
- Safe-area support for notched phones and compact vehicle cards, station results, station
  panels and event popups.

### Changed

- On phones the network sidebar is hidden behind the dock instead of being squeezed into a
  230px row above the map.
- Station search results stack the station name above its lines so long names no longer wrap
  awkwardly.
- Map controls, the station panel, the sheet and the dock now sit above Leaflet's own
  controls, so the attribution bar no longer covers panels.

### Fixed

- Elements no longer squash together on narrow screens; the map keeps the remaining height
  after the top bar, ticker and dock.

## [0.5.1-alpha] — 7 December 2026

### Added

- Bring-your-own AI provider settings for OpenAI, Gemini, OpenRouter and custom
  OpenAI-compatible endpoints.
- Model suggestions for common providers, a remembered provider/model preference and a live
  connection tester (`POST /api/ai/test`).
- UX theming selector on the settings page with **Standard** active and **CityRail** and
  **Material 3** shown as coming soon.
- Changelog section on the settings page and this repository changelog.

### Changed

- Heritage and rare-event moderation is now Telegram-only. The website no longer shows or
  stores admin tokens, drafts, publishing controls or recent submissions.
- Event admin API routes only accept loopback requests from the server, so public requests
  through the Funnel receive `403 Forbidden`.
- AI keys are stored per browser and are only sent to the server for an explicit connection
  test. They are never written to the server database or logs.
- Version badge, API version, footer, settings page and documentation now report
  `0.5.1-alpha`.
- Event fetching and API user agents now use the shared `APP_VERSION` value.

### Removed

- Transport for NSW API key tester from the settings page (the API endpoint remains
  available).
- Legacy `orails.adminToken` and `orails.tfnswKey` browser values; they are purged
  automatically when the map or settings page loads.

## [0.4.0-alpha] — 7 December 2026

### Added

- Heritage and rare-event scrolling ticker across the top of the map.
- AI-summarised event popup over a blurred backdrop with a **More info** source link.
- Review-before-publish event drafts with a local Ollama summariser and optional
  Gemini/Groq/OpenRouter fallbacks.
- Telegram `/heritage` command and menu entry with Publish and Discard actions.
- Settings page with dark/light/auto themes, four accent colours, ticker speed, auto-open
  and reduced-motion preferences.
- SQLite event storage in `data/events.db` and public/admin event API routes.
- Named heritage-train detection so details such as the V set "Blue Goose" appear in banners.

### Changed

- Site version raised from `0.3.0-alpha` to `0.4.0-alpha`.

## [0.3.0-alpha] — Earlier

### Added

- Station pages with upcoming trains, delays, platforms, accessibility and lines.
- Service alerts and rare/passing train spotting from static timetable data plus live delays.
- Multi-select fleet filter with live running counts and a selection summary.
- Privacy-friendly visitor analytics using salted SHA-256 hashes, plus `/api/stats` and the
  shields.io visitor badge.
- Version information in `/api/status` and `/api/info`.
