"""Timeline and map domain contracts."""

from __future__ import annotations

from ..expect import as_dict, find_items, is_date_only, is_iso_datetime
from ..harness import Scenario, scenario
from ._helpers import upload_asset

TIMELINE_TOOLS = [
    "list_time_buckets", "list_time_bucket_assets", "list_map_markers",
    "reverse_geocode",
]


@scenario("timeline", "timeline_map_contracts", tools=TIMELINE_TOOLS)
def timeline_map_contracts(sc: Scenario) -> None:
    upload_asset(sc, "timeline-asset", 1)
    buckets = sc.call("list time buckets", "list_time_buckets", {"size": "MONTH"})
    bucket_key = "2026-06-01"
    try:
        entries = find_items(buckets)
        if entries and isinstance(entries[0], dict) and entries[0].get("timeBucket"):
            bucket_key = str(entries[0]["timeBucket"])
    except Exception:
        pass
    sc.call("list time bucket assets", "list_time_bucket_assets", {
        "size": "MONTH", "timeBucket": bucket_key,
    })
    markers = sc.call("list map markers", "list_map_markers", {})
    sc.call("reverse geocode", "reverse_geocode", {"lat": 40.7128, "lon": -74.0060})
    data = as_dict(markers)
    for key in ("count", "items", "results"):
        if key in data and key != "count":
            break
    if data.get("items"):
        first = data["items"][0] if isinstance(data["items"], list) else None
        if isinstance(first, dict):
            for field in ("fileCreatedAt", "createdAt"):
                if first.get(field):
                    assert is_iso_datetime(first[field]), f"non-ISO timestamp {first[field]!r}"
