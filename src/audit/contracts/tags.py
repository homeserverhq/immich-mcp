"""Tag domain contracts and nested-parameter coverage."""

from __future__ import annotations

from ..expect import as_dict, extract_id, find_items, require
from ..harness import Scenario, scenario
from ._helpers import create_tag, upload_asset

TAG_TOOLS = [
    "list_all_tags", "get_tag_by_id", "create_tag", "update_tag",
    "delete_tag_by_id", "upsert_tags", "tag_assets", "tag_assets_by_tag",
    "untag_assets", "list_assets_by_tag",
]


@scenario("tags", "tag_lifecycle_and_assets", tools=TAG_TOOLS)
def tag_lifecycle_and_assets(sc: Scenario) -> None:
    asset = upload_asset(sc, "tag-asset", 1)
    tag = create_tag(sc, "tag")

    sc.call("list tags", "list_all_tags", {})
    sc.call("get tag by id", "get_tag_by_id", {"id": tag})
    sc.call("update tag", "update_tag", {"id": tag, "color": "#FF0000"})

    sc.call("tag assets", "tag_assets", {"assetIds": [asset], "tagIds": [tag]})
    sc.call("tag assets by tag", "tag_assets_by_tag", {"id": tag, "assetIds": [asset]})
    sc.call("list assets by tag", "list_assets_by_tag", {"tagId": tag, "page": 1, "size": 10})
    sc.call("untag assets", "untag_assets", {"id": tag, "assetIds": [asset]})

    upserted = sc.call("upsert tags", "upsert_tags", {"tags": [sc.fixture("upsert")]})
    upsert_data = upserted.data
    if isinstance(upsert_data, dict):
        entries = find_items(upserted, fields=("items", "results", "tags"))
    else:
        entries = upsert_data if isinstance(upsert_data, list) else []
    for entry in entries:
        tag_id = extract_id(entry)
        if tag_id:
            sc.own(tag_id)
            sc.cleanup("delete_tag_by_id", {"id": tag_id})

    sc.call("delete tag", "delete_tag_by_id", {"id": tag})
    sc.expect_error("get deleted tag", "get_tag_by_id", {"id": tag},
                    contains=("404", "not found", "not exist", "400"))
