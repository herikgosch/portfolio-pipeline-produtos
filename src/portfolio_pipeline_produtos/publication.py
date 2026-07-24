from __future__ import annotations

import json
import os
import shutil
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from .errors import OutputExistsError, PublicationError
from .models import PipelineConfig, PipelineResult
from .report import build_excel_report, json_ready


SHEET_NAMES = (
    "Executive Summary",
    "Master Catalog",
    "Field Lineage",
    "Conflict Resolution",
    "Quarantine",
    "Source Quality",
)


def _master_payload(result: PipelineResult, master) -> dict[str, Any]:
    return {
        "record": {
            "master_product_id": master.master_product_id,
            **master.values,
            "source_count": master.source_count,
            "completeness_score": master.completeness_score,
            "record_status": master.record_status,
            "matching_method": master.matching_method,
            "has_conflict": master.has_conflict,
            "conflict_fields": master.conflict_fields,
            "last_updated_at": master.last_updated_at,
        },
        "matching": {
            "method": master.matching_method,
            "sources": master.sources,
        },
        "conflicts": [
            item.__dict__
            for item in result.conflicts
            if item.master_product_id == master.master_product_id
        ],
        "lineage": [
            item.__dict__
            for item in result.lineage
            if item.master_product_id == master.master_product_id
        ],
    }


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    content = "\n".join(
        json.dumps(json_ready(row), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        for row in rows
    )
    if content:
        content += "\n"
    path.write_text(content, encoding="utf-8", newline="\n")


def _write_outputs(result: PipelineResult, config: PipelineConfig, directory: Path) -> set[str]:
    names = config.outputs
    build_excel_report(result, directory / names.excel)
    _write_jsonl(
        directory / names.catalog_jsonl,
        [_master_payload(result, master) for master in result.published],
    )
    summary = {
        "reference_date": result.reference_date,
        "configuration_version": result.configuration_version,
        "indicators": result.indicators,
        "source_quality": [item.__dict__ for item in result.source_quality],
        "schema_drift": [item.__dict__ for item in result.schema_drift],
        "conflicts": [item.__dict__ for item in result.conflicts],
        "publication": {
            "published_records": len(result.published),
            "evaluated_records": len(result.masters),
            "status": "partial_success" if result.quarantine else "success",
        },
        "quarantine": {
            "records": len(result.quarantine),
            "categories": sorted({item.category for item in result.quarantine}),
        },
        "strategies": sorted(
            {item.precedence_strategy for item in result.lineage}
        ),
    }
    (directory / names.summary_json).write_text(
        json.dumps(json_ready(summary), ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    written = {names.excel, names.catalog_jsonl, names.summary_json}
    if result.quarantine:
        _write_jsonl(
            directory / names.quarantine_jsonl,
            [item.__dict__ for item in result.quarantine],
        )
        written.add(names.quarantine_jsonl)
    return written


def validate_outputs(
    result: PipelineResult,
    config: PipelineConfig,
    directory: Path,
    written: set[str],
) -> None:
    expected = {
        config.outputs.excel,
        config.outputs.catalog_jsonl,
        config.outputs.summary_json,
    }
    if result.quarantine:
        expected.add(config.outputs.quarantine_jsonl)
    actual = {path.name for path in directory.iterdir() if path.is_file()}
    if actual != expected or written != expected:
        raise PublicationError("O conjunto temporário de saídas é inconsistente.")
    workbook = load_workbook(directory / config.outputs.excel, read_only=True, data_only=True)
    try:
        if tuple(workbook.sheetnames) != SHEET_NAMES:
            raise PublicationError("O relatório temporário não possui as seis abas esperadas.")
        if workbook["Master Catalog"].max_row - 4 != len(result.published):
            raise PublicationError("O catálogo Excel não corresponde à publicação.")
    finally:
        workbook.close()
    summary = json.loads((directory / config.outputs.summary_json).read_text(encoding="utf-8"))
    if summary["publication"]["published_records"] != len(result.published):
        raise PublicationError("O resumo JSON não corresponde à publicação.")
    catalog_lines = [
        json.loads(line)
        for line in (directory / config.outputs.catalog_jsonl)
        .read_text(encoding="utf-8")
        .splitlines()
        if line
    ]
    if len(catalog_lines) != len(result.published):
        raise PublicationError("O catálogo JSONL não corresponde à publicação.")
    if result.quarantine:
        quarantine_lines = [
            json.loads(line)
            for line in (directory / config.outputs.quarantine_jsonl)
            .read_text(encoding="utf-8")
            .splitlines()
            if line
        ]
        if len(quarantine_lines) != len(result.quarantine):
            raise PublicationError("O JSONL de quarentena não corresponde ao resultado.")


def publish(
    result: PipelineResult,
    config: PipelineConfig,
    *,
    overwrite: bool = False,
    replace_func: Callable[[str | Path, str | Path], None] = os.replace,
) -> tuple[Path, ...]:
    output_dir = config.output_directory
    output_dir.mkdir(parents=True, exist_ok=True)
    all_names = (
        config.outputs.excel,
        config.outputs.catalog_jsonl,
        config.outputs.summary_json,
        config.outputs.quarantine_jsonl,
    )
    official = {name: output_dir / name for name in all_names}
    if not overwrite and any(path.exists() for path in official.values()):
        raise OutputExistsError("Uma saída já existe; use --overwrite.")
    transaction = Path(tempfile.mkdtemp(prefix=".publish-", dir=output_dir))
    snapshots = {
        name: path.read_bytes()
        for name, path in official.items()
        if path.exists()
    }
    changed: list[str] = []
    try:
        written = _write_outputs(result, config, transaction)
        validate_outputs(result, config, transaction, written)
        for name in all_names:
            destination = official[name]
            staged = transaction / name
            if staged.exists():
                replace_func(staged, destination)
                changed.append(name)
            elif destination.exists():
                destination.unlink()
                changed.append(name)
        return tuple(official[name] for name in sorted(written))
    except (OutputExistsError, PublicationError):
        raise
    except Exception as exc:
        for name in changed:
            destination = official[name]
            if name in snapshots:
                restore = transaction / f".restore-{name}"
                restore.write_bytes(snapshots[name])
                os.replace(restore, destination)
            elif destination.exists():
                destination.unlink()
        raise PublicationError("A publicação falhou e as saídas anteriores foram preservadas.") from exc
    finally:
        shutil.rmtree(transaction, ignore_errors=True)

