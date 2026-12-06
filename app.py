
import os
import re
import time
import csv
import io
import hashlib
import secrets
import sqlite3
import threading
import zipfile
from array import array
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from flask import Flask, jsonify, request, send_from_directory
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
LOCAL_TIMEZONE = ZoneInfo("Australia/Sydney")

# Station information feeds. Both need to be added to your Open Data application
# on the Transport for NSW portal before the same API key will work for them.
TRIP_UPDATES_URL = os.getenv(
    "GTFS_RT_TRIP_UPDATES_URL",
    "https://api.transport.nsw.gov.au/v2/gtfs/realtime/sydneytrains"
).strip()
ALERTS_URL = os.getenv(
    "GTFS_RT_ALERTS_URL",
    "https://api.transport.nsw.gov.au/v2/gtfs/alerts/sydneytrains"
).strip()
STATION_REFRESH_SECONDS = max(10, int(os.getenv("STATION_REFRESH_SECONDS", "20")))
ALERT_REFRESH_SECONDS = max(30, int(os.getenv("ALERT_REFRESH_SECONDS", "60")))
STATIC_RETRY_SECONDS = 300
UPCOMING_ALERT_WINDOW = 72 * 3600

APP_VERSION = "0.3.0-alpha"
BASE_DIR = Path(__file__).resolve().parent
ANALYTICS_DB = Path(os.getenv("ANALYTICS_DB", BASE_DIR / "data" / "analytics.db"))

# Non-revenue, special and regional services are "notable": they are the rare
# sets (XPT, Xplorer, Hunter, Endeavour, V-set, engineering vehicles, empty
# trains) that people like to spot. Only these are shown as passing services,
# otherwise every express that runs through a station would flood the list.
NOTABLE_VEHICLE_FAMILIES = {"X", "P", "J", "N", "V", "R", "I", "U", "Z"}
SPECIAL_HEADSIGNS = {"empty train", "special", "charter", "out of service"}
# Passing trains are shown up to half a day ahead: rare sets are worth
# planning around and there are few enough of them that the list stays short.
PASSING_WINDOW_SECONDS = 12 * 3600
PASSING_LIMIT = 12

route_lookup = {}
trip_lookup = {}
stop_lookup = {}
station_lookup = {}      # station id -> station info (name, platforms, ...)
stop_to_station = {}     # any stop/platform id -> station id
platform_labels = {}     # platform stop id -> "1", "2", ...
station_routes = {}      # station id -> set of route ids that stop there
trip_schedules = {}      # trip id -> (stop ids, arrival secs, departure secs)
vehicle_categories = {}  # vehicle category id -> official name
trip_passes = {}         # trip id -> [(station id, stop id, arrival, departure)]
static_loaded_at = 0
static_error = None
_static_failed_at = 0
_static_lock = threading.Lock()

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


# ---------------------------------------------------------------------------
# Static timetable (routes, trips, stops, stations)
# ---------------------------------------------------------------------------

def _to_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _hms_seconds(value):
    """Parse a GTFS HH:MM:SS time (which may exceed 24:00) into seconds."""
    try:
        hours, minutes, seconds = (int(part) for part in (value or "").split(":"))
    except (TypeError, ValueError):
        return None
    if hours < 0 or minutes < 0 or seconds < 0:
        return None
    return hours * 3600 + minutes * 60 + seconds


def _hex_colour(value):
    value = (value or "").strip().lstrip("#")
    return value.upper() if re.fullmatch(r"[0-9A-Fa-f]{6}", value) else None


def _wheelchair(value):
    value = (value or "").strip()
    if value == "1":
        return True
    if value == "2":
        return False
    return None


def _station_display_name(name):
    name = re.sub(r",?\s*Platform\s*\w+.*$", "", name or "", flags=re.I)
    name = re.sub(r"\s+(Railway\s+)?Station$", "", name, flags=re.I)
    return name.strip() or (name or "").strip()


def _platform_label(row):
    code = (row.get("platform_code") or "").strip()
    if code:
        return code
    match = re.search(r"Platform\s*(\w+)", row.get("stop_name") or "", flags=re.I)
    return match.group(1) if match else None


def _new_station(row):
    return {
        "id": row["stop_id"],
        "name": _station_display_name(row.get("stop_name") or row["stop_id"]),
        "latitude": _to_float(row.get("stop_lat")),
        "longitude": _to_float(row.get("stop_lon")),
        "wheelchair": _wheelchair(row.get("wheelchair_boarding")),
        "platforms": [],
    }


