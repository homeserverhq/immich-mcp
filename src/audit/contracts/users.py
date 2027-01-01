"""User and account domain contracts."""

from __future__ import annotations

import os

from ..expect import as_dict, first_id, require
from ..harness import Scenario, scenario

USER_TOOLS = [
    "list_all_users", "get_user_by_id", "get_my_user_info", "update_my_user",
    "get_my_preferences", "update_my_preferences", "get_user_profile_image_url",
    "delete_my_onboarding", "create_user", "delete_user",
]


@scenario("users", "user_account_lifecycle", tools=USER_TOOLS)
def user_account_lifecycle(sc: Scenario) -> None:
    adapter = sc.run.adapter
    me = sc.call("get my user info", "get_my_user_info", {})
    my_id = first_id(me)
    sc.own(my_id)
    sc.allow(my_id)

    sc.call("list all users", "list_all_users", {})
    sc.call("get user by id", "get_user_by_id", {"id": my_id})
    sc.call("get my preferences", "get_my_preferences", {})
    sc.call("get my preferences full", "get_my_preferences", {"include_all_fields": True})
    sc.call("update my preferences", "update_my_preferences", {"avatar_color": "blue"})
    sc.call("get user profile image url", "get_user_profile_image_url", {"id": my_id})

    profile = as_dict(me)
    my_name = str(profile.get("name") or "")
    if my_name:
        sc.call("update my user name", "update_my_user", {"name": my_name})
    else:
        sc.call("update my user name", "update_my_user", {"name": sc.fixture("admin")})

    url_call = sc.call("profile image url", "get_user_profile_image_url", {"id": my_id})
    public_url = (os.getenv("IMMICH_PUBLIC_URL") or os.getenv("IMMICH_BASE_URL") or "").rstrip("/")
    if public_url:
        url = str(as_dict(url_call).get("url", ""))
        require(url.startswith(public_url + "/"),
                f"profile image URL '{url}' does not start with IMMICH_PUBLIC_URL")

    sc.call("delete my onboarding", "delete_my_onboarding", {})
    sc.call("delete my onboarding repeat (idempotent no-op)", "delete_my_onboarding", {})

    created = sc.call("create disposable user", "create_user", {
        "email": f"{sc.fixture('user').lower()}@example.test",
        "password": "AuditPass123!",
        "name": sc.fixture("user"),
    })
    user_id = first_id(created)
    sc.own(user_id)
    sc.call("get disposable user", "get_user_by_id", {"id": user_id})
    sc.call("delete disposable user", "delete_user", {"id": user_id})
    sc.expect_error("get deleted user", "get_user_by_id", {"id": user_id},
                    contains=("404", "not found", "not exist", "400"))
