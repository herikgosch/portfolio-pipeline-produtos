from __future__ import annotations

import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterable

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.table import Table, TableStyleInfo

from .models import CANONICAL_FIELDS, PipelineResult


NAVY = "17365D"
BLUE = "2F75B5"
LIGHT_BLUE = "D9EAF7"
PALE_BLUE = "EAF2F8"
GREEN = "E2F0D9"
AMBER = "FFF2CC"
RED = "F4CCCC"
GRAY = "E7E6E6"
WHITE = "FFFFFF"
THIN_GRAY = Side(style="thin", color="D9E2F3")


def display_value(value: Any) -> Any:
    if value is None:
        return ""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (date, datetime, bool, int, float)):
        return value
    if isinstance(value, (tuple, list, dict)):
        return json.dumps(json_ready(value), ensure_ascii=False, sort_keys=True)
    return str(value)


def json_ready(value: Any) -> Any:
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, tuple):
        return [json_ready(item) for item in value]
    if isinstance(value, list):
        return [json_ready(item) for item in value]
    if isinstance(value, dict):
        return {str(key): json_ready(item) for key, item in sorted(value.items())}
    return value


def _title(sheet, title: str, subtitle: str, last_column: int) -> None:
    sheet.merge_cells(start_row=1, start_column=1, end_row=1, end_column=last_column)
    sheet.merge_cells(start_row=2, start_column=1, end_row=2, end_column=last_column)
    title_cell = sheet.cell(1, 1, title)
    subtitle_cell = sheet.cell(2, 1, subtitle)
    title_cell.font = Font(name="Aptos Display", size=18, bold=True, color=WHITE)
    title_cell.fill = PatternFill("solid", fgColor=NAVY)
    title_cell.alignment = Alignment(vertical="center")
    subtitle_cell.font = Font(name="Aptos", size=10, color="44546A")
    subtitle_cell.fill = PatternFill("solid", fgColor=PALE_BLUE)
    subtitle_cell.alignment = Alignment(vertical="center")
    sheet.row_dimensions[1].height = 28
    sheet.row_dimensions[2].height = 22
    sheet.sheet_view.showGridLines = False


def _table(
    sheet,
    *,
    start_row: int,
    headers: list[str],
    rows: Iterable[Iterable[Any]],
    name: str,
    style: str = "TableStyleMedium2",
) -> int:
    for column, header in enumerate(headers, start=1):
        sheet.cell(start_row, column, header)
    current = start_row
    for row in rows:
        current += 1
        for column, value in enumerate(row, start=1):
            sheet.cell(current, column, display_value(value))
    if current == start_row:
        current += 1
        for column in range(1, len(headers) + 1):
            sheet.cell(current, column, "")
    table = Table(
        displayName=name,
        ref=f"A{start_row}:{sheet.cell(current, len(headers)).coordinate}",
    )
    table.tableStyleInfo = TableStyleInfo(
        name=style,
        showFirstColumn=False,
        showLastColumn=False,
        showRowStripes=True,
        showColumnStripes=False,
    )
    sheet.add_table(table)
    return current


def _format_data_sheet(
    sheet,
    *,
    widths: list[float],
    date_columns: tuple[int, ...] = (),
    date_only_columns: tuple[int, ...] = (),
    decimal_columns: tuple[int, ...] = (),
    percent_columns: tuple[int, ...] = (),
    text_columns: tuple[int, ...] = (),
    data_row_height: float = 24,
) -> None:
    from openpyxl.utils import get_column_letter

    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width
    sheet.freeze_panes = "A5"
    sheet.row_dimensions[4].height = 30
    for row in sheet.iter_rows(min_row=5):
        sheet.row_dimensions[row[0].row].height = data_row_height
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            cell.border = Border(bottom=THIN_GRAY)
        for index in date_columns:
            row[index - 1].number_format = "yyyy-mm-dd hh:mm"
        for index in date_only_columns:
            row[index - 1].number_format = "yyyy-mm-dd"
        for index in decimal_columns:
            row[index - 1].number_format = "#,##0.00"
        for index in percent_columns:
            row[index - 1].number_format = "0.0%"
        for index in text_columns:
            row[index - 1].number_format = "@"