def build_stations(stops):
    """Group platform-level stops under their parent station."""
    stations = {}
    mapping = {}
    labels = {}

    for row in stops:
        if (row.get("location_type") or "0").strip() == "1":
            stations[row["stop_id"]] = _new_station(row)
            mapping[row["stop_id"]] = row["stop_id"]

    for row in stops:
        if (row.get("location_type") or "0").strip() not in ("0", ""):
            continue  # entrances, generic nodes, boarding areas

        stop_id = row["stop_id"]
        parent = (row.get("parent_station") or "").strip()

        if parent and parent in stations:
            station_id = parent
        else:
            station_id = stop_id
            stations.setdefault(stop_id, _new_station(row))

        station = stations[station_id]
        label = _platform_label(row)
        mapping[stop_id] = station_id
        labels[stop_id] = label
        station["platforms"].append({
            "stop_id": stop_id,
            "label": label,
            "accessible": _wheelchair(row.get("wheelchair_boarding")),
        })

        if station["latitude"] is None:
            station["latitude"] = _to_float(row.get("stop_lat"))
            station["longitude"] = _to_float(row.get("stop_lon"))

    for station in stations.values():
        station["platforms"].sort(
            key=lambda p: (len(p["label"] or ""), p["label"] or "", p["stop_id"])
        )
        if station["wheelchair"] is None and station["platforms"]:
            flags = [p["accessible"] for p in station["platforms"]]
            if any(f is True for f in flags):
                station["wheelchair"] = True
            elif all(f is False for f in flags):
                station["wheelchair"] = False

    return stations, mapping, labels


def index_station_routes(archive, trips, mapping):
    """Stream stop_times.txt once and build three compact indexes.

    Returns ``(station_routes, trip_schedules, trip_passes)`` where

    * ``station_routes``  - station id -> set of route ids that call there
    * ``trip_schedules``  - trip id -> (stop ids, arrival secs, departure secs)
    * ``trip_passes``     - trip id -> [(station id, stop id, arrival, departure)]
                            for notable trains that only pass through a station.
                            Keyed by trip so the live refresh only has to look at
                            trips that are actually running right now.

    The file is huge, so it is read row by row. Each trip's timetable is kept
    as three parallel sequences so the memory footprint stays small.
    """
    member = next(
        (name for name in archive.namelist()
         if name.rsplit("/", 1)[-1].lower() == "stop_times.txt"),
        None
    )
    if not member:
        return {}, {}, {}

    trip_route = {trip_id: row.get("route_id") for trip_id, row in trips.items()}
    notable_trips = {
        trip_id for trip_id, row in trips.items() if _is_notable_trip(row)
    }
    result = defaultdict(set)
    schedules = {}
    passes = defaultdict(list)
    with archive.open(member) as raw:
        reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8-sig"))
        header = next(reader, None)
        if not header:
            return {}, {}, {}

        columns = {name.strip(): index for index, name in enumerate(header)}
        trip_col = columns.get("trip_id")
        stop_col = columns.get("stop_id")
        arrival_col = columns.get("arrival_time")
        departure_col = columns.get("departure_time")
        pickup_col = columns.get("pickup_type")
        dropoff_col = columns.get("drop_off_type")
        if trip_col is None or stop_col is None:
            return {}, {}, {}

        for row in reader:
            try:
                trip_id = row[trip_col]
                stop_id = row[stop_col]
                arrival_raw = row[arrival_col] if arrival_col is not None else None
                departure_raw = row[departure_col] if departure_col is not None else None
                pickup = row[pickup_col] if pickup_col is not None else "0"
                dropoff = row[dropoff_col] if dropoff_col is not None else "0"
            except IndexError:
                continue

            route_id = trip_route.get(trip_id)
            station_id = mapping.get(stop_id)
            if route_id and station_id:
                result[station_id].add(route_id)

            arrival = _hms_seconds(arrival_raw)
            departure = _hms_seconds(departure_raw)
            if arrival is None and departure is None:
                continue

            entry = schedules.get(trip_id)
            if entry is None:
                entry = ([], array("i"), array("i"))
                schedules[trip_id] = entry
            entry[0].append(stop_id)
            entry[1].append(arrival if arrival is not None else -1)
            entry[2].append(departure if departure is not None else -1)

            # A train "passes" when it may neither pick up nor set down here.
            if (
                station_id
                and trip_id in notable_trips
                and (pickup or "0").strip() == "1"
                and (dropoff or "0").strip() == "1"
            ):
                passes[trip_id].append((
                    station_id,
                    stop_id,
                    arrival if arrival is not None else -1,
                    departure if departure is not None else -1,
                ))

    return (
        dict(result),
        {
            trip_id: (tuple(stop_ids), arrivals, departures)
            for trip_id, (stop_ids, arrivals, departures) in schedules.items()
        },
        dict(passes),
    )


def _download_static_gtfs():
    global route_lookup, trip_lookup, stop_lookup, static_loaded_at
    global station_lookup, stop_to_station, platform_labels, station_routes
    global trip_schedules, vehicle_categories, trip_passes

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
        stops = read_table("stops.txt")
        categories = read_table("vehicle_categories.txt")

        new_routes = {row["route_id"]: row for row in routes}
        new_trips = {row["trip_id"]: row for row in trips}
        new_stops = {row["stop_id"]: row for row in stops}
        new_categories = {
            row["vehicle_category_id"]: row["vehicle_category_name"]
            for row in categories
        }

        new_stations, new_mapping, new_labels = build_stations(stops)
        new_station_routes, new_trip_schedules, new_trip_passes = (
            index_station_routes(archive, new_trips, new_mapping)
        )

    # Swap everything in at the end so readers never see half-built data.
    route_lookup = new_routes
    trip_lookup = new_trips
    stop_lookup = new_stops
    station_lookup = new_stations
    stop_to_station = new_mapping
    platform_labels = new_labels
    station_routes = new_station_routes
    trip_schedules = new_trip_schedules
    vehicle_categories = new_categories
    trip_passes = new_trip_passes
    static_loaded_at = time.time()

    print(
        f"Loaded {len(route_lookup)} routes, "
        f"{len(trip_lookup)} trips, {len(stop_lookup)} stops, "
        f"{len(station_lookup)} stations and "
        f"{sum(len(v) for v in trip_passes.values())} passing calls."
    )


