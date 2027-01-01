"""Memory domain contracts."""

from __future__ import annotations

from ..expect import first_id
from ..harness import Scenario, scenario
from ._helpers import upload_asset

MEMORY_TOOLS = [
    "list_all_memories", "get_memory_by_id", "create_memory", "update_memory",
    "delete_memory_by_id", "add_assets_to_memory", "remove_assets_from_memory",
    "get_memory_statistics", "list_assets_by_memory",
]


@scenario("memories", "memory_lifecycle_and_assets", tools=MEMORY_TOOLS)
def memory_lifecycle_and_assets(sc: Scenario) -> None:
    asset = upload_asset(sc, "memory-asset", 0)
    created = sc.call("create memory", "create_memory", {
        "memoryAt": "2026-06-22T15:00:00+00:00",
        "year": 2026,
        "assetIds": [asset],
    })
    memory_id = first_id(created)
    sc.own(memory_id)
    sc.cleanup("delete_memory_by_id", {"id": memory_id})

    sc.call("list memories", "list_all_memories", {})
    sc.call("get memory by id", "get_memory_by_id", {"id": memory_id})
    sc.call("update memory", "update_memory", {"id": memory_id, "isSaved": True})
    sc.call("memory statistics", "get_memory_statistics", {})
    sc.call("list assets by memory", "list_assets_by_memory", {"memoryId": memory_id})
    sc.call("add assets to memory", "add_assets_to_memory", {"id": memory_id, "assetIds": [asset]})
    sc.call("remove assets from memory", "remove_assets_from_memory", {"id": memory_id, "assetIds": [asset]})
    sc.call("delete memory", "delete_memory_by_id", {"id": memory_id})
    sc.expect_error("get deleted memory", "get_memory_by_id", {"id": memory_id},
                    contains=("404", "not found", "not exist", "400"))
