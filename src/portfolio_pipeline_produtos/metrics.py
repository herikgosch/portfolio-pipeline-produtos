from __future__ import annotations

from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from .models import (
    ConflictRecord,
    MasterRecord,
    QuarantineRecord,
    SchemaDrift,
    SourceQuality,
)


def _rate(numerator: int, denominator: int) -> Decimal:
    if denominator == 0:
        return Decimal("0")
    return (Decimal(numerator) / Decimal(denominator)).quantize(
        Decimal("0.0001"), rounding=ROUND_HALF_UP
    )


def calculate_indicators(
    masters: tuple[MasterRecord, ...],
    published: tuple[MasterRecord, ...],
    quarantine: tuple[QuarantineRecord, ...],
    conflicts: tuple[ConflictRecord, ...],
    drift: tuple[SchemaDrift, ...],
    source_quality: tuple[SourceQuality, ...],
) -> dict[str, Any]:
    matching = Counter(item.matching_method for item in masters)
    source_counts = Counter(item.source_count for item in masters)
    conflict_fields = Counter(item.canonical_field for item in conflicts)
    strategies = Counter(item.strategy for item in conflicts)
    average_completeness = (
        sum((item.completeness_score for item in masters), Decimal("0"))
        / Decimal(len(masters))
        if masters
        else Decimal("0")
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {
        "records_received_by_source": {
            item.source: item.received for item in source_quality
        },
        "valid_records_by_source": {item.source: item.valid for item in source_quality},
        "quarantine_records": len(quarantine),
        "rejected_records": sum(item.rejected for item in source_quality),
        "acceptance_rate_by_source": {
            item.source: item.acceptance_rate for item in source_quality
        },
        "schema_drift_by_source": dict(
            sorted(Counter(item.source for item in drift).items())
        ),
        "published_master_products": len(published),
        "published_with_warning": sum(
            item.record_status == "published_with_warning" for item in published
        ),
        "products_from_one_source": source_counts[1],
        "products_from_two_sources": source_counts[2],
        "products_from_three_sources": source_counts[3],
        "exact_matches": matching["exact"],
        "normalized_matches": matching["normalized"],
        "alias_matches": matching["alias"],
        "single_source_records": matching["single_source"],
        "ambiguous_records": sum(
            item.category in {"ambiguous_match", "duplicate_or_ambiguous_key"}
            for item in quarantine
        ),
        "conflicts_by_field": dict(sorted(conflict_fields.items())),
        "resolved_conflicts": sum(item.resolved for item in conflicts),
        "unresolved_conflicts": sum(not item.resolved for item in conflicts),
        "average_completeness": average_completeness,
        "precedence_strategies_used": dict(sorted(strategies.items())),
        "global_publication_rate": _rate(len(published), len(masters)),
    }

