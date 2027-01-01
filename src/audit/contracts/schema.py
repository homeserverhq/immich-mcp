"""Schema/metadata-only contract checks (Section 6.8 A/D9)."""

from __future__ import annotations

import re
from typing import Any

from ..harness import Scenario, scenario
from ..mcp_client import AuditError

DATETIME_HINT = "ISO 8601 format (2026-06-22T15:00:00-04:00)."
DATE_HINT = "ISO 8601 date format (2026-06-22)."
DURATION_HINT = "ISO 8601 duration (e.g. PT45M)."

DATE_PARAMS = {
    ("update_asset", "dateTimeOriginal"): DATETIME_HINT,
    ("bulk_update_assets", "dateTimeOriginal"): DATETIME_HINT,
    ("create_memory", "memoryAt"): DATETIME_HINT,
    ("create_memory", "hideAt"): DATETIME_HINT,
    ("create_memory", "showAt"): DATETIME_HINT,
    ("create_memory", "seenAt"): DATETIME_HINT,
    ("update_memory", "memoryAt"): DATETIME_HINT,
    ("update_memory", "seenAt"): DATETIME_HINT,
    ("create_shared_link", "expiresAt"): DATETIME_HINT,
    ("update_shared_link", "expiresAt"): DATETIME_HINT,
    ("create_person", "birthDate"): DATE_HINT,
    ("update_person", "birthDate"): DATE_HINT,
    ("upload_asset", "fileCreatedAt"): DATETIME_HINT,
    ("upload_asset", "fileModifiedAt"): DATETIME_HINT,
    ("list_all_assets", "takenAfter"): DATETIME_HINT,
    ("list_all_assets", "takenBefore"): DATETIME_HINT,
    ("list_map_markers", "fileCreatedAfter"): DATETIME_HINT,
    ("list_map_markers", "fileCreatedBefore"): DATETIME_HINT,
    ("update_my_preferences", "purchase_hideBuyButtonUntil"): DATETIME_HINT,
}

PAGINATION_TOOLS = {
    "list_all_assets", "list_all_photos", "list_all_videos", "list_all_other",
    "list_assets_by_tag", "list_assets_by_album", "list_assets_by_people",
    "search_metadata", "search_smart",
}

NESTED_MODEL_TOOLS = {
    "update_asset_edits": "edits",
    "update_asset_metadata": "items",
}


def _prop(tool: dict[str, Any], name: str) -> dict[str, Any]:
    return ((tool.get("inputSchema") or {}).get("properties") or {}).get(name) or {}


