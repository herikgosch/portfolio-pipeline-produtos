from __future__ import annotations

from collections import Counter
from decimal import Decimal, ROUND_HALF_UP

from .errors import QualityGateError
from .lineage import selected_contributions, sort_lineage
from .matching import build_match_groups
from .metrics import calculate_indicators
from .models import PipelineConfig, PipelineResult, SourceQuality
from .precedence import resolve_group
from .quality import build_master
from .readers import read_source
from .validation import quarantine_source_duplicates


def run_pipeline(config: PipelineConfig) -> PipelineResult:
    all_records = []
    quarantine = []
    drift = []
    received_by_source: dict[str, int] = {}
    valid_by_source: dict[str, int] = {}
    completeness_by_source: dict[str, Decimal] = {}
    for contract in config.contracts:
        records, source_quarantine, source_drift, received, completeness = read_source(contract)
        valid, duplicate_quarantine = quarantine_source_duplicates(records)
        all_records.extend(valid)
        quarantine.extend(source_quarantine)
        quarantine.extend(duplicate_quarantine)
        drift.extend(source_drift)
        received_by_source[contract.source_id] = received
        valid_by_source[contract.source_id] = len(valid)
        completeness_by_source[contract.source_id] = completeness

    groups, match_quarantine = build_match_groups(all_records, config.aliases, config.contracts)
    quarantine.extend(match_quarantine)
    masters = []
    lineage = []
    conflicts = []
    for group in groups:
        values, group_lineage, group_conflicts = resolve_group(group, config.precedence)
        master, master_quarantine = build_master(
            group, values, group_conflicts, config.required_master_fields
        )
        masters.append(master)
        lineage.extend(group_lineage)
        conflicts.extend(group_conflicts)
        if master_quarantine is not None:
            quarantine.append(master_quarantine)

    masters_tuple = tuple(sorted(masters, key=lambda item: item.master_product_id))
    published = tuple(
        item
        for item in masters_tuple
        if item.record_status in {"published", "published_with_warning"}
    )
    lineage_tuple = sort_lineage(lineage)
    contribution = selected_contributions(lineage_tuple)
    quarantine_counts = Counter(item.source for item in quarantine)
    drift_counts = Counter(item.source for item in drift)
    source_quality = []
    for contract in config.contracts:
        received = received_by_source[contract.source_id]
        valid = valid_by_source[contract.source_id]
        acceptance = (Decimal(valid) / Decimal(received)).quantize(
            Decimal("0.0001"), rounding=ROUND_HALF_UP
        )
        source_quality.append(
            SourceQuality(
                source=contract.source_id,
                received=received,
                valid=valid,
                quarantined=quarantine_counts[contract.source_id],
                rejected=0,
                acceptance_rate=acceptance,
                drift_count=drift_counts[contract.source_id],
                completeness=completeness_by_source[contract.source_id],
                contributed_attributes=contribution.get(contract.source_id, 0),
            )
        )
        if acceptance < contract.minimum_acceptance_rate:
            raise QualityGateError("Uma fonte ficou abaixo da qualidade mínima configurada.")

    publication_rate = (
        Decimal(len(published)) / Decimal(len(masters_tuple))
        if masters_tuple
        else Decimal("0")
    )
    if publication_rate < config.minimum_global_publication_rate:
        raise QualityGateError("A publicação global ficou abaixo da qualidade mínima.")
    source_quality_tuple = tuple(source_quality)
    conflicts_tuple = tuple(
        sorted(conflicts, key=lambda item: (item.master_product_id, item.canonical_field))
    )
    quarantine_tuple = tuple(
        sorted(
            quarantine,
            key=lambda item: (item.source, item.available_id, item.row_reference, item.category),
        )
    )
    drift_tuple = tuple(sorted(drift, key=lambda item: (item.source, item.column)))
    indicators = calculate_indicators(
        masters_tuple,
        published,
        quarantine_tuple,
        conflicts_tuple,
        drift_tuple,
        source_quality_tuple,
    )
    return PipelineResult(
        reference_date=config.reference_date,
        configuration_version=config.configuration_version,
        masters=masters_tuple,
        published=published,
        lineage=lineage_tuple,
        conflicts=conflicts_tuple,
        quarantine=quarantine_tuple,
        schema_drift=drift_tuple,
        source_quality=source_quality_tuple,
        indicators=indicators,
    )
