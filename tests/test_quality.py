from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from portfolio_pipeline_produtos.models import ConflictRecord, MatchGroup, SourceRecord
from portfolio_pipeline_produtos.quality import build_master, completeness_score


REQUIRED = ("product_name", "category", "unit", "sales_enabled")


def group(count=1):
    records = tuple(
        SourceRecord(
            source=("core", "commercial", "logistics")[index],
            source_id=f"A00{index + 1}",
            normalized_id=f"A00{index + 1}",
            row_number=2,
            updated_at=datetime(2026, 1, index + 1),
            values={},
        )
        for index in range(count)
    )
    return MatchGroup("A001", "A001", records, "single_source" if count == 1 else "exact", False)


def values(**overrides):
    base = {"product_name": "Produto", "category": "Casa", "unit": "UN", "sales_enabled": True}
    base.update(overrides)
    return base


def test_completeness_100():
    assert completeness_score(values(), REQUIRED) == Decimal("100.00")


def test_completeness_0():
    assert completeness_score({field: None for field in REQUIRED}, REQUIRED) == Decimal("0.00")


def test_completeness_equal_weights():
    assert completeness_score(values(category=None), REQUIRED) == Decimal("75.00")


def test_complete_multi_source_is_published():
    master, quarantine = build_master(group(2), values(), [], REQUIRED)
    assert master.record_status == "published"
    assert quarantine is None


def test_single_source_is_published_with_warning():
    master, _ = build_master(group(1), values(), [], REQUIRED)
    assert master.record_status == "published_with_warning"
    assert "single_source" in master.warnings


def test_missing_required_is_warning_not_hidden():
    master, _ = build_master(group(2), values(category=None), [], REQUIRED)
    assert master.completeness_score == Decimal("75.00")
    assert master.record_status == "published_with_warning"


def test_resolved_conflict_is_warning():
    conflict = ConflictRecord(
        "A001", "brand", ("A", "B"), ("core", "commercial"), "warning",
        "first_non_empty", None, "resolved_by_precedence", "A", True
    )
    master, _ = build_master(group(2), values(), [conflict], REQUIRED)
    assert master.record_status == "published_with_warning"


def test_critical_unresolved_conflict_is_quarantined():
    conflict = ConflictRecord(
        "A001", "unit", ("UN", "CX"), ("core", "logistics"), "critical",
        "require_consensus", None, "unresolved_conflict", None, False
    )
    master, quarantine = build_master(group(2), values(unit=None), [conflict], REQUIRED)
    assert master.record_status == "quarantined"
    assert quarantine and quarantine.category == "critical_conflict"


def test_conflict_does_not_change_completeness_formula():
    conflict = ConflictRecord(
        "A001", "brand", ("A", "B"), ("core", "commercial"), "warning",
        "first_non_empty", None, "resolved_by_precedence", "A", True
    )
    master, _ = build_master(group(2), values(), [conflict], REQUIRED)
    assert master.completeness_score == Decimal("100.00")