def _service_epoch(seconds_of_day, now_ts):
    """Turn a GTFS seconds-of-day into an absolute epoch.

    GTFS times are relative to the service day and may exceed 24:00. The
    realtime feed does not carry the service date, so use whichever of
    yesterday/today/tomorrow puts the time closest to now.
    """
    local_now = datetime.fromtimestamp(now_ts, LOCAL_TIMEZONE)
    midnight = local_now.replace(hour=0, minute=0, second=0, microsecond=0)

    best = None
    for offset in (-1, 0, 1):
        candidate = int((midnight + timedelta(days=offset)).timestamp()) + seconds_of_day
        if best is None or abs(candidate - now_ts) < abs(best - now_ts):
            best = candidate
    return best


def _scheduled_seconds(trip_id, stop_id):
    """Return (arrival, departure) scheduled seconds-of-day for a trip stop."""
    entry = trip_schedules.get(trip_id)
    if not entry:
        return None, None

    stop_ids, arrivals, departures = entry
    try:
        index = stop_ids.index(stop_id)
    except ValueError:
        return None, None

    arrival = arrivals[index]
    departure = departures[index]
    return (
        arrival if arrival >= 0 else None,
        departure if departure >= 0 else None,
    )


def _static_is_fresh():
    return bool(route_lookup) and time.time() - static_loaded_at < 86400


def load_static_gtfs(block=True):
    """Download the timetable if it is missing or older than a day.

    Failures are remembered for STATIC_RETRY_SECONDS so a broken download is
    not retried on every poll. With block=False the call returns immediately
    if another thread is already loading.
    """
    global _static_failed_at, static_error

    if _static_is_fresh() or time.time() - _static_failed_at < STATIC_RETRY_SECONDS:
        return

    if not _static_lock.acquire(blocking=block):
        return

    try:
        if _static_is_fresh() or time.time() - _static_failed_at < STATIC_RETRY_SECONDS:
            return
        try:
            _download_static_gtfs()
            static_error = None
        except Exception as exc:
            _static_failed_at = time.time()
            static_error = f"Timetable unavailable: {exc}"
            raise
    finally:
        _static_lock.release()


def _background_static_load():
    try:
        load_static_gtfs(block=False)
    except Exception as exc:
        print(f"Static timetable unavailable: {exc}")


def ensure_static_loaded_async():
    """Kick off a timetable (re)load in the background without blocking a request."""
    if _static_is_fresh() or _static_lock.locked():
        return
    if time.time() - _static_failed_at < STATIC_RETRY_SECONDS:
        return
    threading.Thread(target=_background_static_load, daemon=True).start()


def get_train_details(category):
    category = (category or "").upper()

    families = {
        "M": "M set",
        "K": "K set",
        "C": "C set",
        "S": "S set",
        "A": "Waratah",
        "B": "Waratah",
        "D": "Mariyung",
        "H": "Oscar",
        "T": "Tangara",
        "V": "V set",
        "J": "Hunter",
        "N": "Endeavour",
        "P": "Xplorer",
        "R": "Regional",
        "I": "Track Inspection",
        "U": "Engineering",
        "Z": "Engineering",
        "X": "XPT",
    }

    family_code = category[:1]
    carriage_text = category[1:]

    return {
        "set_name": families.get(family_code, "Unknown"),
        "carriages": int(carriage_text) if carriage_text.isdigit() else None
    }


def _category_name(category):
    """Official fleet name from vehicle_categories.txt, if known."""
    return vehicle_categories.get((category or "").strip())


def _is_notable_trip(trip_info):
    """Rare services worth surfacing: non-revenue, special and regional sets."""
    route_id = trip_info.get("route_id") or ""
    if route_id.startswith("RTTA_"):
        return True

    headsign = (trip_info.get("trip_headsign") or "").strip().lower()
    if headsign in SPECIAL_HEADSIGNS:
        return True

    category = (trip_info.get("vehicle_category_id") or "").upper()
    return category[:1] in NOTABLE_VEHICLE_FAMILIES


def _service_type(trip_info):
    """Label for non-standard services, or None for a normal timetabled run."""
    route_id = trip_info.get("route_id") or ""
    headsign = (trip_info.get("trip_headsign") or "").strip()

    if route_id == "RTTA_REV":
        return "Non Revenue"
    if route_id == "RTTA_DEF":
        return "Out Of Service"
    if headsign.lower() in SPECIAL_HEADSIGNS:
        return headsign.title()

    family = (trip_info.get("vehicle_category_id") or "")[:1].upper()
    return {
        "X": "Regional (XPT)",
        "P": "Regional (Xplorer)",
        "J": "Intercity (Hunter)",
        "N": "Intercity (Endeavour)",
        "V": "Intercity (V set)",
        "R": "Regional",
        "I": "Special",
        "U": "Engineering",
        "Z": "Engineering",
    }.get(family)


