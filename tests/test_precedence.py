from __future__ import annotations

from datetime import datetime
from decimal import Decimal

import pytest

from portfolio_pipeline_produtos.models import MatchGroup, PrecedenceRule, SourceRecord
from portfolio_pipeline_produtos.precedence import resolve_field


def source(source_id: str, value, *, when: int = 1, field: str = "product_name"):
    return SourceRecord(
        source=source_id,
        source_id=f"{source_id}-1",
        normalized_id=f"{source_id.upper()}1",
        row_number=2,
        updated_at=datetime(2026, 1, when),
        values={field: value},
    )


def group(*records):
    return MatchGroup("A001", "A001", tuple(records), "exact", False)


def rule(
    strategy: str,
    *,
    field: str = "product_name",
    sources=("core", "commercial", "logistics"),
    required=True,
    critical=False,
    tolerance=None,
    allow_latest=False,
):
    return PrecedenceRule(
        field,
        tuple(sources),
        strategy,
        required,
        "skip",
        allow_latest,
        critical,
        Decimal(tolerance) if tolerance is not None else None,
    )


def test_preferred_source_wins():
    lineage, conflict = resolve_field(
        group(source("core", "Oficial"), source("commercial", "Comercial")),
        rule("preferred_then_fallback"),
    )
    assert lineage.selected_value == "Oficial"
    assert lineage.resolution_status == "resolved_by_precedence"
    assert conflict and conflict.resolved


def test_fallback_when_preferred_is_empty():
    lineage, conflict = resolve_field(
        group(source("core", None), source("commercial", "Comercial")),
        rule("preferred_then_fallback"),
    )
    assert lineage.selected_source == "commercial"
    assert lineage.resolution_status == "fallback_used"
    assert conflict is None


def test_latest_non_empty():
    lineage, _ = resolve_field(
        group(source("core", "Antigo", when=1), source("commercial", "Novo", when=5)),
        rule("latest_non_empty", allow_latest=True),
    )
    assert lineage.selected_value == "Novo"
    assert lineage.resolution_status == "resolved_by_precedence"


def test_latest_tie_uses_source_priority():
    lineage, _ = resolve_field(
        group(source("core", "Core", when=5), source("commercial", "Commercial", when=5)),
        rule("latest_non_empty", allow_latest=True),
    )
    assert lineage.selected_source == "core"


def test_first_non_empty_uses_configured_order():
    lineage, _ = resolve_field(
        group(source("core", "Core"), source("commercial", "Commercial")),
        rule("first_non_empty", sources=("commercial", "core")),
    )
    assert lineage.selected_source == "commercial"


def test_consensus_confirmed():
    lineage, conflict = resolve_field(
        group(source("core", "UN", field="unit"), source("logistics", "un", field="unit")),
        rule("require_consensus", field="unit"),
    )
    assert lineage.resolution_status == "consensus_confirmed"
    assert conflict is None


def test_consensus_conflict_is_unresolved():
    lineage, conflict = resolve_field(
        group(source("core", "UN", field="unit"), source("logistics", "CX", field="unit")),
        rule("require_consensus", field="unit", critical=True),
    )
    assert lineage.selected_value is None
    assert lineage.resolution_status == "unresolved_conflict"
    assert conflict and not conflict.resolved
    assert conflict.criticality == "critical"


def test_numeric_divergence_within_tolerance():
    lineage, conflict = resolve_field(
        group(
            source("core", Decimal("1.00"), field="weight_kg"),
            source("logistics", Decimal("1.04"), field="weight_kg"),
        ),
        rule(
            "preferred_then_fallback",
            field="weight_kg",
            sources=("logistics", "core"),
            tolerance="0.05",
        ),
    )
    assert lineage.resolution_status == "resolved_within_tolerance"
    assert lineage.selected_value == Decimal("1.04")
    assert conflict and conflict.resolved


def test_numeric_divergence_outside_tolerance():
    lineage, conflict = resolve_field(
        group(
            source("core", Decimal("1.00"), field="weight_kg"),
            source("logistics", Decimal("1.20"), field="weight_kg"),
        ),
        rule(
            "preferred_then_fallback",
            field="weight_kg",
            sources=("logistics", "core"),
            tolerance="0.05",
        ),
    )
    assert lineage.resolution_status == "resolved_by_precedence"
    assert conflict and conflict.resolved


@pytest.mark.parametrize(
    ("required", "expected"),
    [(True, "missing_required"), (False, "missing_optional")],
)
def test_missing_field_status(required, expected):
    lineage, conflict = resolve_field(group(source("core", None)), rule("first_non_empty", required=required))
    assert lineage.resolution_status == expected
    assert conflict is None


def test_candidate_order_is_deterministic():
    a = source("commercial", "B")
    b = source("core", "A")
    first, _ = resolve_field(group(a, b), rule("preferred_then_fallback"))
    second, _ = resolve_field(group(b, a), rule("preferred_then_fallback"))
    assert first == second

