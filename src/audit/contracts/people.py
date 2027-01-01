"""People and face domain contracts."""

from __future__ import annotations

from ..expect import as_dict, extract_id, find_items, first_id, items, require
from ..harness import Scenario, scenario
from ._helpers import create_person, upload_asset

PEOPLE_TOOLS = [
    "list_all_people", "get_person_by_id", "create_person", "update_person",
    "delete_person_by_id", "merge_people", "get_person_statistics",
    "get_person_thumbnail_url", "list_faces_by_asset", "create_face",
    "reassign_face", "delete_face",
]


@scenario("people", "people_faces_lifecycle", tools=PEOPLE_TOOLS)
def people_faces_lifecycle(sc: Scenario) -> None:
    asset = upload_asset(sc, "face-asset", 2)
    person_a = create_person(sc, "person-a")
    person_b = create_person(sc, "person-b")

    sc.call("list people", "list_all_people", {})
    sc.call("get person by id", "get_person_by_id", {"id": person_a})
    sc.call("update person", "update_person", {"id": person_a, "isFavorite": True})
    sc.call("person statistics", "get_person_statistics", {"id": person_a})
    sc.call("person thumbnail url", "get_person_thumbnail_url", {"id": person_a})

    face_call = sc.call("create face", "create_face", {
        "assetId": asset, "personId": person_a,
        "x": 0, "y": 0, "width": 1, "height": 1,
        "imageWidth": 1, "imageHeight": 1,
    })
    face_id = extract_id(face_call.data)
    if face_id:
        sc.own(face_id)
        sc.cleanup("delete_face", {"id": face_id, "force": True})

    faces = sc.call("list faces by asset", "list_faces_by_asset", {"id": asset})
    sc.call("reassign face", "reassign_face", {"assetId": asset, "personId": person_b})
    if not face_id:
        face_entries = items(faces) if "items" in as_dict(faces) else []
        if not face_entries:
            try:
                face_entries = find_items(faces, fields=("items", "faces", "results"))
            except Exception:
                face_entries = []
        if face_entries and isinstance(face_entries[0], dict):
            face_id = str(face_entries[0].get("id") or "")
            if face_id:
                sc.own(face_id)
                sc.cleanup("delete_face", {"id": face_id, "force": True})
    if face_id:
        sc.call("delete face", "delete_face", {"id": face_id, "force": True})

    sc.call("merge people", "merge_people", {"id": person_a, "mergeIds": [person_b]})
    sc.call("delete person", "delete_person_by_id", {"id": person_a})
    sc.expect_error("get deleted person", "get_person_by_id", {"id": person_a},
                    contains=("404", "not found", "not exist", "400"))
