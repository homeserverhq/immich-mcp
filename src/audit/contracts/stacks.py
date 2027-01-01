"""Stack domain contracts."""

from __future__ import annotations

from ..expect import first_id
from ..harness import Scenario, scenario
from ._helpers import upload_asset

STACK_TOOLS = [
    "list_all_stacks", "get_stack_by_id", "create_stack", "update_stack",
    "delete_stack_by_id", "remove_asset_from_stack",
]


@scenario("stacks", "stack_lifecycle", tools=STACK_TOOLS)
def stack_lifecycle(sc: Scenario) -> None:
    a1 = upload_asset(sc, "stack-asset-1", 1)
    a2 = upload_asset(sc, "stack-asset-2", 2)
    created = sc.call("create stack", "create_stack", {"assetIds": [a1, a2]})
    stack_id = first_id(created)
    sc.own(stack_id)
    sc.cleanup("delete_stack_by_id", {"id": stack_id})

    sc.call("list stacks", "list_all_stacks", {})
    sc.call("get stack by id", "get_stack_by_id", {"id": stack_id})
    sc.call("update stack", "update_stack", {"id": stack_id, "primaryAssetId": a1})
    sc.call("remove asset from stack", "remove_asset_from_stack", {"id": stack_id, "assetId": a2})
    sc.call("delete stack", "delete_stack_by_id", {"id": stack_id})
    sc.expect_error("get deleted stack", "get_stack_by_id", {"id": stack_id},
                    contains=("404", "not found", "not exist", "400"))