def _executive_summary(workbook: Workbook, result: PipelineResult) -> None:
    sheet = workbook.active
    sheet.title = "Executive Summary"
    _title(
        sheet,
        "Master Product Pipeline",
        "Resumo executivo da integração, qualidade e publicação sintética",
        8,
    )
    sheet["A4"] = "Visão geral"
    sheet["A4"].font = Font(bold=True, color=WHITE)
    sheet["A4"].fill = PatternFill("solid", fgColor=BLUE)
    summary = [
        ("Data de referência", result.reference_date),
        ("Versão da configuração", result.configuration_version),
        ("Fontes processadas", len(result.source_quality)),
        ("Produtos mestres avaliados", len(result.masters)),
        ("Produtos publicados", len(result.published)),
        ("Taxa global de publicação", result.indicators["global_publication_rate"]),
        ("Registros em quarentena", len(result.quarantine)),
        ("Conflitos resolvidos", result.indicators["resolved_conflicts"]),
        ("Conflitos não resolvidos", result.indicators["unresolved_conflicts"]),
        ("Completude média", result.indicators["average_completeness"] / Decimal("100")),
        ("Correspondências exatas", result.indicators["exact_matches"]),
        ("Correspondências normalizadas", result.indicators["normalized_matches"]),
        ("Correspondências por alias", result.indicators["alias_matches"]),
        ("Schema drift", len(result.schema_drift)),
    ]
    for row_index, (label, value) in enumerate(summary, start=5):
        sheet.cell(row_index, 1, label)
        sheet.cell(row_index, 2, display_value(value))
        sheet.cell(row_index, 1).font = Font(bold=True, color="44546A")
        fill = GREEN if row_index in {9, 10} else PALE_BLUE
        sheet.cell(row_index, 1).fill = PatternFill("solid", fgColor=fill)
        sheet.cell(row_index, 2).fill = PatternFill("solid", fgColor=fill)
        sheet.cell(row_index, 1).border = Border(bottom=THIN_GRAY)
        sheet.cell(row_index, 2).border = Border(bottom=THIN_GRAY)
    sheet["B5"].number_format = "yyyy-mm-dd"
    sheet["B10"].number_format = "0.0%"
    sheet["B14"].number_format = "0.0%"

    sheet["D4"] = "Qualidade por fonte"
    sheet["D4"].font = Font(bold=True, color=WHITE)
    sheet["D4"].fill = PatternFill("solid", fgColor=BLUE)
    headers = ["Fonte", "Recebidos", "Válidos", "Aceitação"]
    for col, header in enumerate(headers, start=4):
        cell = sheet.cell(5, col, header)
        cell.font = Font(bold=True, color=WHITE)
        cell.fill = PatternFill("solid", fgColor=NAVY)
    for row_index, quality in enumerate(result.source_quality, start=6):
        values = [quality.source, quality.received, quality.valid, float(quality.acceptance_rate)]
        for col, value in enumerate(values, start=4):
            cell = sheet.cell(row_index, col, value)
            cell.fill = PatternFill("solid", fgColor=PALE_BLUE if row_index % 2 == 0 else WHITE)
            cell.border = Border(bottom=THIN_GRAY)
        sheet.cell(row_index, 7).number_format = "0.0%"

    sheet["D11"] = "Legenda"
    sheet["D11"].font = Font(bold=True, color=WHITE)
    sheet["D11"].fill = PatternFill("solid", fgColor=BLUE)
    legend = [
        ("published", "Registro publicado sem alerta relevante", GREEN),
        ("published_with_warning", "Publicado com rastreabilidade de alertas", AMBER),
        ("quarantined", "Retido para revisão", RED),
        ("schema drift", "Coluna extra registrada sem silêncio", LIGHT_BLUE),
    ]
    for row_index, (status, description, color) in enumerate(legend, start=12):
        sheet.cell(row_index, 4, status)
        sheet.cell(row_index, 5, description)
        sheet.cell(row_index, 4).fill = PatternFill("solid", fgColor=color)
        sheet.cell(row_index, 5).fill = PatternFill("solid", fgColor=color)
    for column, width in zip("ABCDEFGH", [32, 20, 3, 24, 44, 14, 16, 3], strict=True):
        sheet.column_dimensions[column].width = width
    sheet.freeze_panes = "A5"


