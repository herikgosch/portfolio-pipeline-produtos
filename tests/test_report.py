from __future__ import annotations

from datetime import date, datetime

from openpyxl import load_workbook

from portfolio_pipeline_produtos.publication import SHEET_NAMES
from portfolio_pipeline_produtos.report import build_excel_report


def test_report_has_six_sheets(tmp_path, pipeline_result):
    path = tmp_path / "report.xlsx"
    build_excel_report(pipeline_result, path)
    workbook = load_workbook(path)
    assert tuple(workbook.sheetnames) == SHEET_NAMES


def test_report_has_tables_filters_and_frozen_panes(tmp_path, pipeline_result):
    path = tmp_path / "report.xlsx"
    build_excel_report(pipeline_result, path)
    workbook = load_workbook(path)
    for name in SHEET_NAMES[1:]:
        sheet = workbook[name]
        assert sheet.tables
        assert sheet.freeze_panes == "A5"
        assert any(table.autoFilter is not None for table in sheet.tables.values())


def test_report_uses_real_dates(tmp_path, pipeline_result):
    path = tmp_path / "report.xlsx"
    build_excel_report(pipeline_result, path)
    workbook = load_workbook(path, data_only=True)
    assert isinstance(workbook["Executive Summary"]["B5"].value, (date, datetime))
    master = workbook["Master Catalog"]
    assert any(isinstance(cell.value, (date, datetime)) for cell in master[5])


def test_report_uses_explicit_formats(tmp_path, pipeline_result):
    path = tmp_path / "report.xlsx"
    build_excel_report(pipeline_result, path)
    workbook = load_workbook(path)
    assert workbook["Executive Summary"]["B10"].number_format == "0.0%"
    assert workbook["Source Quality"]["F5"].number_format == "0.0%"
    assert workbook["Master Catalog"]["J5"].number_format == "#,##0.00"


def test_report_reopens_with_expected_counts(tmp_path, pipeline_result):
    path = tmp_path / "report.xlsx"
    build_excel_report(pipeline_result, path)
    workbook = load_workbook(path, read_only=True, data_only=True)
    assert workbook["Master Catalog"].max_row - 4 == len(pipeline_result.published)
    assert workbook["Field Lineage"].max_row - 4 == len(pipeline_result.lineage)
    assert workbook["Quarantine"].max_row - 4 == len(pipeline_result.quarantine)


def test_report_contains_no_formulas(tmp_path, pipeline_result):
    path = tmp_path / "report.xlsx"
    build_excel_report(pipeline_result, path)
    workbook = load_workbook(path, data_only=False)
    assert not any(
        isinstance(cell.value, str) and cell.value.startswith("=")
        for sheet in workbook.worksheets
        for row in sheet.iter_rows()
        for cell in row
    )

