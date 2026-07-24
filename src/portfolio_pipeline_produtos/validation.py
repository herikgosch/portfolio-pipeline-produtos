from __future__ import annotations

from collections import defaultdict

from .models import QuarantineRecord, SourceRecord


def quarantine_source_duplicates(
    records: list[SourceRecord],
) -> tuple[list[SourceRecord], list[QuarantineRecord]]:
    groups: dict[str, list[SourceRecord]] = defaultdict(list)
    for record in records:
        groups[record.normalized_id].append(record)
    valid: list[SourceRecord] = []
    quarantine: list[QuarantineRecord] = []
    for normalized_id in sorted(groups):
        group = groups[normalized_id]
        if len(group) == 1:
            valid.append(group[0])
            continue
        for record in sorted(group, key=lambda item: item.row_number):
            quarantine.append(
                QuarantineRecord(
                    source=record.source,
                    available_id=record.source_id,
                    row_reference=f"row-{record.row_number}",
                    reason="Mais de um registro da mesma fonte produz a mesma chave normalizada.",
                    category="duplicate_or_ambiguous_key",
                    severity="high",
                    candidates={},
                    recommendation="Manter uma única chave inequívoca na fonte sintética.",
                )
            )
    return sorted(valid, key=lambda item: item.normalized_id), quarantine

