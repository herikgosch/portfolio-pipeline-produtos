from __future__ import annotations

from decimal import Decimal


def test_demo_counts(pipeline_result):
    assert len(pipeline_result.masters) == 8
    assert len(pipeline_result.published) == 7
    assert len(pipeline_result.quarantine) == 7


def test_demo_match_methods(pipeline_result):
    indicators = pipeline_result.indicators
    assert indicators["exact_matches"] == 3
    assert indicators["normalized_matches"] == 1
    assert indicators["alias_matches"] == 2
    assert indicators["single_source_records"] == 2


def test_demo_source_distribution(pipeline_result):
    indicators = pipeline_result.indicators
    assert indicators["products_from_three_sources"] == 4
    assert indicators["products_from_two_sources"] == 2
    assert indicators["products_from_one_source"] == 2


def test_demo_conflicts(pipeline_result):
    indicators = pipeline_result.indicators
    assert indicators["resolved_conflicts"] >= 3
    assert indicators["unresolved_conflicts"] == 1


def test_demo_publication_rate(pipeline_result):
    assert pipeline_result.indicators["global_publication_rate"] == Decimal("0.8750")


def test_schema_drift_metric(pipeline_result):
    assert pipeline_result.indicators["schema_drift_by_source"] == {"core": 1}


def test_source_quality_rates_are_decimal(pipeline_result):
    assert all(isinstance(item.acceptance_rate, Decimal) for item in pipeline_result.source_quality)
