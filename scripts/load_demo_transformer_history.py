#!/usr/bin/env python3
"""Generate and upload a realistic 336-hour PatchTST demo meter window."""

from __future__ import annotations

import argparse
import json
import math
from datetime import datetime, timedelta
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo


PROFILES = {
    "berkeley-campus": {
        "label": "Berkeley university academic building",
        "lat": 37.871903,
        "lng": -122.260729,
        "timezone": "America/Los_Angeles",
        "base_kwh": 634.0,
        "occupied_kwh": 170.0,
        "morning_pulse_kwh": 0.0,
        "noise_kwh": 12.0,
    },
    "washington-library": {
        "label": "Washington municipal library",
        "lat": 38.903504,
        "lng": -77.005349,
        "timezone": "America/New_York",
        "base_kwh": 11.0,
        "occupied_kwh": 93.0,
        "morning_pulse_kwh": 0.0,
        "noise_kwh": 2.0,
    },
    "london-laboratory": {
        "label": "London university laboratory",
        "lat": 51.518790,
        "lng": -0.134556,
        "timezone": "Europe/London",
        "base_kwh": 198.0,
        "occupied_kwh": 202.0,
        "morning_pulse_kwh": 0.0,
        "noise_kwh": 10.0,
    },
    "cardiff-school": {
        "label": "Cardiff municipal school",
        "lat": 51.497838,
        "lng": -3.186246,
        "timezone": "Europe/London",
        "base_kwh": 30.5,
        "occupied_kwh": 55.0,
        "morning_pulse_kwh": 75.0,
        "noise_kwh": 2.5,
    },
}


def _json_request(url: str, *, body: dict | None = None) -> dict:
    data = None if body is None else json.dumps(body).encode("utf-8")
    request = Request(
        url,
        data=data,
        method="GET" if body is None else "PUT",
        headers={"Content-Type": "application/json"},
    )
    try:
        with urlopen(request, timeout=20) as response:
            return json.load(response)
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise SystemExit(f"API returned HTTP {exc.code}: {detail}") from exc
    except URLError as exc:
        raise SystemExit(
            f"Could not reach {url!r}. Start the backend before loading demo history: {exc}"
        ) from exc


def _occupancy(local_timestamp: datetime) -> float:
    hour = local_timestamp.hour
    if local_timestamp.weekday() >= 5:
        return 0.20
    if 8 <= hour <= 18:
        return 1.0
    if 6 <= hour <= 7 or 19 <= hour <= 21:
        return 0.50
    return 0.10


def generate_readings(profile: dict, target: datetime) -> list[dict]:
    site_timezone = ZoneInfo(profile["timezone"])
    readings = []
    for back in range(336, 0, -1):
        timestamp = target - timedelta(hours=back)
        local = timestamp.astimezone(site_timezone)
        morning_pulse = profile["morning_pulse_kwh"] * math.exp(
            -((local.hour - 8.0) / 1.25) ** 2
        )
        variation = profile["noise_kwh"] * math.sin(back * 0.37)
        value = (
            profile["base_kwh"]
            + profile["occupied_kwh"] * _occupancy(local)
            + morning_pulse
            + variation
        )
        readings.append(
            {
                "timestamp": timestamp.isoformat(),
                "electricity_consumption_kwh": round(max(0.0, value), 2),
            }
        )
    return readings


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=sorted(PROFILES))
    parser.add_argument("--api-url", default="http://127.0.0.1:8000")
    args = parser.parse_args()

    profile = PROFILES[args.profile]
    query = urlencode({"lat": profile["lat"], "lng": profile["lng"]})
    weather = _json_request(f"{args.api_url}/api/weather/current?{query}")
    target = datetime.fromisoformat(weather["timestamp"])
    readings = generate_readings(profile, target)
    building_id = f"location:{profile['lat']:.5f}:{profile['lng']:.5f}"
    status = _json_request(
        f"{args.api_url}/api/meter-history/{quote(building_id, safe='')}",
        body={
            "site_timezone": profile["timezone"],
            "unit": "kWh",
            "readings": readings,
        },
    )
    values = [row["electricity_consumption_kwh"] for row in readings]
    print(json.dumps({
        "profile": args.profile,
        "label": profile["label"],
        "building_id": building_id,
        "target_timestamp": target.isoformat(),
        "site_timezone": profile["timezone"],
        "generated_hours": len(readings),
        "minimum_kwh": min(values),
        "mean_kwh": round(sum(values) / len(values), 2),
        "maximum_kwh": max(values),
        "patchtst_ready": status["patchtst_ready"],
    }, indent=2))


if __name__ == "__main__":
    main()