def get_clean_stop_name(stop_id, stop_info):
    name = stop_info.get("stop_name")

    if name:
        return name

    if not stop_id:
        return "Unknown"

    return stop_id.split(".")[0].replace("_", " ")


# ---------------------------------------------------------------------------
# Live vehicles
# ---------------------------------------------------------------------------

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
        load_static_gtfs(block=False)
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


# ---------------------------------------------------------------------------
# Station information: upcoming trains (trip updates) and alerts
# ---------------------------------------------------------------------------

def _fetch_gtfs_rt(url):
    from google.transit import gtfs_realtime_pb2

    response = requests.get(url, headers=_headers(), timeout=REQUEST_TIMEOUT)
    response.raise_for_status()

    feed = gtfs_realtime_pb2.FeedMessage()
    feed.ParseFromString(response.content)
    return feed


def _trip_offset(trip_id, updates, now):
    """Estimate how far a live trip is from its timetable, in seconds."""
    for stu in updates:
        arrival = stu.arrival if stu.HasField("arrival") else None
        departure = stu.departure if stu.HasField("departure") else None

        absolute = None
        for event in (departure, arrival):
            if event is not None and event.HasField("time") and event.time:
                absolute = event.time
                break
        if absolute is None:
            continue

        scheduled_arrival, scheduled_departure = _scheduled_seconds(trip_id, stu.stop_id)
        base = (
            scheduled_departure if scheduled_departure is not None
            else scheduled_arrival
        )
        if base is None:
            continue
        return int(absolute) - _service_epoch(base, now)

    for stu in updates:
        arrival = stu.arrival if stu.HasField("arrival") else None
        departure = stu.departure if stu.HasField("departure") else None
        for event in (departure, arrival):
            if event is not None and event.HasField("delay"):
                return int(event.delay)

    return 0


def _trip_calling_points(trip_id, now, offset):
    """Full calling pattern for a trip, with live-adjusted times."""
    schedule = trip_schedules.get(trip_id)
    if not schedule:
        return []

    stop_ids, arrivals, departures = schedule
    points = []
    for index, stop_id in enumerate(stop_ids):
        station_id = stop_to_station.get(stop_id)
        station = station_lookup.get(station_id) if station_id else None
        name = (
            station["name"] if station
            else (stop_lookup.get(stop_id, {}).get("stop_name") or stop_id)
        )

        arrival = arrivals[index] if index < len(arrivals) else -1
        departure = departures[index] if index < len(departures) else -1
        seconds = departure if departure is not None and departure >= 0 else arrival
        when = None
        if seconds is not None and seconds >= 0:
            when = int(_service_epoch(seconds, now) + offset)

        points.append({
            "station_id": station_id,
            "name": name,
            "platform": platform_labels.get(stop_id),
            "time": when,
        })

    return points


def build_passing_index(trip_offsets, now):
    """Notable trains that run through stations without stopping.

    The realtime feed omits stops a train only passes, so this merges the
    static passing timetable with each live trip's estimated offset. Only
    rare sets (XPT, Xplorer, engineering vehicles, empty trains, ...) are
    included, otherwise every express would flood the list.
    """
    if not trip_passes or not trip_offsets:
        return {}

    by_station = defaultdict(dict)
    window_end = now + PASSING_WINDOW_SECONDS

    for trip_id, (offset, vehicle_id) in trip_offsets.items():
        rows = trip_passes.get(trip_id)
        if not rows:
            continue

        trip_info = trip_lookup.get(trip_id, {})
        route_id = trip_info.get("route_id")
        route_info = route_lookup.get(route_id, {})
        category = trip_info.get("vehicle_category_id")
        details = get_train_details(category)
        service_type = _service_type(trip_info)
        calling = None

        for station_id, stop_id, arrival, departure in rows:
            if trip_id in by_station.get(station_id, {}):
                continue

            base = departure if departure is not None and departure >= 0 else arrival
            if base is None or base < 0:
                continue

            when = _service_epoch(base, now) + offset
            if when < now - 60 or when > window_end:
                continue

            if calling is None:
                calling = _trip_calling_points(trip_id, now, offset)
            origin = calling[0]["name"] if calling else None
            terminus = calling[-1]["name"] if calling else None
            headsign = (trip_info.get("trip_headsign") or "").strip()
            destination = (
                terminus
                if (not headsign or headsign.lower() in SPECIAL_HEADSIGNS)
                else headsign
            )

            by_station[station_id][trip_id] = {
                "trip_id": trip_id,
                "vehicle_id": vehicle_id,
                "route_id": route_id,
                "route_name": (
                    route_info.get("route_short_name")
                    or service_type
                    or route_info.get("route_long_name")
                    or route_id
                ),
                "route_long_name": route_info.get("route_long_name"),
                "route_color": _hex_colour(route_info.get("route_color")),
                "route_text_color": _hex_colour(route_info.get("route_text_color")),
                "destination": destination,
                "terminus": terminus,
                "origin": origin,
                "platform": platform_labels.get(stop_id),
                "time": int(when),
                "delay_seconds": offset,
                "vehicle_category_id": category,
                "category_name": _category_name(category),
                "set_name": details["set_name"],
                "carriages": details["carriages"],
                "service_type": service_type,
                "passing": True,
                "calling_points": calling,
            }

    return {
        station_id: sorted(items.values(), key=lambda item: item["time"])
        for station_id, items in by_station.items()
    }


