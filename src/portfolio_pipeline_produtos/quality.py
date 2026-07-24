from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from .models import ConflictRecord, MatchGroup, MasterRecord, QuarantineRecord


def completeness_score(values: dict[str, object], required_fields: tuple[str, ...]) -> Decimal:
    filled = sum(values.get(field) not in (None, "") for field in required_fields)
    return (Decimal(filled) / Decimal(len(required_fields)) * Decimal("100")).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def build_master(
    group: MatchGroup,
    values: dict[str, object],
    conflicts: list[ConflictRecord],
    required_fields: tuple[str, ...],
) -> tuple[MasterRecord, QuarantineRecord | None]:
    score = completeness_score(values, required_fields)
    critical_unresolved = [
        conflict
        for conflict in conflicts
        if conflict.criticality == "critical" and not conflict.resolved
    ]
    warnings: list[str] = []
    if group.matching_method == "single_source":
        warnings.append("single_source")
    if score < Decimal("100"):
        warnings.append("incomplete_required_fields")
    if any(conflict.resolved for conflict in conflicts):
        warnings.append("resolved_conflict")
    if critical_unresolved:
        status = "quarantined"
    elif warnings:
        status = "published_with_warning"
    else:
        status = "published"
    master = MasterRecord(
        master_product_id=group.master_product_id,
        values=values,
        source_count=len(group.records),
        completeness_score=score,
        record_status=status,
        matching_method=group.matching_method,
        has_conflict=bool(conflicts),
        conflict_fields=tuple(sorted({item.canonical_field for item in conflicts})),
        last_updated_at=max(record.updated_at for record in group.records),
        sources=tuple(sorted(record.source for record in group.records)),
        warnings=tuple(sorted(set(warnings))),
    )
    quarantine = None
    if critical_unresolved:
        quarantine = QuarantineRecord(
            source="multiple",
            available_id=group.master_product_id,
            row_reference="matched-group",
            reason="Um campo crítico possui conflito não resolvido.",
            category="critical_conflict",
            severity="critical",
            candidates={
                item.canonical_field: list(item.candidate_values)
                for item in critical_unresolved
            },
            recommendation="Revisar os candidatos sintéticos antes da publicação.",
        )
    return master, quarantine

