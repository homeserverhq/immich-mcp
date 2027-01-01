"""Projection and aggregate-gate contracts (Section 3G/3J)."""

from __future__ import annotations

import os

from ..expect import as_dict, check_keys_subset, require
from ..harness import Scenario, scenario
from ._helpers import create_album, upload_asset

PROJECTION_TOOLS = [
    "get_asset_by_id", "list_all_assets", "create_album", "get_album_by_id",
    "list_all_albums", "update_album",
]


@scenario("projection", "projection_and_aggregate_gate", tools=PROJECTION_TOOLS)
def projection_and_aggregate_gate(sc: Scenario) -> None:
    asset = upload_asset(sc, "projection-asset", 2)
    album = create_album(sc, "projection-album", asset_ids=[asset])
    flag = os.getenv("ALLOW_ALL_AGGREGATE", "false").lower() in ("true", "1", "yes")

    default_asset = as_dict(sc.call("asset default", "get_asset_by_id", {"id": asset}))
    full_asset = as_dict(sc.call("asset full", "get_asset_by_id", {"id": asset, "include_all_fields": True}))
    check_keys_subset(default_asset, full_asset, "get_asset_by_id")
    require(len(default_asset) < len(full_asset),
            "get_asset_by_id include_all_fields=True returned no additional fields")

    default_album = as_dict(sc.call("album default", "get_album_by_id", {"id": album}))
    full_album = as_dict(sc.call("album full", "get_album_by_id", {"id": album, "include_all_fields": True}))
    check_keys_subset(default_album, full_album, "get_album_by_id")
    require(len(default_album) < len(full_album),
            "get_album_by_id include_all_fields=True returned no additional fields")

    list_default = as_dict(sc.call("list albums default", "list_all_albums", {}))
    list_full = as_dict(sc.call("list albums full", "list_all_albums", {"include_all_fields": True}))
    require(bool(list_default) and bool(list_full), "list_all_albums returned empty response")
    if not flag:
        require(list_default == list_full or set(list_default.keys()) == set(list_full.keys()),
                "ALLOW_ALL_AGGREGATE=false but aggregate list response envelope changed")
    else:
        require(set(list_default.keys()) <= set(list_full.keys()),
                "aggregate list full response missing fields")

    created = as_dict(sc.call("create album response", "create_album", {
        "albumName": sc.fixture("projection-created"),
    }))
    # Register cleanup for this extra album via list lookup is not needed: delete it now.
    created_id = str(created.get("id") or "")
    if created_id:
        sc.own(created_id)
        sc.call("delete projection created album", "delete_album_by_id", {"id": created_id})
    updated = as_dict(sc.call("update album response", "update_album", {
        "id": album, "description": sc.fixture("projection-updated"),
    }))
    require(bool(updated), "update_album response empty")
