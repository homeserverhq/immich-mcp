"""Date/datetime class contracts (Section 3I)."""

from __future__ import annotations

from ..expect import as_dict, first_id, is_date_only, is_iso_datetime
from ..harness import Scenario, scenario
from ._helpers import upload_asset

DATE_TOOLS = [
    "create_memory", "update_memory", "create_person", "update_person",
    "update_asset", "create_shared_link", "update_shared_link",
    "upload_asset",
]


@scenario("dates", "datetime_dateonly_classes", tools=DATE_TOOLS)
def datetime_dateonly_classes(sc: Scenario) -> None:
    mem = sc.call("create memory with offset", "create_memory", {
        "memoryAt": "2026-06-22T15:00:00-04:00", "year": 2026,
    })
    mem_id = first_id(mem)
    sc.own(mem_id)
    sc.cleanup("delete_memory_by_id", {"id": mem_id})
    data = as_dict(mem)
    ts = data.get("memoryAt") or data.get("createdAt")
    assert ts is None or is_iso_datetime(str(ts)), f"memory returned non-ISO timestamp {ts!r}"

    sc.expect_error("reject naive memory datetime", "create_memory", {
        "memoryAt": "2026-06-22T15:00:00", "year": 2026,
    }, contains=("Timezone offset is required", "Invalid datetime", "ISO 8601"))
    sc.expect_error("reject space-separated memory datetime", "create_memory", {
        "memoryAt": "2026-06-22 15:00:00", "year": 2026,
    }, contains=("Timezone offset is required", "Invalid datetime", "ISO 8601"))
    sc.call("create memory with Z", "create_memory", {
        "memoryAt": "2026-06-22T15:00:00Z", "year": 2026,
    })

    person = sc.call("create person date-only", "create_person", {
        "name": sc.fixture("date-person"), "birthDate": "1980-01-02",
    })
    person_id = first_id(person)
    sc.own(person_id)
    sc.cleanup("delete_person_by_id", {"id": person_id})
    born = as_dict(person).get("birthDate")
    assert born is None or is_date_only(str(born)) or str(born).startswith("1980-01-02"), born

    sc.expect_error("reject datetime birthDate", "create_person", {
        "name": sc.fixture("date-person-bad"), "birthDate": "1980-01-02T00:00:00Z",
    }, contains=("Invalid date", "ISO 8601 date", "date"))
    sc.expect_error("update memory naive datetime rejected", "update_memory", {
        "id": mem_id, "memoryAt": "2026-06-22T15:00:00",
    }, contains=("Timezone offset is required", "Invalid datetime", "ISO 8601"))

    asset = upload_asset(sc, "date-asset", 0, file_created_at="2026-06-22T15:00:00-04:00")
    sc.expect_error("update asset naive datetime rejected", "update_asset", {
        "id": asset, "dateTimeOriginal": "2026-06-22T15:00:00",
    }, contains=("Timezone offset is required", "Invalid datetime", "ISO 8601"))
    sc.call("update asset with offset datetime", "update_asset", {
        "id": asset, "dateTimeOriginal": "2026-06-22T15:00:00-04:00",
    })

    link = sc.call("create link with offset expiry", "create_shared_link", {
        "type": "INDIVIDUAL", "assetIds": [asset],
        "expiresAt": "2030-01-01T00:00:00+00:00",
    })
    link_id = first_id(link)
    sc.own(link_id)
    sc.cleanup("delete_shared_link_by_id", {"id": link_id})
    sc.call("update link with Z expiry", "update_shared_link", {
        "id": link_id, "expiresAt": "2031-01-01T00:00:00Z",
    })
    sc.expect_error("reject naive link expiry", "update_shared_link", {
        "id": link_id, "expiresAt": "2031-01-01T00:00:00",
    }, contains=("Timezone offset is required", "Invalid datetime", "ISO 8601"))
