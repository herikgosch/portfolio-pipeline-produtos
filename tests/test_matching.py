from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from pathlib import Path

from portfolio_pipeline_produtos.matching import build_match_groups
from portfolio_pipeline_produtos.models import AliasRule, SourceContract, SourceRecord


def contract(source: str, allow_single: bool = True) -> SourceContract:
    return SourceContract(
        source_id=source,
        public_name=source,
        file=Path("source.xlsx"),
        sheet="Data",
        primary_key="id",
        required_headers=("id",),
        optional_headers=(),
        extra_columns="warn",
        allow_single_source=allow_single,
        minimum_acceptance_rate=Decimal("0"),
        columns=(),
    )


def record(source: str, source_id: str, normalized: str | None = None) -> SourceRecord:
    return SourceRecord(
        source=source,
        source_id=source_id,
        normalized_id=normalized or source_id,
        row_number=2,
        updated_at=datetime(2026, 1, 1),
        values={"product_name": "Produto"},
    )


CONTRACTS = (contract("core"), contract("commercial"), contract("logistics"))


def test_exact_match():
    groups, quarantine = build_match_groups(
        [record("core", "A001"), record("commercial", "A001")], (), CONTRACTS
    )
    assert groups[0].matching_method == "exact"
    assert groups[0].master_product_id == "A001"
    assert not quarantine


def test_normalized_match():
    groups, _ = build_match_groups(
        [record("core", "A-001", "A001"), record("commercial", "a_001", "A001")],
        (),
        CONTRACTS,
    )
    assert groups[0].matching_method == "normalized"


def test_alias_match():
    groups, _ = build_match_groups(
        [record("core", "A001"), record("commercial", "B001")],
        (AliasRule("commercial", "B001", "A001"),),
        CONTRACTS,
    )
    assert groups[0].matching_method == "alias"
    assert groups[0].master_product_id == "A001"


def test_single_source_master_id_is_readable_and_deterministic():
    groups, _ = build_match_groups([record("commercial", "B009")], (), CONTRACTS)
    assert groups[0].master_product_id == "MASTER_COMMERCIAL_B009"
    assert groups[0].matching_method == "single_source"


def test_single_source_can_be_disallowed():
    contracts = (contract("core"), contract("commercial", False), contract("logistics"))
    groups, quarantine = build_match_groups([record("commercial", "B009")], (), contracts)
    assert not groups
    assert quarantine[0].category == "unmatched_record"


def test_ambiguous_group_is_quarantined():
    groups, quarantine = build_match_groups(
        [
            record("commercial", "B001"),
            record("commercial", "B002"),
            record("core", "A001"),
        ],
        (
            AliasRule("commercial", "B001", "A001"),
            AliasRule("commercial", "B002", "A001"),
        ),
        CONTRACTS,
    )
    assert not groups
    assert len(quarantine) == 3
    assert all(item.category == "ambiguous_match" for item in quarantine)


def test_alias_without_core_uses_alias_destination():
    groups, _ = build_match_groups(
        [record("commercial", "B008"), record("logistics", "L008")],
        (
            AliasRule("commercial", "B008", "A008"),
            AliasRule("logistics", "L008", "A008"),
        ),
        CONTRACTS,
    )
    assert groups[0].master_product_id == "A008"


def test_matching_is_deterministic():
    records = [record("logistics", "A001"), record("core", "A001"), record("commercial", "A001")]
    first, _ = build_match_groups(records, (), CONTRACTS)
    second, _ = build_match_groups(list(reversed(records)), (), CONTRACTS)
    assert first == second


def test_no_name_similarity_is_used():
    records = [
        record("core", "A001"),
        record("commercial", "B999"),
    ]
    groups, _ = build_match_groups(records, (), CONTRACTS)
    assert len(groups) == 2

