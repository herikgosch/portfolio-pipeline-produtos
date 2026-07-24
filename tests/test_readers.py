from __future__ import annotations

from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook

from portfolio_pipeline_produtos.errors import StructuralError
from portfolio_pipeline_produtos.readers import read_source


def core_contract(config):
    return next(item for item in config.contracts if item.source_id == "core")


def test_three_workbooks_are_readable(pipeline_config):
    results = [read_source(contract) for contract in pipeline_config.contracts]
    assert [item[3] for item in results] == [11, 6, 7]


def test_extra_column_creates_schema_drift(pipeline_config):
    _, _, drift, _, _ = read_source(core_contract(pipeline_config))
    assert len(drift) == 1
    assert drift[0].drift_type == "unexpected_column"


def test_corrupted_workbook(pipeline_config):
    contract = core_contract(pipeline_config)
    contract.file.write_bytes(b"not a workbook")
    with pytest.raises(StructuralError):
        read_source(contract)


def test_missing_sheet(pipeline_config):
    contract = core_contract(pipeline_config)
    workbook = Workbook()
    workbook.active.title = "Other"
    workbook.save(contract.file)
    with pytest.raises(StructuralError):
        read_source(contract)


def test_missing_required_column(pipeline_config):
    contract = core_contract(pipeline_config)
    workbook = load_workbook(contract.file)
    sheet = workbook[contract.sheet]
    sheet.delete_cols(1)
    workbook.save(contract.file)
    with pytest.raises(StructuralError):
        read_source(contract)


def test_duplicate_header(pipeline_config):
    contract = core_contract(pipeline_config)
    workbook = load_workbook(contract.file)
    sheet = workbook[contract.sheet]
    sheet.cell(1, 2, sheet.cell(1, 1).value)
    workbook.save(contract.file)
    with pytest.raises(StructuralError):
        read_source(contract)


def test_empty_source(pipeline_config):
    contract = core_contract(pipeline_config)
    workbook = Workbook()
    workbook.active.title = contract.sheet
    workbook.active.append(list(contract.required_headers))
    workbook.save(contract.file)
    with pytest.raises(StructuralError):
        read_source(contract)


def test_invalid_type_is_quarantined(pipeline_config):
    contract = core_contract(pipeline_config)
    workbook = load_workbook(contract.file)
    sheet = workbook[contract.sheet]
    unit_col = [cell.value for cell in sheet[1]].index("unit") + 1
    sheet.cell(2, unit_col, "INVALID")
    workbook.save(contract.file)
    records, quarantine, _, received, _ = read_source(contract)
    assert received == 11
    assert len(records) == 9
    assert len(quarantine) == 2


def test_missing_file(pipeline_config):
    contract = core_contract(pipeline_config)
    contract.file.unlink()
    with pytest.raises(StructuralError):
        read_source(contract)


def test_negative_measure_is_quarantined(pipeline_config):
    contract = next(item for item in pipeline_config.contracts if item.source_id == "logistics")
    records, quarantine, _, _, _ = read_source(contract)
    assert len(records) == 6
    assert len(quarantine) == 1
    assert quarantine[0].category == "invalid_record"