def _master_catalog(workbook: Workbook, result: PipelineResult) -> None:
    sheet = workbook.create_sheet("Master Catalog")
    headers = [
        "Master Product ID",
        *[field.replace("_", " ").title() for field in CANONICAL_FIELDS],
        "Source Count",
        "Completeness Score",
        "Record Status",
        "Matching Method",
        "Has Conflict",
        "Conflict Fields",
        "Sources",
        "Last Updated At",
    ]
    rows = []
    for item in result.published:
        canonical_values = [
            (
                "Yes"
                if item.values.get(field) is True
                else "No"
                if item.values.get(field) is False
                else item.values.get(field)
            )
            for field in CANONICAL_FIELDS
        ]
        rows.append(
            [
                item.master_product_id,
                *canonical_values,
                item.source_count,
                item.completeness_score,
                item.record_status,
                item.matching_method,
                "Yes" if item.has_conflict else "No",
                item.conflict_fields,
                item.sources,
                item.last_updated_at,
            ]
        )
    _title(sheet, "Master Catalog", "Somente registros publicados", len(headers))
    _table(sheet, start_row=4, headers=headers, rows=rows, name="MasterCatalogTable")
    _format_data_sheet(
        sheet,
        widths=[28, 25, 18, 18, 18, 12, 32, 14, 14, 14, 14, 14, 14, 14, 14, 17, 23, 18, 17, 22, 22, 20],
        date_columns=(22,),
        date_only_columns=(9,),
        decimal_columns=(10, 11, 12, 13, 16),
        text_columns=(1, 5),
    )
    for row in sheet.iter_rows(min_row=5, max_col=len(headers)):
        status = row[16].value
        color = GREEN if status == "published" else AMBER
        row[16].fill = PatternFill("solid", fgColor=color)


def _field_lineage(workbook: Workbook, result: PipelineResult) -> None:
    sheet = workbook.create_sheet("Field Lineage")
    headers = [
        "Master Product ID",
        "Canonical Field",
        "Selected Value",
        "Selected Source",
        "Candidate Values",
        "Candidate Sources",
        "Candidate Updated At",
        "Precedence Strategy",
        "Applied Rule",
        "Numeric Tolerance",
        "Conflict Detected",
        "Resolution Status",
        "Resolution Reason",
    ]
    rows = [
        [
            item.master_product_id,
            item.canonical_field,
            item.selected_value,
            item.selected_source,
            item.candidate_values,
            item.candidate_sources,
            [value.isoformat() for value in item.candidate_updated_at],
            item.precedence_strategy,
            item.applied_rule,
            item.numeric_tolerance,
            "Yes" if item.conflict_detected else "No",
            item.resolution_status,
            item.resolution_reason,
        ]
        for item in result.lineage
    ]
    _title(sheet, "Field Lineage", "Uma linha por produto e atributo canônico", len(headers))
    _table(sheet, start_row=4, headers=headers, rows=rows, name="FieldLineageTable")
    _format_data_sheet(
        sheet,
        widths=[28, 22, 24, 18, 42, 28, 34, 26, 24, 18, 16, 26, 48],
        decimal_columns=(10,),
        text_columns=(1,),
        data_row_height=30,
    )
    for row in sheet.iter_rows(min_row=5, max_col=len(headers)):
        if row[1].value == "barcode":
            row[2].number_format = "@"


