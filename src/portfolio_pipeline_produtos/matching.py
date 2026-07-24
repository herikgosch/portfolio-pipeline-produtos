from __future__ import annotations

from collections import defaultdict

from .models import AliasRule, MatchGroup, QuarantineRecord, SourceContract, SourceRecord


def _master_id(
    canonical_id: str,
    records: list[SourceRecord],
    alias_used: bool,
) -> str:
    core = next((record for record in records if record.source == "core"), None)
    if core is not None:
        return core.normalized_id
    if alias_used:
        return canonical_id
    first = sorted(records, key=lambda item: (item.source, item.normalized_id))[0]
    return f"MASTER_{first.source.upper()}_{first.normalized_id}"


def build_match_groups(
    records: list[SourceRecord],
    aliases: tuple[AliasRule, ...],
    contracts: tuple[SourceContract, ...],
) -> tuple[list[MatchGroup], list[QuarantineRecord]]:
    alias_map = {(item.source, item.source_id): item.canonical_id for item in aliases}
    allow_single = {item.source_id: item.allow_single_source for item in contracts}
    grouped: dict[str, list[tuple[SourceRecord, bool]]] = defaultdict(list)
    for record in records:
        alias_target = alias_map.get((record.source, record.normalized_id))
        grouped[alias_target or record.normalized_id].append((record, alias_target is not None))
    matches: list[MatchGroup] = []
    quarantine: list[QuarantineRecord] = []
    for canonical_id in sorted(grouped):
        pairs = grouped[canonical_id]
        group_records = [item[0] for item in pairs]
        source_counts: dict[str, int] = defaultdict(int)
        for record in group_records:
            source_counts[record.source] += 1
        if any(count > 1 for count in source_counts.values()):
            for record in group_records:
                quarantine.append(
                    QuarantineRecord(
                        source=record.source,
                        available_id=record.source_id,
                        row_reference=f"row-{record.row_number}",
                        reason="A correspondência produziria mais de um registro da mesma fonte.",
                        category="ambiguous_match",
                        severity="critical",
                    )
                )
            continue
        if len(group_records) == 1 and not allow_single[group_records[0].source]:
            record = group_records[0]
            quarantine.append(
                QuarantineRecord(
                    source=record.source,
                    available_id=record.source_id,
                    row_reference=f"row-{record.row_number}",
                    reason="A política da fonte não permite registro isolado.",
                    category="unmatched_record",
                    severity="warning",
                )
            )
            continue
        alias_used = any(item[1] for item in pairs)
        raw_ids = {record.source_id.strip() for record in group_records}
        normalized_ids = {record.normalized_id for record in group_records}
        if alias_used:
            method = "alias"
        elif len(raw_ids) == 1:
            method = "exact"
        elif len(normalized_ids) == 1:
            method = "normalized"
        else:
            method = "exact"
        ordered = tuple(sorted(group_records, key=lambda item: (item.source, item.normalized_id)))
        matches.append(
            MatchGroup(
                canonical_id=canonical_id,
                master_product_id=_master_id(canonical_id, group_records, alias_used),
                records=ordered,
                matching_method=method if len(ordered) > 1 else "single_source",
                alias_used=alias_used,
            )
        )
    return matches, quarantine

