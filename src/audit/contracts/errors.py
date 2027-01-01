"""Error behavior and delete-idempotence probe contracts."""

from __future__ import annotations

import uuid

from ..expect import error_contains, first_id
from ..harness import Scenario, scenario
from ._helpers import upload_asset

ERROR_TOOLS = [
    "get_asset_by_id", "get_album_by_id", "get_tag_by_id", "get_person_by_id",
    "get_memory_by_id", "get_stack_by_id", "get_shared_link_by_id",
    "delete_assets",
]


@scenario("errors", "not_found_and_repeat_delete", tools=ERROR_TOOLS)
def not_found_and_repeat_delete(sc: Scenario) -> None:
    missing = str(uuid.uuid4())
    for tool in (
        "get_asset_by_id", "get_album_by_id", "get_tag_by_id",
        "get_person_by_id", "get_memory_by_id", "get_stack_by_id",
        "get_shared_link_by_id",
    ):
        sc.expect_error(f"missing id {tool}", tool, {"id": missing},
                        contains=("404", "not found", "not exist", "400", "bad request"))

    asset = upload_asset(sc, "repeat-delete-asset", 0)
    sc.call("delete owned asset", "delete_assets", {"ids": [asset], "force": True})
    # Runtime repeat-delete probe: Immich returns 400/not-found on a repeated
    # delete, so delete idempotentHint must remain False (Section 3K).
    repeat = sc.run.client.call("delete_assets", {"ids": [asset], "force": True})
    sc.run.tools_called.add("delete_assets")
    benign = (
        repeat.is_error
        and error_contains(repeat, ("404", "not found", "not exist", "400", "bad request", "already"))
    )
    sc._record(
        "repeat delete returns error (non-idempotent)",
        "delete_assets", "PASS" if benign else "FAIL",
        "" if benign else f"repeat delete unexpectedly succeeded/no-op: is_error={repeat.is_error} text={repeat.error[:300]}",
        repeat.elapsed, {"ids": [asset], "force": True},
    )
