"""Shared documentation search scopes; these never change stored lifecycle or approval."""

from typing import Literal, get_args

SearchStatus = Literal["current", "all", "active", "unverified", "proposed", "superseded", "retracted"]
DEFAULT_SEARCH_STATUS: SearchStatus = "current"
CURRENT_STATUSES = ("active", "unverified", "proposed")
SEARCH_STATUSES = get_args(SearchStatus)

