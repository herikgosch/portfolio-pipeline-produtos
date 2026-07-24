from __future__ import annotations

import json
from pathlib import Path

import pytest
from openpyxl import load_workbook

from portfolio_pipeline_produtos.errors import OutputExistsError, PublicationError
from portfolio_pipeline_produtos.publication import publish, validate_outputs


def test_publication_creates_complete_output_set(pipeline_config, pipeline_result):
    outputs = publish(pipeline_result, pipeline_config)
    assert {path.name for path in outputs} == {
        pipeline_config.outputs.excel,
        pipeline_config.outputs.catalog_jsonl,
        pipeline_config.outputs.summary_json,
        pipeline_config.outputs.quarantine_jsonl,
    }


def test_catalog_jsonl_is_valid(pipeline_config, pipeline_result):
    publish(pipeline_result, pipeline_config)
    lines = (pipeline_config.output_directory / pipeline_config.outputs.catalog_jsonl).read_text(
        encoding="utf-8"
    ).splitlines()
    payload = [json.loads(line) for line in lines]
    assert len(payload) == len(pipeline_result.published)
    assert all("lineage" in item and "matching" in item for item in payload)


def test_quarantine_jsonl_is_valid(pipeline_config, pipeline_result):
    publish(pipeline_result, pipeline_config)
    lines = (pipeline_config.output_directory / pipeline_config.outputs.quarantine_jsonl).read_text(
        encoding="utf-8"
    ).splitlines()
    assert len([json.loads(line) for line in lines]) == len(pipeline_result.quarantine)


def test_existing_output_requires_overwrite(pipeline_config, pipeline_result):
    publish(pipeline_result, pipeline_config)
    with pytest.raises(OutputExistsError):
        publish(pipeline_result, pipeline_config)


def test_overwrite_replaces_expected_files(pipeline_config, pipeline_result):
    publish(pipeline_result, pipeline_config)
    summary = pipeline_config.output_directory / pipeline_config.outputs.summary_json
    summary.write_text("old", encoding="utf-8")
    publish(pipeline_result, pipeline_config, overwrite=True)
    assert json.loads(summary.read_text(encoding="utf-8"))["publication"]["published_records"] == 7


def test_failure_preserves_previous_outputs(pipeline_config, pipeline_result):
    outputs = publish(pipeline_result, pipeline_config)
    before = {path.name: path.read_bytes() for path in outputs}
    calls = 0

    def fail_on_second(source, destination):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError("synthetic failure")
        Path(source).replace(destination)

    with pytest.raises(PublicationError):
        publish(pipeline_result, pipeline_config, overwrite=True, replace_func=fail_on_second)
    after = {name: (pipeline_config.output_directory / name).read_bytes() for name in before}
    assert before == after


def test_transaction_directory_is_removed(pipeline_config, pipeline_result):
    publish(pipeline_result, pipeline_config)
    assert not list(pipeline_config.output_directory.glob(".publish-*"))


def test_excel_is_valid_after_publication(pipeline_config, pipeline_result):
    publish(pipeline_result, pipeline_config)
    workbook = load_workbook(
        pipeline_config.output_directory / pipeline_config.outputs.excel,
        read_only=True,
    )
    assert len(workbook.sheetnames) == 6


def test_json_outputs_are_deterministic(pipeline_config, pipeline_result):
    first = publish(pipeline_result, pipeline_config)
    first_bytes = {
        path.name: path.read_bytes()
        for path in first
        if path.suffix in {".json", ".jsonl"}
    }
    second = publish(pipeline_result, pipeline_config, overwrite=True)
    second_bytes = {
        path.name: path.read_bytes()
        for path in second
        if path.suffix in {".json", ".jsonl"}
    }
    assert first_bytes == second_bytes

