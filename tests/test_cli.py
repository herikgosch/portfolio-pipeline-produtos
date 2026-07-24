from __future__ import annotations

from pathlib import Path

import pytest

from portfolio_pipeline_produtos.cli import run_cli
from portfolio_pipeline_produtos.publication import publish


def test_validate_only(demo_root, capsys):
    code = run_cli(["--config", str(demo_root / "config" / "config.example.toml"), "--validate-only"])
    assert code == 0
    assert "Validação concluída" in capsys.readouterr().out
    assert not (demo_root / "runtime" / "master_product_catalog.xlsx").exists()


def test_pipeline_execution(demo_root, capsys):
    code = run_cli(["--config", str(demo_root / "config" / "config.example.toml")])
    assert code == 0
    assert "Pipeline concluído" in capsys.readouterr().out


def test_output_exists_code(demo_root):
    args = ["--config", str(demo_root / "config" / "config.example.toml")]
    assert run_cli(args) == 0
    assert run_cli(args) == 4


def test_overwrite(demo_root):
    args = ["--config", str(demo_root / "config" / "config.example.toml")]
    assert run_cli(args) == 0
    assert run_cli([*args, "--overwrite"]) == 0


def test_missing_config_code(tmp_path):
    assert run_cli(["--config", str(tmp_path / "missing.toml")]) == 2


def test_structural_error_code(demo_root):
    (demo_root / "runtime" / "input" / "source_a_core.xlsx").unlink()
    assert run_cli(["--config", str(demo_root / "config" / "config.example.toml")]) == 3


def test_quality_gate_code(demo_root):
    config = demo_root / "config" / "config.example.toml"
    config.write_text(
        config.read_text(encoding="utf-8").replace(
            'minimum_global_publication_rate = "0.50"',
            'minimum_global_publication_rate = "0.99"',
        ),
        encoding="utf-8",
    )
    assert run_cli(["--config", str(config)]) == 3


def test_version(capsys):
    with pytest.raises(SystemExit) as exc:
        run_cli(["--version"])
    assert exc.value.code == 0
    assert "0.1.0" in capsys.readouterr().out


def test_messages_do_not_expose_absolute_paths(demo_root, capsys):
    run_cli(["--config", str(demo_root / "config" / "config.example.toml"), "--validate-only"])
    output = capsys.readouterr().out
    assert str(demo_root) not in output
    local_users_root = "".join((chr(67), chr(58), chr(92), "Users"))
    assert local_users_root not in output


def test_unexpected_error_code(monkeypatch, demo_root):
    monkeypatch.setattr("portfolio_pipeline_produtos.cli.run_pipeline", lambda config: 1 / 0)
    assert run_cli(["--config", str(demo_root / "config" / "config.example.toml")]) == 5
