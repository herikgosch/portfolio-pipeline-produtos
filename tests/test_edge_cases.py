from __future__ import annotations

import ast
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "src" / "portfolio_pipeline_produtos"


def source_text() -> str:
    return "\n".join(path.read_text(encoding="utf-8") for path in sorted(SOURCE.glob("*.py")))


def test_no_eval_or_exec():
    for path in SOURCE.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        calls = [
            node.func.id
            for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        ]
        assert "eval" not in calls
        assert "exec" not in calls


def test_no_dynamic_imports():
    text = source_text()
    assert "import_module(" not in text
    assert "__import__(" not in text


def test_no_network_library():
    tree = ast.parse(source_text())
    imported = {
        alias.name.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    }
    assert imported.isdisjoint({"requests", "urllib3", "httpx", "socket"})


def test_no_fuzzy_matching_or_machine_learning():
    text = source_text().casefold()
    forbidden = ("levenshtein", "rapidfuzz", "fuzzywuzzy", "scikit", "sklearn")
    assert all(term not in text for term in forbidden)


def test_no_pandas_or_numpy():
    text = source_text()
    assert "import pandas" not in text
    assert "import numpy" not in text


def test_no_absolute_local_paths_in_public_files():
    text = "\n".join(
        path.read_text(encoding="utf-8", errors="ignore")
        for path in ROOT.rglob("*")
        if path.is_file() and path.suffix in {".py", ".toml", ".md", ".txt", ".yml", ".json"}
    )
    windows_user_root = "C:" + chr(92) + "Users"
    posix_home_root = "/" + "home" + "/"
    assert windows_user_root not in text
    assert posix_home_root not in text


def test_runtime_is_ignored():
    ignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "runtime/" in ignore
    assert "*.xlsx" in ignore
    assert "*.jsonl" in ignore


def test_no_license_is_present():
    assert not any(path.name.upper().startswith(("LICENSE", "LICENCE")) for path in ROOT.iterdir())


def test_configuration_contains_no_credentials():
    text = "\n".join(path.read_text(encoding="utf-8") for path in (ROOT / "config").glob("*.toml"))
    for term in ("password =", "secret =", "token =", "api_key ="):
        assert term not in text.casefold()


def test_only_expected_runtime_location_is_used():
    text = source_text()
    assert "output_directory.name != \"runtime\"" in text
