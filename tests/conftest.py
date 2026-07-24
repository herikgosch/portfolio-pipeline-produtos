from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from examples.generate_demo_workbooks import generate
from portfolio_pipeline_produtos.config import load_config
from portfolio_pipeline_produtos.pipeline import run_pipeline


PROJECT_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def demo_root(tmp_path: Path) -> Path:
    shutil.copytree(PROJECT_ROOT / "config", tmp_path / "config")
    shutil.copytree(PROJECT_ROOT / "examples", tmp_path / "examples")
    generate(tmp_path, overwrite=True)
    return tmp_path


@pytest.fixture
def pipeline_config(demo_root: Path):
    return load_config(demo_root / "config" / "config.example.toml")


@pytest.fixture
def pipeline_result(pipeline_config):
    return run_pipeline(pipeline_config)
