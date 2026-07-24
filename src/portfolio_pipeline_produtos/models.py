from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any


CANONICAL_FIELDS = (
    "product_name",
    "category",
    "brand",
    "barcode",
    "unit",
    "sales_description",
    "sales_enabled",
    "launch_date",
    "weight_kg",
    "width_cm",
    "height_cm",
    "depth_cm",
    "package_unit",
)

SOURCE_IDS = ("core", "commercial", "logistics")
STRATEGIES = (
    "preferred_then_fallback",
    "latest_non_empty",
    "first_non_empty",
    "require_consensus",
)
LINEAGE_STATUSES = (
    "selected",
    "fallback_used",
    "latest_selected",
    "consensus_confirmed",
    "resolved_within_tolerance",
    "resolved_by_precedence",
    "unresolved_conflict",
    "missing_optional",
    "missing_required",
)


@dataclass(frozen=True)
class ColumnContract:
    source_column: str
    canonical_field: str
    data_type: str
    required: bool
    normalizations: tuple[str, ...]
    allowed_values: tuple[str, ...] = ()


@dataclass(frozen=True)
class SourceContract:
    source_id: str
    public_name: str
    file: Path
    sheet: str
    primary_key: str
    required_headers: tuple[str, ...]
    optional_headers: tuple[str, ...]
    extra_columns: str
    allow_single_source: bool
    minimum_acceptance_rate: Decimal
    columns: tuple[ColumnContract, ...]


@dataclass(frozen=True)
class PrecedenceRule:
    field: str
    sources: tuple[str, ...]
    strategy: str
    required: bool
    empty_policy: str
    allow_latest: bool
    conflict_critical: bool
    numeric_tolerance: Decimal | None = None


@dataclass(frozen=True)
class AliasRule:
    source: str
    source_id: str
    canonical_id: str


@dataclass(frozen=True)
class OutputNames:
    excel: str
    catalog_jsonl: str
    summary_json: str
    quarantine_jsonl: str


@dataclass(frozen=True)
class PipelineConfig:
    root: Path
    configuration_version: str
    reference_date: date
    output_directory: Path
    minimum_global_publication_rate: Decimal
    overwrite: bool
    schema_drift_policy: str
    required_master_fields: tuple[str, ...]
    contracts: tuple[SourceContract, ...]
    precedence: tuple[PrecedenceRule, ...]
    aliases: tuple[AliasRule, ...]
    outputs: OutputNames


@dataclass(frozen=True)
class SchemaDrift:
    source: str
    column: str
    drift_type: str
    severity: str
    policy: str


@dataclass(frozen=True)
class SourceRecord:
    source: str
    source_id: str
    normalized_id: str
    row_number: int
    updated_at: datetime
    values: dict[str, Any]


@dataclass(frozen=True)
class QuarantineRecord:
    source: str
    available_id: str
    row_reference: str
    reason: str
    category: str
    severity: str
    candidates: dict[str, Any] = field(default_factory=dict)
    recommendation: str = "Revisar o registro sintético e corrigir a origem."


@dataclass(frozen=True)
class MatchGroup:
    canonical_id: str
    master_product_id: str
    records: tuple[SourceRecord, ...]
    matching_method: str
    alias_used: bool


@dataclass(frozen=True)
class LineageEntry:
    master_product_id: str
    canonical_field: str
    selected_value: Any
    selected_source: str | None
    candidate_values: tuple[Any, ...]
    candidate_sources: tuple[str, ...]
    candidate_updated_at: tuple[datetime, ...]
    precedence_strategy: str
    applied_rule: str
    numeric_tolerance: Decimal | None
    conflict_detected: bool
    resolution_status: str
    resolution_reason: str


@dataclass(frozen=True)
class ConflictRecord:
    master_product_id: str
    canonical_field: str
    candidate_values: tuple[Any, ...]
    candidate_sources: tuple[str, ...]
    criticality: str
    strategy: str
    numeric_tolerance: Decimal | None
    resolution_status: str
    selected_value: Any
    resolved: bool


@dataclass(frozen=True)
class MasterRecord:
    master_product_id: str
    values: dict[str, Any]
    source_count: int
    completeness_score: Decimal
    record_status: str
    matching_method: str
    has_conflict: bool
    conflict_fields: tuple[str, ...]
    last_updated_at: datetime
    sources: tuple[str, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class SourceQuality:
    source: str
    received: int
    valid: int
    quarantined: int
    rejected: int
    acceptance_rate: Decimal
    drift_count: int
    completeness: Decimal
    contributed_attributes: int


@dataclass(frozen=True)
class PipelineResult:
    reference_date: date
    configuration_version: str
    masters: tuple[MasterRecord, ...]
    published: tuple[MasterRecord, ...]
    lineage: tuple[LineageEntry, ...]
    conflicts: tuple[ConflictRecord, ...]
    quarantine: tuple[QuarantineRecord, ...]
    schema_drift: tuple[SchemaDrift, ...]
    source_quality: tuple[SourceQuality, ...]
    indicators: dict[str, Any]

