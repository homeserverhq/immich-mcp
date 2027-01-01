"""Activity domain contracts."""

from __future__ import annotations

from ..expect import first_id
from ..harness import Scenario, scenario
from ._helpers import create_album

ACTIVITY_TOOLS = [
    "list_all_activities", "get_activity_statistics", "create_activity",
    "delete_activity_by_id",
]


@scenario("activities", "activity_lifecycle", tools=ACTIVITY_TOOLS)
def activity_lifecycle(sc: Scenario) -> None:
    album = create_album(sc, "activity-album")
    sc.call("list activities", "list_all_activities", {"albumId": album})
    sc.call("activity statistics", "get_activity_statistics", {"albumId": album})
    created = sc.call("create activity", "create_activity", {
        "albumId": album,
        "type": "comment",
        "comment": sc.fixture("comment"),
    })
    activity_id = first_id(created)
    sc.own(activity_id)
    sc.cleanup("delete_activity_by_id", {"id": activity_id})
    sc.call("list activities after create", "list_all_activities", {"albumId": album})
    sc.call("delete activity", "delete_activity_by_id", {"id": activity_id})
    # Verify deletion: list must no longer contain the created activity.
    after = sc.call("list activities after delete", "list_all_activities", {"albumId": album})
    raw = after.text
    if activity_id:
        if not after.is_error:
            assert activity_id not in raw, f"activity {activity_id} still listed after delete"
