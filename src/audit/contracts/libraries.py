"""Library domain contracts."""

from __future__ import annotations

from ..expect import first_id
from ..harness import Scenario, scenario

LIBRARY_TOOLS = [
    "list_all_libraries", "get_library_by_id", "create_library", "update_library",
    "delete_library_by_id", "run_job", "scan_library", "get_library_statistics",
]


@scenario("libraries", "library_lifecycle_and_jobs", tools=LIBRARY_TOOLS)
def library_lifecycle_and_jobs(sc: Scenario) -> None:
    adapter = sc.run.adapter
    owner_id = adapter.own_user_id if adapter else ""
    if not owner_id:
        raise AssertionError("own user id unavailable; cannot create library fixture")
    sc.allow(owner_id)

    created = sc.call("create library", "create_library", {
        "ownerId": owner_id,
        "name": sc.fixture("library"),
    })
    library_id = first_id(created)
    sc.own(library_id)
    sc.cleanup("delete_library_by_id", {"id": library_id})

    sc.call("list libraries", "list_all_libraries", {})
    sc.call("get library by id", "get_library_by_id", {"id": library_id})
    sc.call("update library", "update_library", {"id": library_id, "name": sc.fixture("library-updated")})
    sc.call("library statistics", "get_library_statistics", {"id": library_id})
    sc.call("scan library", "scan_library", {"id": library_id})
    sc.call("run job", "run_job", {"jobId": "duplicateDetection"})
    sc.call("delete library", "delete_library_by_id", {"id": library_id})
    sc.expect_error("get deleted library", "get_library_by_id", {"id": library_id},
                    contains=("404", "not found", "not exist", "400"))
