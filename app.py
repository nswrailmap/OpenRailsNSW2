
import os
import time
import csv
import io
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import requests
from flask import Flask, jsonify, send_from_directory
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__, static_folder="static")

FEED_URL = os.getenv("GTFS_RT_VEHICLE_POSITIONS_URL", "").strip()
API_KEY = os.getenv("NSW_OPEN_DATA_API_KEY", "").strip()
API_KEY_HEADER = os.getenv("NSW_API_KEY_HEADER", "Authorization").strip()
API_KEY_PREFIX = os.getenv("NSW_API_KEY_PREFIX", "apikey ")
REFRESH_SECONDS = max(5, int(os.getenv("REFRESH_SECONDS", "15")))
REQUEST_TIMEOUT = max(3, int(os.getenv("REQUEST_TIMEOUT", "12")))

SCHEDULE_URL = "https://api.transport.nsw.gov.au/v1/gtfs/schedule/sydneytrains"

route_lookup = {}
trip_lookup = {}
stop_lookup = {}
static_loaded_at = 0

_last_result = {
    "vehicles": [],
    "status": "demo",
    "message": "Showing sample vehicles.",
    "updated_at": None
}
_last_fetch = 0


def _headers():
    headers = {"User-Agent": "OpenRailsNSW/1.0"}
    if API_KEY:
        headers[API_KEY_HEADER] = f"{API_KEY_PREFIX}{API_KEY}"
    return headers



def load_static_gtfs():
    global route_lookup, trip_lookup, stop_lookup, static_loaded_at

    if route_lookup and time.time() - static_loaded_at < 86400:
        return

    response = requests.get(
        SCHEDULE_URL,
        headers=_headers(),
        timeout=60
    )
    response.raise_for_status()

    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:

        def read_table(filename):
            match = next(
                (name for name in archive.namelist()
                 if name.rsplit("/", 1)[-1].lower() == filename),
                None
            )
            if not match:
                return []

            with archive.open(match) as file:
                return list(csv.DictReader(
                    io.TextIOWrapper(file, encoding="utf-8-sig")
                ))

        routes = read_table("routes.txt")
        trips = read_table("trips.txt")
        print("GTFS trip columns:", list(trips[0].keys()) if trips else [])
        stops = read_table("stops.txt")

        route_lookup = {row["route_id"]: row for row in routes}
        trip_lookup = {row["trip_id"]: row for row in trips}
        stop_lookup = {row["stop_id"]: row for row in stops}

    static_loaded_at = time.time()
    print(
        f"Loaded {len(route_lookup)} routes, "
        f"{len(trip_lookup)} trips and {len(stop_lookup)} stops."
    )

def get_train_details(category):
    category = (category or "").upper()

    families = {
        "M": "M set",
        "K": "K set",
        "A": "Waratah",
        "B": "Waratah",
        "D": "Mariyung",
        "H": "Tangara",
        "T": "Tangara",
        "V": "V set",
        "X": "XPT",
    }

    family_code = category[:1]
    carriage_text = category[1:]

    return {
        "set_name": families.get(family_code, "Unknown"),
        "carriages": int(carriage_text) if carriage_text.isdigit() else None
    }
    
def get_clean_stop_name(stop_id, stop_info):
    name = stop_info.get("stop_name")

    if name:
        return name

    if not stop_id:
        return "Unknown"

    return stop_id.split(".")[0].replace("_", " ")


