"""Server and system configuration domain contracts."""

from __future__ import annotations

from ..expect import as_dict, check_keys_subset, require
from ..harness import Scenario, scenario

SERVER_TOOLS = [
    "get_server_ping", "get_server_version", "get_server_about",
    "get_server_config", "get_server_features", "get_server_statistics",
    "get_server_storage", "get_server_media_types", "get_server_version_check",
    "list_server_version_history", "get_server_apk_links",
    "get_system_config", "get_system_config_defaults",
    "get_storage_template_options",
]


@scenario("server", "server_and_system", tools=SERVER_TOOLS)
def server_and_system(sc: Scenario) -> None:
    for tool in (
        "get_server_ping", "get_server_version", "get_server_about",
        "get_server_config", "get_server_features", "get_server_statistics",
        "get_server_storage", "get_server_media_types", "get_server_version_check",
        "list_server_version_history", "get_server_apk_links",
        "get_system_config", "get_system_config_defaults",
        "get_storage_template_options",
    ):
        sc.call(tool, tool, {})

    default = as_dict(sc.call("version default projection", "get_server_version", {}))
    full = as_dict(sc.call("version full projection", "get_server_version", {"include_all_fields": True}))
    require(bool(default), "get_server_version returned empty default projection")
    check_keys_subset(default, full, "get_server_version")

    history = sc.call("version history full list", "list_server_version_history", {"include_all_fields": True})
    require(isinstance(history.data, dict), "list_server_version_history returned non-object")
