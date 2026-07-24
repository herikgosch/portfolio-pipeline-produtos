from __future__ import annotations

from pathlib import Path

import pytest

from portfolio_pipeline_produtos.config import load_config
from portfolio_pipeline_produtos.errors import ConfigurationError


def config_path(root: Path) -> Path:
    return root / "config" / "config.example.toml"


def test_valid_configuration(demo_root):
    config = load_config(config_path(demo_root))
    assert len(config.contracts) == 3
    assert len(config.precedence) == 13
    assert config.output_directory == demo_root / "runtime"


def test_missing_configuration(tmp_path):
    with pytest.raises(ConfigurationError):
        load_config(tmp_path / "config" / "missing.toml")


def test_invalid_toml(demo_root):
    config_path(demo_root).write_text("[broken", encoding="utf-8")
    with pytest.raises(ConfigurationError):
        load_config(config_path(demo_root))


@pytest.mark.parametrize(
    "value",
    [
        "".join((chr(67), chr(58), chr(92), "temp", chr(92), "source.xlsx")),
        "".join((chr(47), "tmp", chr(47), "source.xlsx")),
    ],
)
def test_absolute_source_path_is_rejected(demo_root, value):
    path = config_path(demo_root)
    text = path.read_text(encoding="utf-8").replace(
        "runtime/input/source_a_core.xlsx", value.replace("\\", "\\\\")
    )
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ConfigurationError):
        load_config(path)


def test_traversal_is_rejected(demo_root):
    path = config_path(demo_root)
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "runtime/input/source_a_core.xlsx", "../source.xlsx"
        ),
        encoding="utf-8",
    )
    with pytest.raises(ConfigurationError):
        load_config(path)


def test_output_must_be_runtime(demo_root):
    path = config_path(demo_root)
    path.write_text(
        path.read_text(encoding="utf-8").replace('output_directory = "runtime"', 'output_directory = "output"'),
        encoding="utf-8",
    )
    with pytest.raises(ConfigurationError):
        load_config(path)


def test_duplicate_source_is_rejected(demo_root):
    mappings = demo_root / "config" / "mappings.example.toml"
    text = mappings.read_text(encoding="utf-8").replace(
        'id = "commercial"', 'id = "core"', 1
    )
    mappings.write_text(text, encoding="utf-8")
    with pytest.raises(ConfigurationError):
        load_config(config_path(demo_root))


def test_unknown_canonical_field_is_rejected(demo_root):
    mappings = demo_root / "config" / "mappings.example.toml"
    mappings.write_text(
        mappings.read_text(encoding="utf-8").replace(
            'canonical_field = "product_name"', 'canonical_field = "unknown_field"', 1
        ),
        encoding="utf-8",
    )
    with pytest.raises(ConfigurationError):
        load_config(config_path(demo_root))


def test_unknown_precedence_strategy_is_rejected(demo_root):
    path = demo_root / "config" / "precedence.example.toml"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            'strategy = "preferred_then_fallback"', 'strategy = "custom_code"', 1
        ),
        encoding="utf-8",
    )
    with pytest.raises(ConfigurationError):
        load_config(config_path(demo_root))


def test_negative_tolerance_is_rejected(demo_root):
    path = demo_root / "config" / "precedence.example.toml"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            'numeric_tolerance = "0.05"', 'numeric_tolerance = "-0.05"', 1
        ),
        encoding="utf-8",
    )
    with pytest.raises(ConfigurationError):
        load_config(config_path(demo_root))


def test_unknown_precedence_source_is_rejected(demo_root):
    path = demo_root / "config" / "precedence.example.toml"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            'sources = ["commercial"]', 'sources = ["unknown"]', 1
        ),
        encoding="utf-8",
    )
    with pytest.raises(ConfigurationError):
        load_config(config_path(demo_root))


def test_duplicate_alias_is_rejected(demo_root):
    path = demo_root / "config" / "aliases.example.toml"
    first = """
[[aliases]]
source = "commercial"
source_id = "B003"
canonical_id = "A003"
"""
    path.write_text(path.read_text(encoding="utf-8") + first, encoding="utf-8")
    with pytest.raises(ConfigurationError):
        load_config(config_path(demo_root))


def test_circular_alias_is_rejected(demo_root):
    path = demo_root / "config" / "aliases.example.toml"
    path.write_text(
        """version = "1.0"
[[aliases]]
source = "commercial"
source_id = "A100"
canonical_id = "A200"
[[aliases]]
source = "logistics"
source_id = "A200"
canonical_id = "A100"
""",
        encoding="utf-8",
    )
    with pytest.raises(ConfigurationError):
        load_config(config_path(demo_root))


@pytest.mark.parametrize("rate", ["-0.1", "1.1", "invalid"])
def test_invalid_quality_limit(demo_root, rate):
    path = config_path(demo_root)
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            'minimum_global_publication_rate = "0.50"',
            f'minimum_global_publication_rate = "{rate}"',
        ),
        encoding="utf-8",
    )
    with pytest.raises(ConfigurationError):
        load_config(path)
