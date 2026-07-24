from __future__ import annotations

from collections.abc import Iterable
from decimal import Decimal
from typing import Any

from .models import ConflictRecord, LineageEntry, MatchGroup, PrecedenceRule, SourceRecord
from .normalization import values_equivalent


def _ordered_candidates(group: MatchGroup, rule: PrecedenceRule) -> list[tuple[SourceRecord, Any]]:
    priority = {source: index for index, source in enumerate(rule.sources)}
    candidates = [
        (record, record.values.get(rule.field))
        for record in group.records
        if record.source in priority and record.values.get(rule.field) is not None
    ]
    return sorted(candidates, key=lambda item: (priority[item[0].source], item[0].normalized_id))


def _all_equivalent(values: Iterable[Any], tolerance: Decimal | None) -> bool:
    values = list(values)
    return all(values_equivalent(values[0], value, tolerance) for value in values[1:])


def resolve_field(
    group: MatchGroup,
    rule: PrecedenceRule,
) -> tuple[LineageEntry, ConflictRecord | None]:
    candidates = _ordered_candidates(group, rule)
    values = [value for _, value in candidates]
    sources = tuple(record.source for record, _ in candidates)
    timestamps = tuple(record.updated_at for record, _ in candidates)
    if not candidates:
        status = "missing_required" if rule.required else "missing_optional"
        return (
            LineageEntry(
                group.master_product_id,
                rule.field,
                None,
                None,
                (),
                (),
                (),
                rule.strategy,
                rule.strategy,
                rule.numeric_tolerance,
                False,
                status,
                "Nenhum candidato não vazio foi encontrado.",
            ),
            None,
        )

    equivalent = _all_equivalent(values, rule.numeric_tolerance)
    raw_equal = _all_equivalent(values, None)
    selected_record, selected_value = candidates[0]
    status = "selected"
    reason = "Primeiro valor válido selecionado pela ordem configurada."
    conflict_detected = len(candidates) > 1 and not raw_equal

    if rule.strategy == "latest_non_empty":
        selected_record, selected_value = sorted(
            candidates,
            key=lambda item: (
                item[0].updated_at,
                -rule.sources.index(item[0].source),
                item[0].normalized_id,
            ),
            reverse=True,
        )[0]
        status = "latest_selected"
        reason = "Valor válido mais recente selecionado com desempate determinístico."
    elif rule.strategy == "require_consensus":
        if equivalent:
            status = "consensus_confirmed"
            reason = "Todos os candidatos são equivalentes."
        else:
            selected_record, selected_value = None, None
            status = "unresolved_conflict"
            reason = "Os candidatos não atingiram consenso."
    elif candidates[0][0].source != rule.sources[0]:
        status = "fallback_used"
        reason = "A fonte preferencial estava vazia; foi utilizado fallback."

    if equivalent and conflict_detected and rule.numeric_tolerance is not None:
        status = "resolved_within_tolerance"
        reason = "A divergência numérica ficou dentro da tolerância configurada."
    elif conflict_detected and rule.strategy != "require_consensus":
        status = "resolved_by_precedence"
        reason = "A divergência foi preservada e resolvida pela precedência configurada."

    conflict = None
    if conflict_detected:
        conflict = ConflictRecord(
            master_product_id=group.master_product_id,
            canonical_field=rule.field,
            candidate_values=tuple(values),
            candidate_sources=sources,
            criticality="critical" if rule.conflict_critical else "warning",
            strategy=rule.strategy,
            numeric_tolerance=rule.numeric_tolerance,
            resolution_status=status,
            selected_value=selected_value,
            resolved=status != "unresolved_conflict",
        )
    lineage = LineageEntry(
        master_product_id=group.master_product_id,
        canonical_field=rule.field,
        selected_value=selected_value,
        selected_source=selected_record.source if selected_record else None,
        candidate_values=tuple(values),
        candidate_sources=sources,
        candidate_updated_at=timestamps,
        precedence_strategy=rule.strategy,
        applied_rule=rule.strategy,
        numeric_tolerance=rule.numeric_tolerance,
        conflict_detected=conflict_detected,
        resolution_status=status,
        resolution_reason=reason,
    )
    return lineage, conflict


def resolve_group(
    group: MatchGroup,
    rules: tuple[PrecedenceRule, ...],
) -> tuple[dict[str, Any], list[LineageEntry], list[ConflictRecord]]:
    values: dict[str, Any] = {}
    lineage: list[LineageEntry] = []
    conflicts: list[ConflictRecord] = []
    for rule in rules:
        entry, conflict = resolve_field(group, rule)
        values[rule.field] = entry.selected_value
        lineage.append(entry)
        if conflict is not None:
            conflicts.append(conflict)
    return values, lineage, conflicts

