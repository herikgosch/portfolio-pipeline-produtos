from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill


SOURCE_LAYOUT = {
    "core": ("source_a_core.xlsx", "Core Catalog"),
    "commercial": ("source_b_commercial.xlsx", "Commercial Attributes"),
    "logistics": ("source_c_logistics.xlsx", "Logistics Attributes"),
}


def _headers(rows: list[dict[str, Any]]) -> list[str]:
    ordered: list[str] = []
    for row in rows:
        for key in row:
            if key not in ordered:
                ordered.append(key)
    return ordered


def generate(project_root: Path, *, overwrite: bool = False) -> list[Path]:
    source_file = project_root / "examples" / "demo_sources.json"
    payload = json.loads(source_file.read_text(encoding="utf-8"))
    output_dir = project_root / "runtime" / "input"
    output_dir.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []

    for source_id, (filename, sheet_name) in SOURCE_LAYOUT.items():
        destination = output_dir / filename
        if destination.exists() and not overwrite:
            raise FileExistsError("Uma fonte sintética já existe; use --overwrite.")
        rows = payload[source_id]
        headers = _headers(rows)
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = sheet_name
        sheet.append(headers)
        for row in rows:
            sheet.append([row.get(header) for header in headers])
        header_fill = PatternFill("solid", fgColor="17365D")
        for cell in sheet[1]:
            cell.font = Font(color="FFFFFF", bold=True)
            cell.fill = header_fill
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for column in sheet.columns:
            width = min(max(len(str(cell.value or "")) for cell in column) + 2, 34)
            sheet.column_dimensions[column[0].column_letter].width = max(width, 12)
        workbook.save(destination)
        created.append(destination)
    return created


def main() -> int:
    parser = argparse.ArgumentParser(description="Gera três fontes sintéticas.")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    try:
        paths = generate(root, overwrite=args.overwrite)
    except FileExistsError as exc:
        print(str(exc))
        return 4
    print(f"Fontes sintéticas geradas: {len(paths)}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
