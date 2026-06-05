"""
Tesla Model Y Juniper inventory scanner.
Queries Tesla's inventory API for red RWD/AWD Model Y (2025+) near Fremont, CA.
"""

import json
import logging
import time

import requests

logger = logging.getLogger(__name__)

TESLA_INVENTORY_API = "https://www.tesla.com/inventory/api/v4/inventory-results"

FREMONT_CA = {
    "lat": 37.5485,
    "lng": -121.9886,
    "zip": "94538",
    "region": "CA",
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.tesla.com/inventory/new/my",
}

# Tesla uses these paint codes for red on Model Y Juniper (2025)
RED_PAINT_CODES = ["RED", "ULTRA_RED"]

# Maximum miles threshold
MAX_MILES = 10_000

# Minimum model year for "Juniper" refresh
JUNIPER_MIN_YEAR = 2025


def _build_query(condition: str, offset: int, count: int) -> dict:
    return {
        "query": {
            "model": "my",
            "condition": condition,
            "options": {"PAINT": RED_PAINT_CODES},
            "arrangeby": "Price",
            "order": "asc",
            "market": "US",
            "language": "en",
            "super_region": "north america",
            "lat": FREMONT_CA["lat"],
            "lng": FREMONT_CA["lng"],
            "zip": FREMONT_CA["zip"],
            "range": 500,
            "region": FREMONT_CA["region"],
        },
        "offset": offset,
        "count": count,
        "outsideOffset": 0,
        "outsideSearch": False,
    }


def _fetch_page(condition: str, offset: int = 0, count: int = 50) -> dict:
    query = _build_query(condition, offset, count)
    params = {"query": json.dumps(query)}
    resp = requests.get(TESLA_INVENTORY_API, params=params, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    return resp.json()


def _get_odometer_miles(vehicle: dict) -> float:
    odometer = float(vehicle.get("Odometer") or 0)
    if vehicle.get("OdometerType", "MI") == "KM":
        return odometer * 0.621371
    return odometer


def _is_rwd_or_awd(vehicle: dict) -> bool:
    trim_name = (vehicle.get("TrimName") or "").upper()
    # Model Y Juniper trims include "RWD", "Long Range AWD", "Performance AWD"
    return "RWD" in trim_name or "AWD" in trim_name


def _is_juniper(vehicle: dict) -> bool:
    return int(vehicle.get("Year") or 0) >= JUNIPER_MIN_YEAR


def _passes_filters(vehicle: dict) -> bool:
    if not _is_juniper(vehicle):
        return False
    if not _is_rwd_or_awd(vehicle):
        return False
    if _get_odometer_miles(vehicle) >= MAX_MILES:
        return False
    return True


def _fetch_all_pages(condition: str) -> list:
    vehicles = []
    offset = 0
    page_size = 50

    while True:
        try:
            data = _fetch_page(condition, offset, page_size)
        except requests.RequestException as exc:
            logger.error("API error (%s, offset=%d): %s", condition, offset, exc)
            break

        results = data.get("results") or []
        total = int(data.get("total_matches_found") or 0)

        for v in results:
            v["_condition"] = condition
            vehicles.append(v)

        offset += page_size
        if not results or offset >= total:
            break

        time.sleep(0.8)  # polite delay between pages

    return vehicles


def get_matching_vehicles() -> list[dict]:
    """Return all Model Y Juniper red RWD/AWD vehicles under MAX_MILES, sorted by price."""
    raw = []
    for condition in ("new", "used"):
        logger.info("Fetching %s inventory...", condition)
        page = _fetch_all_pages(condition)
        logger.info("  Got %d %s results before filtering", len(page), condition)
        raw.extend(page)

    matching = [v for v in raw if _passes_filters(v)]
    logger.info("Matching vehicles after filter: %d", len(matching))

    matching.sort(key=lambda v: float(v.get("Price") or 0) or float("inf"))
    return matching