def _conflicts(workbook: Workbook, result: PipelineResult) -> None:
    sheet = workbook.create_sheet("Conflict Resolution")
    headers = [
        "Master Product ID",
        "Canonical Field",
        "Candidate Values",
        "Candidate Sources",
        "Criticality",
        "Strategy",
        "Numeric Tolerance",
        "Resolution Status",
        "Selected Value",
        "Resolved",
    ]
    rows = [
        [
            item.master_product_id,
            item.canonical_field,
            item.candidate_values,
            item.candidate_sources,
            item.criticality,
            item.strategy,
            item.numeric_tolerance,
            item.resolution_status,
            item.selected_value,
            "Yes" if item.resolved else "No",
        ]
        for item in result.conflicts
    ]
    _title(
        sheet,
        "Conflict Resolution",
        "Divergências preservadas e decisões explicadas",
        len(headers),
    )
    _table(sheet, start_row=4, headers=headers, rows=rows, name="ConflictResolutionTable")
    _format_data_sheet(
        sheet,
        widths=[28, 22, 40, 28, 16, 26, 18, 28, 24, 14],
        decimal_columns=(7,),
        text_columns=(1,),
    )
    for row in sheet.iter_rows(min_row=5, max_col=len(headers)):
        row[4].fill = PatternFill("solid", fgColor=RED if row[4].value == "critical" else AMBER)


def _quarantine(workbook: Workbook, result: PipelineResult) -> None:
    sheet = workbook.create_sheet("Quarantine")
    headers = [
        "Source",
        "Available ID",
        "Row Reference",
        "Category",
        "Severity",
        "Reason",
        "Necessary Candidates",
        "Recommendation",
    ]
    rows = [
        [
            item.source,
            item.available_id,
            item.row_reference,
            item.category,
            item.severity,
            item.reason,
            item.candidates,
            item.recommendation,
        ]
        for item in result.quarantine
    ]
    _title(sheet, "Quarantine", "Registros retidos sem interromper a publicação parcial", len(headers))
    _table(sheet, start_row=4, headers=headers, rows=rows, name="QuarantineTable")
    _format_data_sheet(
        sheet,
        widths=[16, 22, 18, 28, 14, 50, 40, 48],
        text_columns=(2,),
        data_row_height=30,
    )
    for row in sheet.iter_rows(min_row=5, max_col=len(headers)):
        row[4].fill = PatternFill("solid", fgColor=RED if row[4].value == "critical" else AMBER)


def _source_quality(workbook: Workbook, result: PipelineResult) -> None:
    sheet = workbook.create_sheet("Source Quality")
    headers = [
        "Source",
        "Received",
        "Valid",
        "Quarantined",
        "Rejected",
        "Acceptance Rate",
        "Schema Drift",
        "Completeness",
        "Contributed Attributes",
    ]
    rows = [
        [
            item.source,
            item.received,
            item.valid,
            item.quarantined,
            item.rejected,
            item.acceptance_rate,
            item.drift_count,
            item.completeness / Decimal("100"),
            item.contributed_attributes,
        ]
        for item in result.source_quality
    ]
    _title(sheet, "Source Quality", "Contratos, aceitação e contribuição por fonte", len(headers))
    _table(sheet, start_row=4, headers=headers, rows=rows, name="SourceQualityTable")
    _format_data_sheet(
        sheet,
        widths=[18, 14, 14, 16, 14, 18, 16, 18, 22],
        percent_columns=(6, 8),
    )


def build_excel_report(result: PipelineResult, destination: Path) -> None:
    workbook = Workbook()
    _executive_summary(workbook, result)
    _master_catalog(workbook, result)
    _field_lineage(workbook, result)
    _conflicts(workbook, result)
    _quarantine(workbook, result)
    _source_quality(workbook, result)
    workbook.calculation.fullCalcOnLoad = True
    workbook.save(destination)