def _schema_checks(sc: Scenario) -> None:
    tools = sc.run.client.tools()
    by_name = {str(t.get("name")): t for t in tools}
    names = sorted(by_name)

    def check(label: str, ok: bool, detail: str = "") -> None:
        sc._record(label, "", "PASS" if ok else "FAIL", detail)

    check("tool count is 135", len(tools) == 135, f"found {len(tools)}")
    check("tool names unique", len(names) == len(tools), "duplicate names found")
    check("tool names snake_case", all(re.fullmatch(r"[a-z][a-z0-9_]*", n) for n in names),
          f"invalid: {[n for n in names if not re.fullmatch(r'[a-z][a-z0-9_]*', n)]}")
    check("all tools have descriptions", all(str(t.get("description") or "").strip() for t in tools),
          f"missing: {[n for n, t in by_name.items() if not str(t.get('description') or '').strip()]}")
    check("all input schemas are objects",
          all((t.get("inputSchema") or {}).get("type") == "object" for t in tools), "")

    missing_param_desc: list[str] = []
    for name, tool in by_name.items():
        props = (tool.get("inputSchema") or {}).get("properties") or {}
        for prop, spec in props.items():
            if not str(spec.get("description") or "").strip():
                missing_param_desc.append(f"{name}.{prop}")
    check("all parameters have schema descriptions", not missing_param_desc,
          f"missing: {missing_param_desc[:20]}")

    missing_ann: list[str] = []
    for name, tool in by_name.items():
        ann = tool.get("annotations") or {}
        required = ("title", "readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint")
        missing = [k for k in required if k not in ann or ann[k] is None]
        if missing:
            missing_ann.append(f"{name}:{missing}")
        elif not isinstance(ann.get("title"), str) or not ann["title"].strip():
            missing_ann.append(f"{name}:empty-title")
    check("all annotations have five fields", not missing_ann, f"issues: {missing_ann[:20]}")

    conflicts: list[str] = []
    delete_like = (
        lambda n: n.startswith(("delete_", "remove_", "bulk_delete"))
        or n in {"dismiss_duplicate_group", "empty_trash"}
    )
    for name, tool in by_name.items():
        ann = tool.get("annotations") or {}
        if name.startswith("create_") and ann.get("idempotentHint") is True:
            conflicts.append(f"{name}:create-idempotent")
        destructive = (
            delete_like(name)
            or name.startswith("untag_")
            or name == "copy_asset"
        )
        if destructive and ann.get("destructiveHint") is not True:
            conflicts.append(f"{name}:destructive")
        if (
            delete_like(name)
            and ann.get("idempotentHint") is True
            and name not in {"delete_my_onboarding", "empty_trash"}
        ):
            conflicts.append(f"{name}:delete-idempotent")
        if name.startswith(("get_", "list_", "search_")) and ann.get("readOnlyHint") is not True:
            conflicts.append(f"{name}:readonly")
    check("annotation safety hints consistent", not conflicts, f"conflicts: {conflicts}")

    bad_dates: list[str] = []
    for (tool_name, param), hint in DATE_PARAMS.items():
        desc = str(_prop(by_name.get(tool_name, {}), param).get("description") or "")
        if hint not in desc:
            bad_dates.append(f"{tool_name}.{param}")
    check("canonical date/datetime hints on schema", not bad_dates,
          f"bad: {bad_dates}")
    # Duration parameters are API-native integer seconds, not ISO duration strings.
    duration_params: set[str] = set()
    duration_issues: list[str] = []
    for name, tool in by_name.items():
        props = (tool.get("inputSchema") or {}).get("properties") or {}
        for prop, spec in props.items():
            if "duration" not in prop.lower():
                continue
            duration_params.add(f"{name}.{prop}")
            desc = str(spec.get("description") or "")
            is_integer = spec.get("type") == "integer" or any(
                isinstance(variant, dict) and variant.get("type") == "integer"
                for variant in (spec.get("anyOf") or [])
            )
            if not is_integer:
                duration_issues.append(f"{name}.{prop}:type={spec.get('type')}")
            if "seconds" not in desc.lower():
                duration_issues.append(f"{name}.{prop}:description-missing-seconds")
            if DURATION_HINT in desc:
                duration_issues.append(f"{name}.{prop}:iso-duration-hint")
    expected_duration = {
        "upload_asset.duration",
        "update_my_preferences.memories_duration",
    }
    missing_duration = sorted(expected_duration - duration_params)
    if missing_duration:
        duration_issues.append(f"missing expected duration params: {missing_duration}")
    check("duration parameters are API-native integer seconds", not duration_issues,
          f"issues: {duration_issues}")

    bad_pagination: list[str] = []
    for name in PAGINATION_TOOLS:
        props = (by_name.get(name, {}).get("inputSchema") or {}).get("properties") or {}
        if "page" in props:
            if props["page"].get("type") != "integer" or props["page"].get("default") != 1:
                bad_pagination.append(f"{name}.page")
        elif name != "search_random":
            bad_pagination.append(f"{name}.page-missing")
        size = props.get("size") or {}
        if size.get("type") != "integer" or not isinstance(size.get("default"), int):
            bad_pagination.append(f"{name}.size")
    check("pagination fields present with integer defaults", not bad_pagination,
          f"bad: {bad_pagination}")

    gate_phrase = "honored only when ALLOW_ALL_AGGREGATE=true"
    bad_gate: list[str] = []
    over_gate: list[str] = []
    for name, tool in by_name.items():
        props = (tool.get("inputSchema") or {}).get("properties") or {}
        if name.startswith("list_"):
            spec = props.get("include_all_fields") or {}
            if not spec:
                bad_gate.append(f"{name}:missing-param")
                continue
            if spec.get("type") != "boolean" or spec.get("default") is not False:
                bad_gate.append(f"{name}:param")
            if gate_phrase not in str(spec.get("description") or ""):
                bad_gate.append(f"{name}:param-doc")
        elif "include_all_fields" in props:
            if name.startswith(("create_", "update_", "delete_", "remove_", "upload_")):
                continue
            spec = props["include_all_fields"]
            if spec.get("type") != "boolean" or spec.get("default") is not False:
                bad_gate.append(f"{name}:param")
            if gate_phrase in str(spec.get("description") or ""):
                over_gate.append(f"{name}:param-doc")
    check("aggregate list gate documented and gated", not bad_gate,
          f"bad: {bad_gate}")
    check("non-list tools do not apply aggregate gate", not over_gate,
          f"over-gated: {over_gate}")

    exposed: list[str] = []
    for name, tool in by_name.items():
        if name.startswith(("create_", "update_", "delete_", "remove_", "untag_")):
            props = (tool.get("inputSchema") or {}).get("properties") or {}
            if "include_all_fields" in props:
                exposed.append(name)
    check("create/update/delete do not expose include_all_fields", not exposed,
          f"exposed: {exposed}")

    update_missing_id: list[str] = []
    for name, tool in by_name.items():
        if not name.startswith("update_") or name in ("update_my_user", "update_my_preferences"):
            continue
        required = (tool.get("inputSchema") or {}).get("required") or []
        if "id" not in required:
            update_missing_id.append(name)
    check("update tools require target id", not update_missing_id,
          f"missing id: {update_missing_id}")

    nested_issues: list[str] = []
    for name, prop_name in NESTED_MODEL_TOOLS.items():
        spec = _prop(by_name.get(name, {}), prop_name)
        item_schema = spec.get("items") or {}
        props = item_schema.get("properties") or {}
        if not props:
            nested_issues.append(f"{name}.{prop_name}:no-props")
        for p, p_spec in props.items():
            if not str(p_spec.get("description") or "").strip():
                nested_issues.append(f"{name}.{prop_name}.{p}:no-desc")
    check("nested model fields have descriptions", not nested_issues,
          f"issues: {nested_issues}")


@scenario("schema", "metadata_contract", tools=[])
def metadata_contract(sc: Scenario) -> None:
    _schema_checks(sc)