def fetch_live_vehicles():
    if not FEED_URL:
        raise RuntimeError("No vehicle positions URL configured.")

    from google.transit import gtfs_realtime_pb2

    response = requests.get(
        FEED_URL,
        headers=_headers(),
        timeout=REQUEST_TIMEOUT
    )
    response.raise_for_status()

    feed = gtfs_realtime_pb2.FeedMessage()
    feed.ParseFromString(response.content)

    try:
        load_static_gtfs()
    except Exception as exc:
        print(f"Static timetable unavailable: {exc}")

    vehicles = []

    for entity in feed.entity:
        if not entity.HasField("vehicle"):
            continue

        vp = entity.vehicle
        if not vp.HasField("position"):
            continue

        pos = vp.position
        trip = vp.trip if vp.HasField("trip") else None
        vehicle = vp.vehicle if vp.HasField("vehicle") else None

        trip_id = trip.trip_id if trip and trip.trip_id else None
        route_id = trip.route_id if trip and trip.route_id else None
        stop_id = vp.stop_id if vp.HasField("stop_id") else None

        trip_info = trip_lookup.get(trip_id, {})
        category = trip_info.get("vehicle_category_id")
        train_details = get_train_details(category)

        route_info = route_lookup.get(route_id, {})
        stop_info = stop_lookup.get(stop_id, {})

        timestamp = int(vp.timestamp) if vp.HasField("timestamp") else None
        age = max(0, int(time.time()) - timestamp) if timestamp else None

        vehicles.append({
            "id": vehicle.id if vehicle and vehicle.id else entity.id,
            "label": vehicle.label if vehicle and vehicle.label else (
                vehicle.id if vehicle and vehicle.id else entity.id
            ),
            "latitude": pos.latitude,
            "longitude": pos.longitude,
            "bearing": pos.bearing if pos.HasField("bearing") else None,
            "speed": pos.speed if pos.HasField("speed") else None,
            "route_id": route_id,
            "route_name": (
                route_info.get("route_short_name")
                or route_info.get("route_long_name")
                or route_id
            ),
            "route_long_name": route_info.get("route_long_name"),
            "destination": trip_info.get("trip_headsign"),
            "trip_id": trip_id,
            "block_id": trip_info.get("block_id"),
            "vehicle_category_id": category,
            "set_name": train_details["set_name"],
            "carriages": train_details["carriages"],
            "start_date": trip.start_date if trip and trip.start_date else None,
            "current_stop_sequence": (
                vp.current_stop_sequence
                if vp.HasField("current_stop_sequence") else None
            ),
            "stop_id": stop_id,
            "stop_name": get_clean_stop_name(stop_id, stop_info),
            "timestamp": timestamp,
            "age_seconds": age,
            "status": "live"
        })

    return vehicles


def demo_vehicles():
    now = int(time.time())
    return [
        {
            "id": "DEMO-01",
            "label": "Demo train 01",
            "latitude": -33.8731,
            "longitude": 151.2065,
            "bearing": 95,
            "speed": None,
            "route_id": "DEMO-T1",
            "route_name": "Demo route",
            "destination": "Demo destination",
            "trip_id": "DEMO-TRIP-01",
            "start_date": None,
            "current_stop_sequence": None,
            "stop_id": None,
            "stop_name": None,
            "timestamp": now,
            "age_seconds": 0,
            "status": "demo"
        }
    ]


def get_vehicle_data(force=False):
    global _last_result, _last_fetch

    now = time.time()

    if not force and now - _last_fetch < REFRESH_SECONDS:
        return _last_result

    _last_fetch = now

    if not FEED_URL:
        _last_result = {
            "vehicles": demo_vehicles(),
            "status": "demo",
            "message": "Demo mode: sample markers only.",
            "updated_at": datetime.now(timezone.utc).isoformat()
        }
        return _last_result

    try:
        vehicles = fetch_live_vehicles()
        _last_result = {
            "vehicles": vehicles,
            "status": "live",
            "message": f"Received {len(vehicles)} vehicle positions.",
            "updated_at": datetime.now(timezone.utc).isoformat()
        }
    except Exception as exc:
        _last_result = {
            "vehicles": [],
            "status": "error",
            "message": f"Feed error: {str(exc)}",
            "updated_at": datetime.now(timezone.utc).isoformat()
        }

    return _last_result


@app.get("/")
def index():
    return send_from_directory("static", "index.html")


@app.get("/api/vehicles")
def vehicles():
    data = get_vehicle_data()
    return jsonify({**data, "refresh_seconds": REFRESH_SECONDS})


@app.get("/api/status")
def status():
    data = get_vehicle_data()
    return jsonify({
        "status": data["status"],
        "message": data["message"],
        "updated_at": data["updated_at"],
        "feed_configured": bool(FEED_URL),
        "refresh_seconds": REFRESH_SECONDS
    })

@app.get("/api/info")
def api_info():
    return jsonify({
        "name": "OpenRailsNSW",
        "description": "Independent live Sydney rail tracking project.",
        "version": "1.0.0",
        "status_endpoint": "/api/status",
        "vehicles_endpoint": "/api/vehicles",
"documentation": {
    "api": "https://github.com/tx-bers/OpenRailsNSW/blob/main/API.md",
    "contributors": "https://github.com/tx-bers/OpenRailsNSW/blob/main/CONTRIBUTING.md",
    "ai": "https://github.com/tx-bers/OpenRailsNSW/blob/main/llms.txt"
},
        "data_source": "Transport for NSW GTFS Realtime",
        "refresh_seconds": REFRESH_SECONDS
    })

if __name__ == "__main__":
    print("\nOpenRailsNSW is starting...")
    print("http://127.0.0.1:5000")
    print("Press Ctrl+C to stop.\n")
    app.run(
        host="127.0.0.1",
        port=int(os.getenv("PORT", "5000")),
        debug=False
    )