def build_arrivals_index():
    """Return (station id -> upcoming stops, trip id -> live offset)."""
    from google.transit import gtfs_realtime_pb2

    skipped = gtfs_realtime_pb2.TripUpdate.StopTimeUpdate.SKIPPED
    cancelled_code = gtfs_realtime_pb2.TripDescriptor.CANCELED

    feed = _fetch_gtfs_rt(TRIP_UPDATES_URL)
    by_station = defaultdict(list)
    trip_offsets = {}
    now = int(time.time())

    for entity in feed.entity:
        if not entity.HasField("trip_update"):
            continue

        tu = entity.trip_update
        updates = list(tu.stop_time_update)

        trip_id = tu.trip.trip_id or None
        cancelled = tu.trip.schedule_relationship == cancelled_code
        vehicle_id = tu.vehicle.id if tu.HasField("vehicle") and tu.vehicle.id else None

        # Register the trip even when the feed has no stop updates: non-revenue
        # and engineering moves often carry none, but we can still show their
        # scheduled passes from the timetable.
        if trip_id and not cancelled:
            trip_offsets[trip_id] = (_trip_offset(trip_id, updates, now), vehicle_id)

        if not updates:
            continue

        trip_info = trip_lookup.get(trip_id, {})
        route_id = tu.trip.route_id or trip_info.get("route_id")
        route_info = route_lookup.get(route_id, {})
        category = trip_info.get("vehicle_category_id")
        details = get_train_details(category)

        last_station_id = stop_to_station.get(updates[-1].stop_id)
        destination = trip_info.get("trip_headsign") or (
            station_lookup.get(last_station_id, {}).get("name")
        )

        for index, stu in enumerate(updates):
            if stu.schedule_relationship == skipped:
                continue

            station_id = stop_to_station.get(stu.stop_id)
            if not station_id:
                continue

            arrival = stu.arrival if stu.HasField("arrival") else None
            departure = stu.departure if stu.HasField("departure") else None

            delay = None
            for event in (departure, arrival):
                if event is not None and event.HasField("delay"):
                    delay = int(event.delay)
                    break

            arrival_time = arrival.time if arrival is not None and arrival.time else None
            departure_time = departure.time if departure is not None and departure.time else None
            when = departure_time or arrival_time

            if when is None and delay is not None:
                # Transport for NSW frequently sends only a delay, with no
                # absolute time. Rebuild the timestamp from the timetable so
                # suburban services are not silently dropped.
                scheduled_arrival, scheduled_departure = _scheduled_seconds(
                    trip_id, stu.stop_id
                )
                base = (
                    scheduled_departure if scheduled_departure is not None
                    else scheduled_arrival
                )
                if base is not None:
                    when = _service_epoch(base, now) + delay
                    if arrival_time is None and scheduled_arrival is not None:
                        arrival_time = _service_epoch(scheduled_arrival, now) + delay
                    if departure_time is None and scheduled_departure is not None:
                        departure_time = _service_epoch(scheduled_departure, now) + delay

            if when is None:
                continue

            by_station[station_id].append({
                "trip_id": trip_id,
                "vehicle_id": vehicle_id,
                "route_id": route_id,
                "route_name": (
                    route_info.get("route_short_name")
                    or route_info.get("route_long_name")
                    or route_id
                ),
                "route_long_name": route_info.get("route_long_name"),
                "route_color": _hex_colour(route_info.get("route_color")),
                "route_text_color": _hex_colour(route_info.get("route_text_color")),
                "destination": destination,
                "platform": platform_labels.get(stu.stop_id),
                "arrival_time": arrival_time,
                "departure_time": departure_time,
                "time": int(when),
                "delay_seconds": delay,
                "vehicle_category_id": category,
                "category_name": _category_name(category),
                "set_name": details["set_name"],
                "carriages": details["carriages"],
                "service_type": _service_type(trip_info),
                "cancelled": cancelled,
                "terminates": index == len(updates) - 1 and len(updates) > 1,
            })

    for items in by_station.values():
        items.sort(key=lambda item: item["time"])

    return dict(by_station), build_passing_index(trip_offsets, now)


_arrivals_state = {
    "fetched_at": 0,
    "by_station": {},
    "passing_by_station": {},
    "error": None,
    "updated_at": None,
}
_arrivals_lock = threading.Lock()


def get_arrivals_state():
    if time.time() - _arrivals_state["fetched_at"] < STATION_REFRESH_SECONDS:
        return _arrivals_state

    with _arrivals_lock:
        if time.time() - _arrivals_state["fetched_at"] < STATION_REFRESH_SECONDS:
            return _arrivals_state

        # Stamp first so a failing feed is not hammered on every request.
        _arrivals_state["fetched_at"] = time.time()
        try:
            index, passing = build_arrivals_index()
            _arrivals_state["by_station"] = index
            _arrivals_state["passing_by_station"] = passing
            _arrivals_state["error"] = None
            _arrivals_state["updated_at"] = int(time.time())
        except Exception as exc:
            # Keep serving the last good data, but report the problem.
            _arrivals_state["error"] = f"Trip updates unavailable: {exc}"

    return _arrivals_state


