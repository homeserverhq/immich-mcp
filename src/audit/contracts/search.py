"""Search domain contracts."""

from __future__ import annotations

from ..expect import as_dict, require
from ..harness import Scenario, scenario
from ._helpers import create_person, upload_asset

SEARCH_TOOLS = [
    "search_metadata", "search_smart", "search_random", "search_suggestions",
    "search_explore", "search_cities", "search_person", "search_places",
    "list_assets_by_people",
]


@scenario("search", "search_tools_and_errors", tools=SEARCH_TOOLS)
def search_tools_and_errors(sc: Scenario) -> None:
    asset = upload_asset(sc, "search-asset", 0, filename=f"{sc.fixture('search-file')}.png")
    person = create_person(sc, "search-person")

    sc.call("search metadata default", "search_metadata", {"page": 1, "size": 10})
    sc.call("search metadata full", "search_metadata", {"page": 1, "size": 10, "include_all_fields": True})
    sc.call("search metadata by original filename", "search_metadata", {
        "originalFileName": f"{sc.fixture('search-file')}.png",
        "page": 1, "size": 10,
    })
    sc.call("search smart", "search_smart", {"query": "test", "page": 1, "size": 10})
    sc.call("search random", "search_random", {"size": 5})
    sc.call("search suggestions", "search_suggestions", {"type": "country", "query": "a"})
    sc.call("search explore", "search_explore", {})
    sc.call("search cities", "search_cities", {})
    sc.call("search person", "search_person", {"name": sc.fixture("search-person"), "withHidden": True})
    sc.call("search places", "search_places", {"name": "New York"})
    sc.call("list assets by people", "list_assets_by_people", {
        "personIds": [person], "page": 1, "size": 10,
    })
    sc.expect_error("search metadata invalid page", "search_metadata", {"page": 0, "size": 10},
                    contains=("page must be", "must be", "Validation", "400"))
    sc.expect_error("search metadata invalid size", "search_metadata", {"page": 1, "size": 5000},
                    contains=("size must be", "must be", "Validation", "400"))
    require(bool(asset), "search fixture asset missing")
