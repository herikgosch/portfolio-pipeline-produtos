from __future__ import annotations

import json
from dataclasses import replace
from decimal import Decimal

import pytest
from openpyxl import load_workbook

from portfolio_pipeline_produtos.errors import QualityGateError, StructuralError
from portfolio_pipeline_produtos.pipeline import run_pipeline


def test_complete_integration(pipeline_config, pipeline_result):
    assert len(pipeline_result.source_quality) == 3
    assert pipeline_result.configuration_version == pipeline_config.configuration_version
    assert {item.master_product_id for item in pipeline_result.published} >= {
        "A001",
        "A002",
        "A003",
        "A004",
        "A008",
        "A010",
        "MASTER_COMMERCIAL_B009",
    }


def test_critical_conflict_is_not_published(pipeline_result):
    critical = next(item for item in pipeline_result.masters if item.master_product_id == "A005")
    assert critical.record_status == "quarantined"
    assert critical not in pipeline_result.published


def test_alias_group_has_three_sources(pipeline_result):
    item = next(master for master in pipeline_result.masters if master.master_product_id == "A003")
    assert item.source_count == 3
    assert item.matching_method == "alias"


def test_normalized_group(pipeline_result):
    item = next(master for master in pipeline_result.masters if master.master_product_id == "A002")
    assert item.matching_method == "normalized"


def test_single_source_product_is_allowed(pipeline_result):
    item = next(
        master
        for master in pipeline_result.published
        if master.master_product_id == "MASTER_COMMERCIAL_B009"
    )
    assert item.source_count == 1
    assert item.record_status == "published_with_warning"


def test_pipeline_determinism(pipeline_config):
    first = run_pipeline(pipeline_config)
    second = run_pipeline(pipeline_config)
    assert first == second


def test_source_below_minimum_fails(pipeline_config):
    contracts = tuple(
        replace(item, minimum_acceptance_rate=Decimal("0.99"))
        if item.source_id == "core"
        else item
        for item in pipeline_config.contracts
    )
    with pytest.raises(QualityGateError):
        run_pipeline(replace(pipeline_config, contracts=contracts))


def test_global_rate_below_minimum_fails(pipeline_config):
    with pytest.raises(QualityGateError):
        run_pipeline(
            replace(pipeline_config, minimum_global_publication_rate=Decimal("0.99"))
        )


def test_missing_workbook_is_structural_error(pipeline_config):
    pipeline_config.contracts[0].file.unlink()
    with pytest.raises(StructuralError):
        run_pipeline(pipeline_config)


def test_schema_drift_does_not_block_demo(pipeline_result):
    assert pipeline_result.schema_drift
    assert len(pipeline_result.published) == 7


def test_quarantine_does_not_fail_global_pipeline(pipeline_result):
    assert pipeline_result.quarantine
    assert pipeline_result.published


def test_master_ids_are_ordered(pipeline_result):
    ids = [item.master_product_id for item in pipeline_result.masters]
    assert ids == sorted(ids)

