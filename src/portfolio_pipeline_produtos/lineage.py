from __future__ import annotations

from .models import LineageEntry


def sort_lineage(entries: list[LineageEntry]) -> tuple[LineageEntry, ...]:
    return tuple(sorted(entries, key=lambda item: (item.master_product_id, item.canonical_field)))


def selected_contributions(entries: tuple[LineageEntry, ...]) -> dict[str, int]:
    result: dict[str, int] = {}
    for entry in entries:
        if entry.selected_source:
            result[entry.selected_source] = result.get(entry.selected_source, 0) + 1
    return result

