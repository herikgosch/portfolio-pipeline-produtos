from __future__ import annotations

from datetime import datetime

from portfolio_pipeline_produtos.models import SourceRecord
from portfolio_pipeline_produtos.validation import quarantine_source_duplicates


def record(identifier: str, row: int) -> SourceRecord:
    return SourceRecord(
        source="core",
        source_id=identifier,
        normalized_id=identifier.replace("-", ""),
        row_number=row,
        updated_at=datetime(2026, 1, 1),
        values={"product_name": "Produto"},
    )


def test_unique_records_remain_valid():
    valid, quarantine = quarantine_source_duplicates([record("A001", 2), record("A002", 3)])
    assert len(valid) == 2
    assert not quarantine


def test_exact_duplicate_is_quarantined():
    valid, quarantine = quarantine_source_duplicates([record("A001", 2), record("A001", 3)])
    assert not valid
    assert len(quarantine) == 2


def test_normalized_collision_is_quarantined():
    valid, quarantine = quarantine_source_duplicates([record("A-001", 2), record("A001", 3)])
    assert not valid
    assert {item.category for item in quarantine} == {"duplicate_or_ambiguous_key"}


def test_duplicate_order_is_deterministic():
    _, first = quarantine_source_duplicates([record("A001", 9), record("A001", 3)])
    _, second = quarantine_source_duplicates([record("A001", 3), record("A001", 9)])
    assert first == second
