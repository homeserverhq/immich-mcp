"""Shared fixture helpers for audit contracts (not a contract module)."""

from __future__ import annotations

from typing import Any

from ..expect import first_id, png_b64
from ..harness import Scenario


def upload_asset(sc: Scenario, suffix: str = "asset", index: int = 0,
                 file_created_at: str = "2026-06-22T15:00:00+00:00",
                 filename: str | None = None) -> str:
    name = filename or f"{sc.fixture(suffix)}.png"
    call = sc.call(
        f"upload {suffix}",
        "upload_asset",
        {
            "base64_data": png_b64(index),
            "deviceAssetId": sc.fixture(suffix)[:120],
            "deviceId": "IMMICH-MCP-AUDIT",
            "fileCreatedAt": file_created_at,
            "fileModifiedAt": file_created_at,
            "filename": name,
        },
    )
    asset_id = first_id(call)
    sc.own(asset_id)
    sc.cleanup("delete_assets", {"ids": [asset_id], "force": True})
    return asset_id


def create_album(sc: Scenario, suffix: str = "album", name: str | None = None,
                 asset_ids: list[str] | None = None,
                 album_users: list[dict[str, Any]] | None = None) -> str:
    args: dict[str, Any] = {"albumName": name or sc.fixture(suffix)}
    if asset_ids:
        args["assetIds"] = asset_ids
    if album_users:
        args["albumUsers"] = album_users
    call = sc.call(f"create {suffix}", "create_album", args)
    album_id = first_id(call)
    sc.own(album_id)
    sc.cleanup("delete_album_by_id", {"id": album_id})
    return album_id


def create_person(sc: Scenario, suffix: str = "person", name: str | None = None) -> str:
    call = sc.call(
        f"create {suffix}",
        "create_person",
        {"name": name or sc.fixture(suffix), "birthDate": "1980-01-02"},
    )
    person_id = first_id(call)
    sc.own(person_id)
    sc.cleanup("delete_person_by_id", {"id": person_id})
    return person_id


def create_tag(sc: Scenario, suffix: str = "tag", name: str | None = None) -> str:
    call = sc.call("create tag", "create_tag", {"name": name or sc.fixture(suffix)})
    tag_id = first_id(call)
    sc.own(tag_id)
    sc.cleanup("delete_tag_by_id", {"id": tag_id})
    return tag_id
