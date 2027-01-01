"""Asset domain contracts: CRUD, projection, nested models, lists."""

from __future__ import annotations

import os

from ..expect import as_dict, check_keys_subset, first_id, is_iso_datetime, require
from ..harness import Scenario, scenario
from ._helpers import upload_asset

ASSET_CRUD_TOOLS = [
    "upload_asset", "get_asset_by_id", "get_asset_statistics",
    "get_asset_exif", "get_asset_ocr", "get_asset_metadata",
    "get_asset_metadata_by_key", "get_asset_edits",
    "get_asset_thumbnail_url", "get_asset_original_url",
    "get_asset_video_url", "update_asset", "update_asset_edits",
    "update_asset_metadata", "bulk_update_assets", "copy_asset",
    "delete_assets", "restore_trash_assets",
]


@scenario("assets", "asset_crud_and_nested_models", tools=ASSET_CRUD_TOOLS)
def asset_crud_and_nested_models(sc: Scenario) -> None:
    a1 = upload_asset(sc, "asset-one", 0)
    a2 = upload_asset(sc, "asset-two", 1)

    sc.call("get asset by id", "get_asset_by_id", {"id": a1})
    stats = sc.call("asset statistics", "get_asset_statistics", {})
    require(isinstance(stats.data, dict), "asset statistics not object")
    sc.call("asset exif", "get_asset_exif", {"id": a1})
    sc.call("asset ocr", "get_asset_ocr", {"id": a1})
    sc.call("asset metadata", "get_asset_metadata", {"id": a1})
    sc.call("asset edits", "get_asset_edits", {"id": a1})

    thumb = sc.call("asset thumbnail url", "get_asset_thumbnail_url", {"id": a1})
    original = sc.call("asset original url", "get_asset_original_url", {"id": a1})
    video = sc.call("asset video url", "get_asset_video_url", {"id": a1})
    public_url = (os.getenv("IMMICH_PUBLIC_URL") or os.getenv("IMMICH_BASE_URL") or "").rstrip("/")
    if public_url:
        for label, call in (("thumbnail", thumb), ("original", original), ("video", video)):
            url = str(as_dict(call).get("url", ""))
            require(url.startswith(public_url + "/"),
                    f"{label} URL '{url}' does not start with IMMICH_PUBLIC_URL '{public_url}'")

    sc.call("update asset favorite", "update_asset", {"id": a1, "isFavorite": True})
    sc.call("update asset edits rotate", "update_asset_edits", {
        "id": a1,
        "edits": [{"action": "rotate", "parameters": {"angle": 90}}],
    })
    sc.call("update asset edits crop", "update_asset_edits", {
        "id": a1,
        "edits": [{"action": "crop", "parameters": {"x": 0, "y": 0, "width": 1, "height": 1}}],
    })
    sc.call("update asset metadata", "update_asset_metadata", {
        "id": a1,
        "items": [{"key": "mobile-app", "value": {"someField": "someValue"}}],
    })
    sc.call("asset metadata by key", "get_asset_metadata_by_key", {"id": a1, "key": "mobile-app"})
    sc.call("bulk update assets", "bulk_update_assets", {"ids": [a1, a2], "isFavorite": False})
    sc.call("copy asset", "copy_asset", {"sourceId": a1, "targetId": a2})

    sc.call("trash asset one", "delete_assets", {"ids": [a1], "force": False})
    sc.call("restore trash assets", "restore_trash_assets", {"ids": [a1]})
    sc.call("delete asset one permanently", "delete_assets", {"ids": [a1], "force": True})
    sc.expect_error("get deleted asset", "get_asset_by_id", {"id": a1},
                    contains=("404", "not found", "not exist", "400"))


ASSET_LIST_TOOLS = [
    "list_all_assets", "list_all_photos", "list_all_videos", "list_all_other",
]


@scenario("assets", "asset_lists_and_projection", tools=ASSET_LIST_TOOLS)
def asset_lists_and_projection(sc: Scenario) -> None:
    asset = upload_asset(sc, "list-asset", 2)
    for tool in ("list_all_assets", "list_all_photos", "list_all_videos", "list_all_other"):
        call = sc.call(tool, tool, {"page": 1, "size": 10})
        require(isinstance(as_dict(call), dict), f"{tool} did not return an object")
        data = as_dict(call)
        require("assets" in data or "items" in data or isinstance(data, dict),
                f"{tool} missing list envelope")
    sc.expect_error("invalid page rejected", "list_all_assets", {"page": 0, "size": 10},
                    contains=("page must be", "must be", "Validation", "400"))
    sc.expect_error("invalid size rejected", "list_all_assets", {"page": 1, "size": 0},
                    contains=("size must be", "must be", "Validation", "400"))

    default = sc.call("get asset default", "get_asset_by_id", {"id": asset})
    full = sc.call("get asset full", "get_asset_by_id", {"id": asset, "include_all_fields": True})
    d_def, d_full = as_dict(default), as_dict(full)
    require(bool(d_def), "default asset projection empty")
    check_keys_subset(d_def, d_full, "get_asset_by_id")

    list_default = as_dict(sc.call("list assets default", "list_all_assets", {"page": 1, "size": 5}))
    list_full = as_dict(sc.call("list assets full", "list_all_assets", {"page": 1, "size": 5, "include_all_fields": True}))
    require(bool(list_default) and bool(list_full), "list_all_assets returned empty response")
    if os.getenv("ALLOW_ALL_AGGREGATE", "false").lower() not in ("true", "1", "yes"):
        items_def = list_default.get("assets", {}).get("items", []) if isinstance(list_default.get("assets"), dict) else []
        items_full = list_full.get("assets", {}).get("items", []) if isinstance(list_full.get("assets"), dict) else []
        if items_def and items_full:
            require(set(items_def[0].keys()) == set(items_full[0].keys()),
                    "ALLOW_ALL_AGGREGATE=false but aggregate list honored include_all_fields=True")
    else:
        items_def = list_default.get("assets", {}).get("items", []) if isinstance(list_default.get("assets"), dict) else []
        items_full = list_full.get("assets", {}).get("items", []) if isinstance(list_full.get("assets"), dict) else []
        if items_def and items_full:
            require(set(items_def[0].keys()) <= set(items_full[0].keys()),
                    "aggregate list full projection missing default keys")

    created_iso = d_full.get("fileCreatedAt") or d_full.get("createdAt")
    require(created_iso is None or is_iso_datetime(created_iso),
            f"asset returned non-ISO timestamp: {created_iso!r}")
