# OpenRailsNSW

A starter live rail-tracking website for Windows 10. It uses a Leaflet map with CARTO dark tiles based on OpenStreetMap data, plus a Python/Flask backend.

## What is included

- Interactive Sydney map
- OpenStreetMap-based map tiles with attribution
- Vehicle markers and clickable details
- Vehicle list and feed status
- Automatic refresh
- Python backend that fetches and decodes a GTFS-Realtime VehiclePositions feed
- Demo mode when no feed is configured; demo markers are explicitly labelled and are not real train positions

## Windows 10 setup

1. Install Python 3.10 or newer from https://www.python.org/downloads/
2. During installation, tick **Add Python to PATH**.
3. Extract this ZIP to a normal folder, such as `C:\OpenRailsNSW`.
4. Double-click `install.bat` and wait for the packages to install.
5. Double-click `start.bat`.
6. Your browser should open `http://127.0.0.1:5000`.

To stop the website, click the black server window and press `Ctrl+C`.

## Live feed configuration

The project does not invent a NSW feed URL or pretend demo positions are live. You need a valid GTFS-Realtime **VehiclePositions** endpoint and any required access credentials.

1. Stop the server.
2. Open the `.env` file in Notepad.
3. Set `GTFS_RT_VEHICLE_POSITIONS_URL` to the official VehiclePositions feed URL.
4. If the provider requires an API key, set `NSW_OPEN_DATA_API_KEY` and adjust `NSW_API_KEY_HEADER` / `NSW_API_KEY_PREFIX` to match the provider's current documentation.
5. Save the file and restart `start.bat`.

The API key stays in the Python backend and is not sent to the browser. Do not share your `.env` file.

The parser currently reads vehicle ID, latitude/longitude, bearing, speed, route ID, trip ID, stop ID and feed timestamp when supplied by the feed. Human-readable route names, destinations and next-stop names require matching static GTFS schedule data; those can be added in a later version.

## Troubleshooting

- **Python not found:** reinstall Python and tick “Add Python to PATH”.
- **Packages fail to install:** check internet access, then run `install.bat` again.
- **Browser says it cannot connect:** check that the black server window is still open and visit `http://127.0.0.1:5000`.
- **Map is blank:** the map tiles need an internet connection.
- **Demo mode:** expected until a valid feed URL is configured.
- **Feed error:** check the endpoint, credentials, and whether the endpoint returns a GTFS-Realtime protobuf feed rather than a web page or JSON response.

## Project layout

- `app.py` — Flask server and GTFS-Realtime feed parser
- `static/index.html` — page structure
- `static/style.css` — styling
- `static/app.js` — Leaflet map and vehicle rendering
- `.env.example` — feed configuration template
- `install.bat` — first-time setup
- `start.bat` — run the website
beep
