"""Cross-user isolation contract using a disposable second user."""

from __future__ import annotations

from ..expect import as_dict, first_id, require
from ..harness import Scenario, scenario
from ._helpers import create_album, upload_asset

ISOLATION_TOOLS = [
    "create_album", "list_all_albums", "get_album_by_id", "get_my_user_info",
    "delete_album_by_id",
]


@scenario("isolation", "disposable_second_user_isolation", tools=ISOLATION_TOOLS)
def disposable_second_user_isolation(sc: Scenario) -> None:
    if "tenant" not in sc.run.clients:
        sc.skip("second-user isolation", "get_my_user_info",
                "no disposable second user available (AUDIT_TENANT disabled or setup failed)")
        return

    asset = upload_asset(sc, "isolation-asset", 1)
    album = create_album(sc, "isolation-album", asset_ids=[asset])

    tenant_me = sc.call("tenant identity", "get_my_user_info", {}, account="tenant")
    tenant_id = first_id(tenant_me)
    require(tenant_id and tenant_id != (sc.run.adapter.own_user_id if sc.run.adapter else ""),
            "tenant identity is not a distinct user")

    listing = sc.call("tenant lists albums", "list_all_albums", {}, account="tenant")
    items = []
    data = as_dict(listing)
    raw_albums = data.get("albums")
    if isinstance(raw_albums, list):
        items = raw_albums
    elif isinstance(data.get("items"), list):
        items = data["items"]
    ids = {str(item.get("id")) for item in items if isinstance(item, dict)}
    require(album not in ids, "tenant can list another user's album")

    sc.expect_error("tenant cannot read owner album", "get_album_by_id",
                    {"id": album}, account="tenant",
                    contains=("404", "not found", "not exist", "400", "forbidden", "403"))

    tenant_album = sc.call("tenant creates own album", "create_album",
                           {"albumName": sc.fixture("tenant-album")}, account="tenant")
    tenant_album_id = first_id(tenant_album)
    sc.own(tenant_album_id)
    sc.cleanup("delete_album_by_id", {"id": tenant_album_id})
    sc.call("tenant deletes own album", "delete_album_by_id",
            {"id": tenant_album_id}, account="tenant")
