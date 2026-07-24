from __future__ import annotations

from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from openpyxl import load_workbook

from .errors import StructuralError
from .models import QuarantineRecord, SchemaDrift, SourceContract, SourceRecord
from .normalization import normalize_identifier, normalize_value


def _safe_candidate(values: dict[str, Any]) -> dict[str, Any]:
    allowed = ("product_name", "category", "unit", "barcode")
    return {key: values[key] for key in allowed if key in values and values[key] not in (None, "")}


def read_source(
    contract: SourceContract,
) -> tuple[list[SourceRecord], list[QuarantineRecord], list[SchemaDrift], int, Decimal]:
    if not contract.file.exists():
        raise StructuralError("Um arquivo de fonte não foi encontrado.")
    try:
        workbook = load_workbook(contract.file, read_only=True, data_only=True)
    except Exception as exc:
        raise StructuralError("Uma fonte não pôde ser aberta como workbook.") from exc
    try:
        if contract.sheet not in workbook.sheetnames:
            raise StructuralError("Uma aba obrigatória não foi encontrada.")
        sheet = workbook[contract.sheet]
        rows = sheet.iter_rows(values_only=True)
        try:
            raw_header = next(rows)
        except StopIteration as exc:
            raise StructuralError("Uma fonte está vazia.") from exc
        headers = [str(value).strip() if value is not None else "" for value in raw_header]
        if not headers or all(not value for value in headers):
            raise StructuralError("Uma fonte não possui cabeçalho.")
        duplicates = [name for name, count in Counter(headers).items() if name and count > 1]
        if duplicates:
            raise StructuralError("Uma fonte possui cabeçalho duplicado.")
        missing = sorted(set(contract.required_headers) - set(headers))
        if missing:
            raise StructuralError("Uma fonte não possui todas as colunas obrigatórias.")
        known = set(contract.required_headers) | set(contract.optional_headers)
        extras = sorted(value for value in headers if value and value not in known)
        drift = [
            SchemaDrift(contract.source_id, column, "unexpected_column", "warning", contract.extra_columns)
            for column in extras
        ]
        column_by_name = {column.source_column: column for column in contract.columns}
        records: list[SourceRecord] = []
        quarantine: list[QuarantineRecord] = []
        received = 0
        completeness_values: list[Decimal] = []
        for row_number, raw_row in enumerate(rows, start=2):
            if all(value in (None, "") for value in raw_row):
                continue
            received += 1
            row = dict(zip(headers, raw_row, strict=False))
            normalized: dict[str, Any] = {}
            errors: list[str] = []
            for source_column, mapping in column_by_name.items():
                value = row.get(source_column)
                if value in (None, "") and not mapping.required:
                    normalized[mapping.canonical_field] = None
                    continue
                try:
                    normalized[mapping.canonical_field] = normalize_value(
                        value, mapping.data_type, allowed_values=mapping.allowed_values
                    )
                except (ValueError, StructuralError):
                    errors.append(source_column)
            source_id = str(row.get(contract.primary_key) or "").strip()
            if not source_id:
                errors.append(contract.primary_key)
            if errors:
                quarantine.append(
                    QuarantineRecord(
                        source=contract.source_id,
                        available_id=source_id,
                        row_reference=f"row-{row_number}",
                        reason="Registro com chave, tipo ou valor obrigatório inválido.",
                        category="invalid_record",
                        severity="high",
                        candidates=_safe_candidate(normalized),
                    )
                )
                continue
            normalized_id = normalize_identifier(source_id)
            required_mapped = [item for item in contract.columns if item.required]
            filled = sum(normalized.get(item.canonical_field) is not None for item in required_mapped)
            completeness_values.append(
                (Decimal(filled) / Decimal(len(required_mapped)) * Decimal("100")).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )
            )
            records.append(
                SourceRecord(
                    source=contract.source_id,
                    source_id=source_id,
                    normalized_id=normalized_id,
                    row_number=row_number,
                    updated_at=normalized["_updated_at"],
                    values={key: value for key, value in normalized.items() if not key.startswith("_")},
                )
            )
        if received == 0:
            raise StructuralError("Uma fonte não possui registros.")
        average = (
            sum(completeness_values, Decimal("0")) / Decimal(len(completeness_values))
            if completeness_values
            else Decimal("0")
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        return records, quarantine, drift, received, average
    finally:
        workbook.close()

