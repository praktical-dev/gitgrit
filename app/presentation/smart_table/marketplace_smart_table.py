from __future__ import annotations

from app.domain import importance
from app.presentation.filter_search.filter_value import FilterValue
from app.presentation.filter_search.marketplace_filter_search import MarketplaceFilterSearch
from app.presentation.smart_table.group_option import GroupOption
from app.presentation.smart_table.smart_table import SmartTable
from app.presentation.smart_table.sort_option import SortOption


class MarketplaceSmartTable:
    """The Marketplace's table of standards: sorted by name, importance, whether
    the workspace has it, author, version or when last published; grouped by
    importance, framework, label, author or whether it is installed (a standard
    with two labels shows under both)."""

    @classmethod
    def build(cls) -> SmartTable:
        return SmartTable(
            sorts=(
                SortOption("name", "Name"),
                SortOption("importance", "Importance", numeric=True),
                SortOption("status", "Installed (not yet first)", numeric=True),
                SortOption("author", "Author"),
                SortOption("version", "Version", numeric=True, descending=True),
                SortOption("updated", "Last published", numeric=True, descending=True),
            ),
            groups=(
                GroupOption(
                    "importance", "Importance", empty_label="",
                    values=tuple(FilterValue(value, label) for value, label in importance.choices()),
                ),
                GroupOption("framework", "Framework", empty_label="No framework"),
                GroupOption("label", "Label", empty_label="No label"),
                GroupOption("author", "Author", empty_label="No author"),
                GroupOption(
                    "status", "Installed", empty_label="",
                    values=tuple(FilterValue(v.value, v.label) for v in MarketplaceFilterSearch.STATUSES),
                ),
            ),
            default_sort="name",
            default_group="",
            noun="standard",
            noun_plural="standards",
        )
