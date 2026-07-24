from __future__ import annotations

import re
import tomllib
from datetime import date
from decimal import Decimal
from pathlib import Path, PureWindowsPath
from typing import Any

from .errors import ConfigurationError
from .models import (
    CANONICAL_FIELDS,
    SOURCE_IDS,
    STRATEGIES,
    AliasRule,
    ColumnContract,
    OutputNames,
    PipelineConfig,
    PrecedenceRule,
    SourceContract,
)
from .normalization import normalize_identifier, parse_decimal


DATA_TYPES = {"identifier", "text", "boolean", "date", "datetime", "decimal", "enum"}
INTERNAL_FIELDS = {"_source_id", "_updated_at", "_active_flag"}
EMPTY_POLICIES = {"skip"}


def _read_toml(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise ConfigurationError("Um arquivo de configuração obrigatório não foi encontrado.")
    try:
        with path.open("rb") as handle:
            return tomllib.load(handle)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigurationError("Um arquivo TOML é inválido.") from exc


def _safe_relative(root: Path, value: str, *, label: str) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise ConfigurationError(f"{label} deve ser um caminho relativo.")
    raw = value.strip()
    if Path(raw).is_absolute() or PureWindowsPath(raw).is_absolute() or re.match(r"^[A-Za-z]:", raw):
        raise ConfigurationError(f"{label} não pode ser absoluto.")
    candidate = (root / raw).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError as exc:
        raise ConfigurationError(f"{label} deve permanecer dentro da raiz.") from exc
    return candidate


def _decimal_rate(value: Any, label: str) -> Decimal:
    try:
        rate = parse_decimal(value, nonnegative=True)
    except ValueError as exc:
        raise ConfigurationError(f"{label} é inválido.") from exc
    if rate > 1:
        raise ConfigurationError(f"{label} deve ficar entre 0 e 1.")
    return rate


def _load_mappings(
    root: Path,
    data: dict[str, Any],
    source_files: dict[str, Path],
    minimum_rates: dict[str, Decimal],
) -> tuple[SourceContract, ...]:
    sources = data.get("sources")
    if not isinstance(sources, list) or not sources:
        raise ConfigurationError("Os contratos das fontes estão ausentes.")
    seen_sources: set[str] = set()
    contracts: list[SourceContract] = []
    for raw in sources:
        source_id = str(raw.get("id", ""))
        if source_id not in SOURCE_IDS or source_id in seen_sources:
            raise ConfigurationError("A configuração contém uma fonte desconhecida ou duplicada.")
        seen_sources.add(source_id)
        raw_columns = raw.get("columns")
        if not isinstance(raw_columns, list) or not raw_columns:
            raise ConfigurationError("Uma fonte não possui mapeamentos.")
        mappings: list[ColumnContract] = []
        seen_pairs: set[tuple[str, str]] = set()
        for item in raw_columns:
            source_column = str(item.get("source_column", ""))
            canonical_field = str(item.get("canonical_field", ""))
            pair = (source_column, canonical_field)
            if not source_column or pair in seen_pairs:
                raise ConfigurationError("Um mapeamento está ausente ou duplicado.")
            seen_pairs.add(pair)
            if canonical_field not in set(CANONICAL_FIELDS) | INTERNAL_FIELDS:
                raise ConfigurationError("Um mapeamento aponta para campo canônico desconhecido.")
            data_type = str(item.get("data_type", ""))
            if data_type not in DATA_TYPES:
                raise ConfigurationError("Um mapeamento possui tipo desconhecido.")
            allowed_values = tuple(str(value) for value in item.get("allowed_values", []))
            if data_type == "enum" and not allowed_values:
                raise ConfigurationError("Uma enumeração não possui valores permitidos.")
            mappings.append(
                ColumnContract(
                    source_column=source_column,
                    canonical_field=canonical_field,
                    data_type=data_type,
                    required=bool(item.get("required", False)),
                    normalizations=tuple(str(value) for value in item.get("normalizations", [])),
                    allowed_values=allowed_values,
                )
            )
        primary_key = str(raw.get("primary_key", ""))
        if primary_key not in {column.source_column for column in mappings}:
            raise ConfigurationError("A chave principal não possui mapeamento.")
        contracts.append(
            SourceContract(
                source_id=source_id,
                public_name=str(raw.get("public_name", source_id)),
                file=source_files[source_id],
                sheet=str(raw.get("sheet", "")),
                primary_key=primary_key,
                required_headers=tuple(str(value) for value in raw.get("required_headers", [])),
                optional_headers=tuple(str(value) for value in raw.get("optional_headers", [])),
                extra_columns=str(raw.get("extra_columns", "warn")),
                allow_single_source=bool(raw.get("allow_single_source", True)),
                minimum_acceptance_rate=minimum_rates[source_id],
                columns=tuple(mappings),
            )
        )
    if seen_sources != set(SOURCE_IDS):
        raise ConfigurationError("As três fontes públicas são obrigatórias.")
    return tuple(sorted(contracts, key=lambda item: SOURCE_IDS.index(item.source_id)))


def _load_precedence(data: dict[str, Any]) -> tuple[PrecedenceRule, ...]:
    fields = data.get("fields")
    if not isinstance(fields, list) or not fields:
        raise ConfigurationError("As regras de precedência estão ausentes.")
    seen: set[str] = set()
    rules: list[PrecedenceRule] = []
    for item in fields:
        field = str(item.get("field", ""))
        if field not in CANONICAL_FIELDS or field in seen:
            raise ConfigurationError("Um campo de precedência é desconhecido ou duplicado.")
        seen.add(field)
        strategy = str(item.get("strategy", ""))
        if strategy not in STRATEGIES:
            raise ConfigurationError("Uma estratégia de precedência é inválida.")
        sources = tuple(str(value) for value in item.get("sources", []))
        if not sources or any(source not in SOURCE_IDS for source in sources) or len(set(sources)) != len(sources):
            raise ConfigurationError("Uma regra de precedência referencia fonte inválida.")
        allow_latest = bool(item.get("allow_latest", False))
        if strategy == "latest_non_empty" and not allow_latest:
            raise ConfigurationError("A estratégia por data não está autorizada.")
        empty_policy = str(item.get("empty_policy", ""))
        if empty_policy not in EMPTY_POLICIES:
            raise ConfigurationError("A política para valor vazio é inválida.")
        tolerance_raw = item.get("numeric_tolerance")
        tolerance = None
        if tolerance_raw is not None:
            try:
                tolerance = parse_decimal(tolerance_raw, nonnegative=True)
            except ValueError as exc:
                raise ConfigurationError("Uma tolerância numérica é inválida.") from exc
        rules.append(
            PrecedenceRule(
                field=field,
                sources=sources,
                strategy=strategy,
                required=bool(item.get("required", False)),
                empty_policy=empty_policy,
                allow_latest=allow_latest,
                conflict_critical=bool(item.get("conflict_critical", False)),
                numeric_tolerance=tolerance,
            )
        )
    if seen != set(CANONICAL_FIELDS):
        raise ConfigurationError("A precedência deve cobrir todos os campos canônicos.")
    return tuple(rules)


def _load_aliases(data: dict[str, Any]) -> tuple[AliasRule, ...]:
    aliases = data.get("aliases", [])
    if not isinstance(aliases, list):
        raise ConfigurationError("A lista de aliases é inválida.")
    result: list[AliasRule] = []
    by_origin: dict[tuple[str, str], str] = {}
    graph: dict[str, str] = {}
    for item in aliases:
        source = str(item.get("source", ""))
        if source not in SOURCE_IDS:
            raise ConfigurationError("Um alias referencia fonte desconhecida.")
        try:
            source_id = normalize_identifier(item.get("source_id"))
            canonical_id = normalize_identifier(item.get("canonical_id"))
        except ValueError as exc:
            raise ConfigurationError("Um alias possui identificador inválido.") from exc
        if not source_id or not canonical_id:
            raise ConfigurationError("Um alias possui identificador vazio.")
        origin = (source, source_id)
        if origin in by_origin:
            raise ConfigurationError("Um alias está duplicado ou ambíguo.")
        by_origin[origin] = canonical_id
        if source_id in graph and graph[source_id] != canonical_id:
            raise ConfigurationError("Um identificador aponta para destinos diferentes.")
        graph[source_id] = canonical_id
        result.append(AliasRule(source, source_id, canonical_id))
    for start in graph:
        visited: set[str] = set()
        current = start
        while current in graph:
            if current in visited:
                raise ConfigurationError("A configuração contém alias circular.")
            visited.add(current)
            current = graph[current]
    return tuple(sorted(result, key=lambda item: (item.source, item.source_id)))


def load_config(config_path: Path) -> PipelineConfig:
    config_path = config_path.resolve()
    root = config_path.parent.parent.resolve()
    data = _read_toml(config_path)
    version = str(data.get("configuration_version", ""))
    if not version:
        raise ConfigurationError("A versão da configuração é obrigatória.")
    try:
        reference_date = date.fromisoformat(str(data.get("reference_date", "")))
    except ValueError as exc:
        raise ConfigurationError("A data de referência é inválida.") from exc
    output_directory = _safe_relative(root, str(data.get("output_directory", "")), label="output_directory")
    if output_directory.parent != root or output_directory.name != "runtime":
        raise ConfigurationError("As saídas devem permanecer no diretório runtime.")
    schema_policy = str(data.get("schema_drift_policy", ""))
    if schema_policy != "warn":
        raise ConfigurationError("A política de schema drift é inválida.")
    source_data = data.get("sources")
    if not isinstance(source_data, dict) or set(source_data) != set(SOURCE_IDS):
        raise ConfigurationError("As três fontes devem ser configuradas.")
    source_files: dict[str, Path] = {}
    minimum_rates: dict[str, Decimal] = {}
    for source_id in SOURCE_IDS:
        item = source_data[source_id]
        source_files[source_id] = _safe_relative(root, str(item.get("file", "")), label="source file")
        minimum_rates[source_id] = _decimal_rate(
            item.get("minimum_acceptance_rate"), "minimum_acceptance_rate"
        )
    mappings = _read_toml(_safe_relative(root, str(data.get("mappings_file", "")), label="mappings_file"))
    precedence_data = _read_toml(
        _safe_relative(root, str(data.get("precedence_file", "")), label="precedence_file")
    )
    aliases_data = _read_toml(_safe_relative(root, str(data.get("aliases_file", "")), label="aliases_file"))
    contracts = _load_mappings(root, mappings, source_files, minimum_rates)
    precedence = _load_precedence(precedence_data)
    aliases = _load_aliases(aliases_data)
    required_master_fields = tuple(str(value) for value in data.get("required_master_fields", []))
    if not required_master_fields or any(value not in CANONICAL_FIELDS for value in required_master_fields):
        raise ConfigurationError("Os campos obrigatórios do catálogo são inválidos.")
    output_data = data.get("outputs")
    if not isinstance(output_data, dict):
        raise ConfigurationError("Os nomes das saídas estão ausentes.")
    output_names = OutputNames(
        excel=str(output_data.get("excel", "")),
        catalog_jsonl=str(output_data.get("catalog_jsonl", "")),
        summary_json=str(output_data.get("summary_json", "")),
        quarantine_jsonl=str(output_data.get("quarantine_jsonl", "")),
    )
    names = tuple(output_names.__dict__.values())
    if any(not name or Path(name).name != name for name in names) or len(set(names)) != len(names):
        raise ConfigurationError("Os nomes das saídas são inválidos.")
    return PipelineConfig(
        root=root,
        configuration_version=version,
        reference_date=reference_date,
        output_directory=output_directory,
        minimum_global_publication_rate=_decimal_rate(
            data.get("minimum_global_publication_rate"), "minimum_global_publication_rate"
        ),
        overwrite=bool(data.get("overwrite", False)),
        schema_drift_policy=schema_policy,
        required_master_fields=required_master_fields,
        contracts=contracts,
        precedence=precedence,
        aliases=aliases,
        outputs=output_names,
    )