def _translated(text):
    translations = list(text.translation) if text is not None else []
    if not translations:
        return None
    for item in translations:
        if (item.language or "").lower().startswith("en"):
            return item.text
    return translations[0].text


def _enum_label(enum_type, value):
    try:
        return enum_type.Name(value).replace("_", " ").capitalize()
    except Exception:
        return None


def build_alerts():
    from google.transit import gtfs_realtime_pb2

    feed = _fetch_gtfs_rt(ALERTS_URL)
    now = int(time.time())
    alerts = []

    for entity in feed.entity:
        if not entity.HasField("alert"):
            continue

        alert = entity.alert

        periods = []
        for period in alert.active_period:
            start = int(period.start) if period.HasField("start") and period.start else None
            end = int(period.end) if period.HasField("end") and period.end else None
            periods.append((start, end))

        if periods:
            active = any(
                (start is None or start <= now) and (end is None or now <= end)
                for start, end in periods
            )
            upcoming_starts = [
                start for start, _ in periods
                if start is not None and now < start <= now + UPCOMING_ALERT_WINDOW
            ]
            if not active and not upcoming_starts:
                continue
            starts_at = (
                min((s for s, _ in periods if s is not None and s <= now), default=None)
                if active else min(upcoming_starts)
            )
            ends_candidates = [e for _, e in periods if e is not None and e >= now]
            ends_at = min(ends_candidates) if ends_candidates else None
        else:
            active = True
            starts_at = None
            ends_at = None

        stop_ids = set()
        line_route_ids = set()
        for informed in alert.informed_entity:
            if informed.stop_id:
                stop_ids.add(informed.stop_id)
            elif informed.route_id:
                line_route_ids.add(informed.route_id)

        header = _translated(alert.header_text) if alert.HasField("header_text") else None
        description = (
            _translated(alert.description_text)
            if alert.HasField("description_text") else None
        )
        url = _translated(alert.url) if alert.HasField("url") else None

        alerts.append({
            "id": entity.id,
            "header": header,
            "description": description,
            "url": url if url and re.match(r"https?://", url) else None,
            "cause": _enum_label(gtfs_realtime_pb2.Alert.Cause, alert.cause),
            "effect": _enum_label(gtfs_realtime_pb2.Alert.Effect, alert.effect),
            "active": active,
            "starts_at": starts_at,
            "ends_at": ends_at,
            "_stop_ids": stop_ids,
            "_route_ids": line_route_ids,
            "_text": f"{header or ''}\n{description or ''}",
        })

    return alerts


_alerts_state = {"fetched_at": 0, "alerts": [], "error": None, "updated_at": None}
_alerts_lock = threading.Lock()


def get_alerts_state():
    if time.time() - _alerts_state["fetched_at"] < ALERT_REFRESH_SECONDS:
        return _alerts_state

    with _alerts_lock:
        if time.time() - _alerts_state["fetched_at"] < ALERT_REFRESH_SECONDS:
            return _alerts_state

        _alerts_state["fetched_at"] = time.time()
        try:
            _alerts_state["alerts"] = build_alerts()
            _alerts_state["error"] = None
            _alerts_state["updated_at"] = int(time.time())
        except Exception as exc:
            _alerts_state["error"] = f"Alerts unavailable: {exc}"

    return _alerts_state


def lines_for_station(station_id):
    seen = {}
    for route_id in sorted(station_routes.get(station_id, ())):
        route = route_lookup.get(route_id) or {}
        short = (route.get("route_short_name") or "").strip()
        long_name = (route.get("route_long_name") or "").strip()
        if (short or route_id).upper().startswith("RTTA_"):
            continue  # internal non-timetabled route codes
        key = short or route_id
        if key in seen:
            continue
        seen[key] = {
            "short_name": key,
            "long_name": long_name or None,
            "color": _hex_colour(route.get("route_color")),
            "text_color": _hex_colour(route.get("route_text_color")),
        }
    return sorted(seen.values(), key=lambda line: line["short_name"])


def alerts_for_station(station, alerts):
    """Match alerts to a station.

    station  - the alert names one of this station's stops or platforms
    mentioned - the alert text names the station (some alerts carry no stop ids)
    line     - the alert applies to a line that serves the station
    """
    station_id = station["id"]
    stop_ids = {station_id} | {p["stop_id"] for p in station["platforms"]}
    route_keys = set(station_routes.get(station_id, ()))
    route_keys |= {
        (route_lookup.get(route_id) or {}).get("route_short_name")
        for route_id in list(route_keys)
    }
    route_keys.discard(None)

    name_pattern = (
        re.compile(r"\b" + re.escape(station["name"]) + r"\b", re.I)
        if station["name"] else None
    )

    matched = []
    for alert in alerts:
        if alert["_stop_ids"] & stop_ids:
            scope = "station"
        elif name_pattern and name_pattern.search(alert["_text"]):
            scope = "mentioned"
        elif alert["_route_ids"] & route_keys:
            scope = "line"
        else:
            continue

        matched.append({
            **{k: v for k, v in alert.items() if not k.startswith("_")},
            "scope": scope,
        })

    scope_order = {"station": 0, "mentioned": 1, "line": 2}
    matched.sort(key=lambda a: (
        not a["active"], scope_order[a["scope"]], a["starts_at"] or 0
    ))
    return matched


