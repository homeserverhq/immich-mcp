"""Shared link domain contracts."""

from __future__ import annotations

import os

from ..expect import as_dict, first_id, require
from ..harness import Scenario, scenario
from ._helpers import upload_asset

SHARE_TOOLS = [
    "list_all_shared_links", "get_shared_link_by_id", "create_shared_link",
    "update_shared_link", "delete_shared_link_by_id",
    "add_assets_to_shared_link", "remove_assets_from_shared_link",
]


@scenario("shared_links", "shared_link_lifecycle", tools=SHARE_TOOLS)
def shared_link_lifecycle(sc: Scenario) -> None:
    asset = upload_asset(sc, "share-asset", 0)
    created = sc.call("create shared link", "create_shared_link", {
        "type": "INDIVIDUAL",
        "assetIds": [asset],
        "description": sc.fixture("link"),
    })
    link_id = first_id(created)
    sc.own(link_id)
    sc.cleanup("delete_shared_link_by_id", {"id": link_id})

    sc.call("list shared links", "list_all_shared_links", {})
    detail = sc.call("get shared link by id", "get_shared_link_by_id", {"id": link_id})
    data = as_dict(detail)
    public_url = (os.getenv("IMMICH_PUBLIC_URL") or os.getenv("IMMICH_BASE_URL") or "").rstrip("/")
    if public_url:
        link_url = str(data.get("sharedLinkUrl", ""))
        require(link_url.startswith(public_url + "/"),
                f"sharedLinkUrl '{link_url}' does not start with IMMICH_PUBLIC_URL")
    sc.call("update shared link", "update_shared_link", {"id": link_id, "description": sc.fixture("link-updated")})
    sc.call("add asset to shared link", "add_assets_to_shared_link", {"id": link_id, "assetIds": [asset]})
    sc.call("remove asset from shared link", "remove_assets_from_shared_link", {"id": link_id, "assetIds": [asset]})
    sc.call("delete shared link", "delete_shared_link_by_id", {"id": link_id})
    sc.expect_error("get deleted shared link", "get_shared_link_by_id", {"id": link_id},
                    contains=("404", "not found", "not exist", "400"))
