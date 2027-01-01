"""Partner domain contracts."""

from __future__ import annotations

from ..harness import Scenario, scenario

PARTNER_TOOLS = [
    "list_all_partners", "create_partner", "update_partner", "delete_partner_by_id",
]


@scenario("partners", "partner_lifecycle", tools=PARTNER_TOOLS)
def partner_lifecycle(sc: Scenario) -> None:
    adapter = sc.run.adapter
    tenant = adapter.tenant if adapter else None
    sc.call("list partners", "list_all_partners", {"direction": "shared-by"})
    if not tenant or not tenant.get("user_id"):
        sc.skip("create partner", "create_partner",
                "no disposable second user available (AUDIT_TENANT disabled or setup failed)")
        sc.skip("update partner", "update_partner",
                "no disposable second user available (AUDIT_TENANT disabled or setup failed)")
        sc.skip("delete partner", "delete_partner_by_id",
                "no disposable second user available (AUDIT_TENANT disabled or setup failed)")
        return
    user_id = str(tenant["user_id"])
    sc.call("create partner", "create_partner", {"sharedWithId": user_id})
    sc.call("list partners after create", "list_all_partners", {"direction": "shared-by"})
    # The recipient (second user) updates the inTimeline setting for the
    # sharer (our own admin user), targeting the sharer's own user id.
    own_id = str(adapter.own_user_id)
    sc.allow(own_id)
    sc.call("update partner", "update_partner", {"id": own_id, "inTimeline": True},
            account="tenant")
    sc.call("delete partner", "delete_partner_by_id", {"id": user_id})
