from __future__ import annotations

from datetime import datetime

from portfolio_pipeline_produtos.lineage import selected_contributions, sort_lineage
from portfolio_pipeline_produtos.models import LineageEntry


def entry(master: str, field: str, source: str | None):
    return LineageEntry(
        master,
        field,
        "value",
        source,
        ("value",),
        (source,) if source else (),
        (datetime(2026, 1, 1),) if source else (),
        "first_non_empty",
        "first_non_empty",
        None,
        False,
        "selected" if source else "missing_optional",
        "reason",
    )


def test_lineage_sorting():
    result = sort_lineage([entry("B", "unit", "core"), entry("A", "brand", "commercial")])
    assert [(item.master_product_id, item.canonical_field) for item in result] == [
        ("A", "brand"),
        ("B", "unit"),
    ]


def test_selected_contributions():
    result = selected_contributions(
        (entry("A", "brand", "core"), entry("A", "unit", "core"), entry("A", "barcode", "commercial"))
    )
    assert result == {"core": 2, "commercial": 1}


def test_missing_value_does_not_contribute():
    assert selected_contributions((entry("A", "brand", None),)) == {}


def test_demo_lineage_has_every_master_field(pipeline_result):
    assert len(pipeline_result.lineage) == len(pipeline_result.masters) * 13


def test_demo_lineage_contains_tolerance_resolution(pipeline_result):
    assert any(
        item.resolution_status == "resolved_within_tolerance"
        for item in pipeline_result.lineage
    )


def test_demo_lineage_contains_unresolved_conflict(pipeline_result):
    assert any(
        item.resolution_status == "unresolved_conflict"
        for item in pipeline_result.lineage
    )

