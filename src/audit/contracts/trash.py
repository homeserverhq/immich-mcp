"""Duplicate-groups and trash domain contracts."""

from __future__ import annotations

import uuid

from ..expect import as_dict, require
from ..harness import Scenario, scenario
from ._helpers import upload_asset

TRASH_TOOLS = [
    "list_all_duplicates", "dismiss_duplicate_group", "empty_trash",
    "restore_trash", "restore_trash_assets",
]


@scenario("trash", "duplicates_and_trash_lifecycle", tools=TRASH_TOOLS)
def duplicates_and_trash_lifecycle(sc: Scenario) -> None:
    sc.call("list duplicate groups", "list_all_duplicates", {})
    fake_duplicate = str(uuid.uuid4())
    sc.allow(fake_duplicate)
    sc.expect_error("dismiss nonexistent duplicate group", "dismiss_duplicate_group",
                    {"id": fake_duplicate},
                    contains=("404", "not found", "not exist", "400"))

    asset = upload_asset(sc, "trash-asset", 0)
    sc.call("trash asset", "delete_assets", {"ids": [asset], "force": False})
    sc.call("restore specific trashed asset", "restore_trash_assets", {"ids": [asset]})

    asset2 = upload_asset(sc, "trash-asset-restore-all", 1)
    sc.call("trash asset for restore all", "delete_assets", {"ids": [asset2], "force": False})
    sc.call("restore all trash", "restore_trash", {})

    # empty_trash is global: only exercise on a stack with no pre-existing assets.
    before = sc.run.adapter.snapshot_before if sc.run.adapter else {}
    pre_assets = before.get("assets", {}).get("count", 0)
    if sc.run.adapter is None or pre_assets == 0:
        asset3 = upload_asset(sc, "trash-asset-empty", 2)
        sc.call("trash asset for empty", "delete_assets", {"ids": [asset3], "force": False})
        sc.call("empty trash", "empty_trash", {})
        sc.expect_error("get emptied asset", "get_asset_by_id", {"id": asset3},
                        contains=("404", "not found", "not exist", "400"))
    else:
        sc.skip("empty trash", "empty_trash",
                f"skipped because stack has {pre_assets} pre-existing asset(s); "
                "global trash empty is not owned-target scoped")
    require(bool(as_dict(sc.call("list duplicates after", "list_all_duplicates", {}))),
            "list_all_duplicates response was not an object")
