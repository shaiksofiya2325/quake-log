import csv
import datetime
import json
import os
import sys
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

CSV_PATH = "quakes_log.csv"
CACHE_PATH = "state_bbox_cache.json"
IST = ZoneInfo("Asia/Kolkata")
USER_AGENT = "quake-log-internship-demo/1.0 (github-actions)"

HEADERS = [
    "timestamp_ist",
    "state_input",
    "days_back",
    "bbox",
    "event_id",
    "magnitude",
    "place",
    "depth_km",
    "event_ist",
    "status",
]


def load_cache() -> dict[str, list[float]]:
    if os.path.exists(CACHE_PATH) and os.path.getsize(CACHE_PATH) > 0:
        with open(CACHE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict):
                return data
    return {}


def save_cache(cache: dict[str, list[float]]) -> None:
    with open(CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(cache, f, indent=2, sort_keys=True)
        f.write("\n")


def geocode_state(state_name: str) -> tuple[float, float, float, float]:
    key = " ".join(state_name.strip().lower().split())
    cache = load_cache()
    if key in cache and len(cache[key]) == 4:
        south, north, west, east = (float(x) for x in cache[key])
        return south, north, west, east

    params = urllib.parse.urlencode(
        {
            "q": state_name,
            "format": "json",
            "limit": 1,
        }
    )
    url = f"https://nominatim.openstreetmap.org/search?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as resp:
        results = json.loads(resp.read().decode("utf-8"))

    if not results or "boundingbox" not in results[0]:
        raise ValueError(f"Could not resolve bounding box for '{state_name}'")

    # Nominatim returns [south, north, west, east]
    south, north, west, east = (float(x) for x in results[0]["boundingbox"])
    cache[key] = [south, north, west, east]
    save_cache(cache)
    return south, north, west, east


def parse_days_back(raw_days: str) -> int:
    try:
        days = int(raw_days.strip())
    except (ValueError, AttributeError):
        return 30
    return max(1, min(days, 365))


def main() -> None:
    state_input = (
        sys.argv[1].strip()
        if len(sys.argv) > 1 and sys.argv[1].strip()
        else os.environ.get("STATE_INPUT", "California, United States").strip()
    )
    raw_days = (
        sys.argv[2].strip()
        if len(sys.argv) > 2 and sys.argv[2].strip()
        else os.environ.get("DAYS_BACK", "30").strip()
    )
    days_back = parse_days_back(raw_days)

    run_ist = datetime.datetime.now(IST).strftime("%Y-%m-%d %I:%M:%S %p IST")

    try:
        min_lat, max_lat, min_lon, max_lon = geocode_state(state_input)
        bbox_str = f"{min_lat:.2f},{max_lat:.2f},{min_lon:.2f},{max_lon:.2f}"

        start_utc = (
            datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days_back)
        ).strftime("%Y-%m-%dT%H:%M:%SZ")

        query = urllib.parse.urlencode(
            {
                "format": "geojson",
                "starttime": start_utc,
                "minlatitude": min_lat,
                "maxlatitude": max_lat,
                "minlongitude": min_lon,
                "maxlongitude": max_lon,
                "orderby": "time",
                "limit": 1,
            }
        )
        url = f"https://earthquake.usgs.gov/fdsnws/event/1/query?{query}"
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})

        with urllib.request.urlopen(req, timeout=20) as resp:
            payload = json.loads(resp.read().decode("utf-8"))

        features = payload.get("features", [])
        if not features:
            row = [
                run_ist,
                state_input,
                days_back,
                bbox_str,
                "-",
                "-",
                "No seismic event in window",
                "-",
                "-",
                "no_event",
            ]
        else:
            top = features[0]
            props = top.get("properties", {})
            coords = top.get("geometry", {}).get("coordinates", [None, None, None])
            time_ms = props.get("time")
            event_ist = (
                datetime.datetime.fromtimestamp(time_ms / 1000, tz=datetime.timezone.utc)
                .astimezone(IST)
                .strftime("%Y-%m-%d %I:%M:%S %p IST")
                if time_ms is not None
                else "-"
            )
            depth = coords[2] if len(coords) >= 3 and coords[2] is not None else "-"
            row = [
                run_ist,
                state_input,
                days_back,
                bbox_str,
                top.get("id", "unknown"),
                props.get("mag", "unknown"),
                props.get("place", "unknown"),
                depth,
                event_ist,
                props.get("status", "ok"),
            ]
    except Exception as exc:
        row = [
            run_ist,
            state_input,
            days_back,
            "-",
            "error",
            "-",
            str(exc),
            "-",
            "-",
            "error",
        ]

    file_exists = os.path.exists(CSV_PATH) and os.path.getsize(CSV_PATH) > 0
    with open(CSV_PATH, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(HEADERS)
        writer.writerow(row)

    print(" | ".join(str(x) for x in row))


if __name__ == "__main__":
    main()