def _stations_unavailable():
    ensure_static_loaded_async()

    if station_lookup:
        return None

    if not API_KEY:
        message = "Station information needs NSW_OPEN_DATA_API_KEY to be set."
    else:
        message = static_error or "Station data is still loading. Try again in a moment."

    return jsonify({"status": "loading", "message": message}), 503


# ---------------------------------------------------------------------------
# Visit analytics (privacy-friendly, first party)
#
# A page view is counted when someone loads the app. Each visitor gets a short
# salted hash of their IP + user agent; raw addresses are never stored. The
# totals are exposed publicly through /api/stats so the README badge and the
# site footer can display a live count.
# ---------------------------------------------------------------------------

_analytics_lock = threading.Lock()
_analytics_ready = False
_visitor_salt = None


def _analytics_connect():
    conn = sqlite3.connect(ANALYTICS_DB, timeout=10)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA busy_timeout=10000")
    return conn


def _ensure_analytics():
    global _analytics_ready, _visitor_salt
    if _analytics_ready:
        return
    with _analytics_lock:
        if _analytics_ready:
            return
        ANALYTICS_DB.parent.mkdir(parents=True, exist_ok=True)
        conn = _analytics_connect()
        try:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS visitors (
                    visitor TEXT PRIMARY KEY,
                    first_seen INTEGER NOT NULL,
                    last_seen INTEGER NOT NULL,
                    visits INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS daily (
                    day TEXT PRIMARY KEY,
                    visits INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS daily_visitors (
                    day TEXT NOT NULL,
                    visitor TEXT NOT NULL,
                    PRIMARY KEY (day, visitor)
                );
                """
            )
            row = conn.execute(
                "SELECT value FROM meta WHERE key = 'visitor_salt'"
            ).fetchone()
            if row is None:
                _visitor_salt = secrets.token_hex(16)
                conn.execute(
                    "INSERT INTO meta(key, value) VALUES('visitor_salt', ?)",
                    (_visitor_salt,),
                )
            else:
                _visitor_salt = row[0]
            conn.commit()
        finally:
            conn.close()
        _analytics_ready = True


def _client_ip():
    # Tailscale Funnel and other reverse proxies pass the real address here.
    forwarded = request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.remote_addr or "unknown"


def _visitor_id():
    _ensure_analytics()
    user_agent = request.headers.get("User-Agent", "")
    raw = f"{_visitor_salt}|{_client_ip()}|{user_agent}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def record_visit():
    _ensure_analytics()
    now = int(time.time())
    day = datetime.fromtimestamp(now, LOCAL_TIMEZONE).strftime("%Y-%m-%d")
    visitor = _visitor_id()

    with _analytics_lock:
        conn = _analytics_connect()
        try:
            conn.execute(
                """
                INSERT INTO visitors(visitor, first_seen, last_seen, visits)
                VALUES(?, ?, ?, 1)
                ON CONFLICT(visitor) DO UPDATE SET
                    last_seen = excluded.last_seen,
                    visits = visitors.visits + 1
                """,
                (visitor, now, now),
            )
            conn.execute(
                """
                INSERT INTO daily(day, visits) VALUES(?, 1)
                ON CONFLICT(day) DO UPDATE SET visits = daily.visits + 1
                """,
                (day,),
            )
            conn.execute(
                "INSERT OR IGNORE INTO daily_visitors(day, visitor) VALUES(?, ?)",
                (day, visitor),
            )
            conn.commit()
        finally:
            conn.close()


def analytics_stats():
    _ensure_analytics()
    now = int(time.time())
    day = datetime.fromtimestamp(now, LOCAL_TIMEZONE).strftime("%Y-%m-%d")

    with _analytics_lock:
        conn = _analytics_connect()
        try:
            views = conn.execute(
                "SELECT COALESCE(SUM(visits), 0) FROM visitors"
            ).fetchone()[0]
            visitors = conn.execute(
                "SELECT COUNT(*) FROM visitors"
            ).fetchone()[0]
            first_seen = conn.execute(
                "SELECT MIN(first_seen) FROM visitors"
            ).fetchone()[0]
            today_row = conn.execute(
                "SELECT visits FROM daily WHERE day = ?", (day,)
            ).fetchone()
            today_views = today_row[0] if today_row else 0
            today_visitors = conn.execute(
                "SELECT COUNT(*) FROM daily_visitors WHERE day = ?", (day,)
            ).fetchone()[0]
        finally:
            conn.close()

    return {
        "views": int(views),
        "visitors": int(visitors),
        "today_views": int(today_views),
        "today_visitors": int(today_visitors),
        "tracking_since": (
            datetime.fromtimestamp(first_seen, LOCAL_TIMEZONE).isoformat()
            if first_seen else None
        ),
        "day": day,
    }


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.before_request
def _count_page_view():
    if request.method == "GET" and request.path in ("/", "/index.html"):
        try:
            record_visit()
        except Exception as exc:
            print(f"Visit analytics unavailable: {exc}")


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
        "stations_loaded": bool(station_lookup),
        "version": APP_VERSION,
        "refresh_seconds": REFRESH_SECONDS
    })


@app.get("/api/stats")
def stats():
    data = analytics_stats()
    data["version"] = APP_VERSION
    data["name"] = "OpenRailsNSW"
    response = jsonify(data)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/api/stats/badge")
def stats_badge():
    data = analytics_stats()
    metric = request.args.get("metric", "visitors")

    if metric == "views":
        label, value = "website views", data["views"]
    elif metric == "today":
        label, value = "visitors today", data["today_visitors"]
    else:
        label, value = "website visitors", data["visitors"]

    response = jsonify({
        "schemaVersion": 1,
        "label": label,
        "message": f"{value:,}",
        "color": "2ea44f" if value else "9e9e9e",
        "cacheSeconds": 300,
    })
    response.headers["Cache-Control"] = "public, max-age=300"
    return response


@app.get("/api/stations")
def stations():
    unavailable = _stations_unavailable()
    if unavailable:
        return unavailable

    items = []
    for station in station_lookup.values():
        if station["latitude"] is None or station["longitude"] is None:
            continue
        # Skip stops that no train in the timetable calls at.
        if station_routes and station["id"] not in station_routes:
            continue
        items.append({
            "id": station["id"],
            "name": station["name"],
            "latitude": station["latitude"],
            "longitude": station["longitude"],
            "lines": [line["short_name"] for line in lines_for_station(station["id"])],
        })

    items.sort(key=lambda item: item["name"])

    response = jsonify({"stations": items, "count": len(items)})
    response.headers["Cache-Control"] = "public, max-age=600"
    return response


@app.get("/api/stations/<station_id>")
def station_detail(station_id):
    unavailable = _stations_unavailable()
    if unavailable:
        return unavailable

    station = station_lookup.get(station_id)
    if station is None:
        return jsonify({
            "status": "not_found",
            "message": f"Unknown station '{station_id}'."
        }), 404

    try:
        limit = min(max(int(request.args.get("limit", 20)), 1), 60)
    except ValueError:
        limit = 20

    arrivals_state = get_arrivals_state()
    alerts_state = get_alerts_state()
    now = int(time.time())

    arrivals = []
    for item in arrivals_state["by_station"].get(station_id, []):
        if item["time"] < now - 30:
            continue
        delay = item["delay_seconds"]
        arrivals.append({
            **item,
            "due_seconds": item["time"] - now,
            "scheduled_time": item["time"] - delay if delay is not None else None,
        })
        if len(arrivals) >= limit:
            break

    passing = []
    for item in arrivals_state["passing_by_station"].get(station_id, []):
        if item["time"] < now - 60:
            continue
        delay = item["delay_seconds"]
        passing.append({
            **item,
            "due_seconds": item["time"] - now,
            "scheduled_time": item["time"] - delay if delay is not None else None,
        })
        if len(passing) >= PASSING_LIMIT:
            break

    return jsonify({
        "station": {
            "id": station["id"],
            "name": station["name"],
            "latitude": station["latitude"],
            "longitude": station["longitude"],
            "accessible": station["wheelchair"],
            "platforms": station["platforms"],
        },
        "lines": lines_for_station(station_id),
        "arrivals": arrivals,
        "passing": passing,
        "alerts": alerts_for_station(station, alerts_state["alerts"]),
        "realtime": {
            "server_time": now,
            "arrivals_error": arrivals_state["error"],
            "arrivals_updated_at": arrivals_state["updated_at"],
            "alerts_error": alerts_state["error"],
            "alerts_updated_at": alerts_state["updated_at"],
        },
    })


@app.get("/api/info")
def api_info():
    return jsonify({
        "name": "OpenRailsNSW",
        "description": "Independent live Sydney rail tracking project.",
        "version": APP_VERSION,
        "status_endpoint": "/api/status",
        "vehicles_endpoint": "/api/vehicles",
        "stations_endpoint": "/api/stations",
        "stats_endpoint": "/api/stats",
        "github": "https://github.com/tx-bers/OpenRailsNSW",
"documentation": {
    "api": "https://github.com/tx-bers/OpenRailsNSW/blob/main/API.md",
    "contributors": "https://github.com/tx-bers/OpenRailsNSW/blob/main/CONTRIBUTING.md",
    "ai": "https://github.com/tx-bers/OpenRailsNSW/blob/main/llms.txt"
},
        "data_source": "Transport for NSW GTFS Realtime",
        "refresh_seconds": REFRESH_SECONDS
    })


# Load the timetable in the background at startup so the first station request
# does not have to wait for it.
if API_KEY:
    threading.Thread(target=_background_static_load, daemon=True).start()


if __name__ == "__main__":
    print("\nOpenRailsNSW is starting...")
    print("http://127.0.0.1:5000")
    print("Press Ctrl+C to stop.\n")
    app.run(
        host="127.0.0.1",
        port=int(os.getenv("PORT", "5000")),
        debug=False
    )
