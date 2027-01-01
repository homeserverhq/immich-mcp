"""Projection and aggregate-gate contracts (Section 3G/3J)."""

from __future__ import annotations

import os

from ..expect import (
    as_dict,
    check_keys_subset,
    check_list_projection,
    find_items,
    require,
)
from ..harness import Scenario, scenario
from ._helpers import create_album, upload_asset

PROJECTION_TOOLS = [
    "get_asset_by_id", "list_all_assets", "create_album", "get_album_by_id",
    "list_all_albums", "update_album", "get_my_preferences", "update_my_preferences",
]

COMMON_PREFERENCE_GROUPS = {
    "albums", "avatar", "cast", "download", "emailNotifications", "folders",
    "memories", "people", "purchase", "ratings", "sharedLinks", "tags",
}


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

    list_default_call = sc.call("list albums default", "list_all_albums", {})
    list_full_call = sc.call("list albums full", "list_all_albums", {"include_all_fields": True})
    check_list_projection(
        find_items(list_default_call),
        find_items(list_full_call),
        flag,
        "list_all_albums",
    )
    asset_list_default = sc.call("list assets default", "list_all_assets", {"page": 1, "size": 5})
    asset_list_full = sc.call("list assets full", "list_all_assets", {"page": 1, "size": 5, "include_all_fields": True})
    check_list_projection(
        find_items(asset_list_default),
        find_items(asset_list_full),
        flag,
        "list_all_assets",
    )

    # Create/update responses hardcode include_all_fields=ALLOW_ALL_AGGREGATE.
    created = as_dict(sc.call("create album response", "create_album", {
        "albumName": sc.fixture("projection-created"),
    }))
    created_id = str(created.get("id") or "")
    if created_id:
        sc.own(created_id)
        sc.call("delete projection created album", "delete_album_by_id", {"id": created_id})
    created_extra = set(created) - set(default_album)
    if flag:
        require(bool(created_extra),
                "create_album response was not expanded with ALLOW_ALL_AGGREGATE=true")
    else:
        require(not created_extra,
                f"ALLOW_ALL_AGGREGATE=false but create_album response leaked fields {sorted(created_extra)}")

    updated = as_dict(sc.call("update album response", "update_album", {
        "id": album, "description": sc.fixture("projection-updated"),
    }))
    require(bool(updated), "update_album response empty")
    updated_extra = set(updated) - set(default_album)
    if flag:
        require(bool(updated_extra),
                "update_album response was not expanded with ALLOW_ALL_AGGREGATE=true")
    else:
        require(not updated_extra,
                f"ALLOW_ALL_AGGREGATE=false but update_album response leaked fields {sorted(updated_extra)}")

    # update_my_preferences is a Create/Update tool: hardcoded gate + projection.
    pref_updated = as_dict(sc.call("update preferences response", "update_my_preferences", {"avatar_color": "blue"}))
    require(bool(pref_updated), "update_my_preferences response empty")
    pref_default = as_dict(sc.call("preferences default", "get_my_preferences", {}))
    pref_full = as_dict(sc.call("preferences full", "get_my_preferences", {"include_all_fields": True}))
    require(bool(pref_default), "get_my_preferences default projection is empty")
    require(set(pref_default) < set(pref_full),
            "get_my_preferences include_all_fields=True returned no additional preference groups")
    if flag:
        require(set(pref_full) <= set(pref_updated),
                "update_my_preferences response is missing full preference groups")
        require(bool(set(pref_updated) - COMMON_PREFERENCE_GROUPS),
                "update_my_preferences response was not expanded with ALLOW_ALL_AGGREGATE=true")
    else:
        leaked = set(pref_updated) - COMMON_PREFERENCE_GROUPS
        require(not leaked,
                f"ALLOW_ALL_AGGREGATE=false but update_my_preferences response leaked groups {sorted(leaked)}")
