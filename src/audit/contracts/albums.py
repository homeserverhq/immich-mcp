"""Album domain contracts."""

from __future__ import annotations

from ..expect import as_dict, check_keys_subset, require
from ..harness import Scenario, scenario
from ._helpers import create_album, upload_asset

ALBUM_TOOLS = [
    "list_all_albums", "get_album_by_id", "create_album", "update_album",
    "delete_album_by_id", "add_assets_to_album", "remove_assets_from_album",
    "share_album_with_users", "remove_user_from_album", "get_album_statistics",
    "list_album_map_markers", "list_assets_by_album",
]


@scenario("albums", "album_lifecycle", tools=ALBUM_TOOLS)
def album_lifecycle(sc: Scenario) -> None:
    asset = upload_asset(sc, "album-asset", 0)
    album = create_album(sc, "album", asset_ids=[asset])

    default = as_dict(sc.call("get album default", "get_album_by_id", {"id": album}))
    full = as_dict(sc.call("get album full", "get_album_by_id", {"id": album, "include_all_fields": True}))
    require(bool(default), "get_album_by_id default projection empty")
    check_keys_subset(default, full, "get_album_by_id")

    list_default = as_dict(sc.call("list albums default", "list_all_albums", {}))
    require(bool(list_default), "list_all_albums returned empty response")
    sc.call("list albums full", "list_all_albums", {"include_all_fields": True})

    sc.call("update album", "update_album", {"id": album, "description": f"{sc.prefix}-updated"})
    sc.call("remove asset from album", "remove_assets_from_album", {"id": album, "assetIds": [asset]})
    sc.call("add asset to album", "add_assets_to_album", {"id": album, "assetIds": [asset]})
    sc.call("list assets by album", "list_assets_by_album", {"albumId": album, "page": 1, "size": 10})
    sc.call("album map markers", "list_album_map_markers", {"id": album})
    sc.call("album statistics", "get_album_statistics", {})

    tenant = sc.run.adapter.tenant if sc.run.adapter else None
    if tenant and tenant.get("user_id"):
        user_id = str(tenant["user_id"])
        sc.call("share album with user", "share_album_with_users",
                {"id": album, "albumUsers": [user_id]})
        sc.call("remove user from album", "remove_user_from_album",
                {"id": album, "userId": user_id})
    else:
        sc.skip("share album with user", "share_album_with_users",
                "no disposable second user available (AUDIT_TENANT disabled or setup failed)")
        sc.skip("remove user from album", "remove_user_from_album",
                "no disposable second user available (AUDIT_TENANT disabled or setup failed)")

    sc.call("delete album", "delete_album_by_id", {"id": album})
    sc.expect_error("get deleted album", "get_album_by_id", {"id": album},
                    contains=("404", "not found", "not exist", "400"))
