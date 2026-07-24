from __future__ import annotations

import argparse
from pathlib import Path

from . import __version__
from .config import load_config
from .errors import (
    ConfigurationError,
    OutputExistsError,
    PublicationError,
    QualityGateError,
    StructuralError,
)
from .pipeline import run_pipeline
from .publication import publish


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pipeline-produtos",
        description="Integra fontes sintéticas em um catálogo mestre auditável.",
    )
    parser.add_argument("--config", default="config/config.example.toml")
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--version", action="version", version=__version__)
    return parser


def run_cli(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        config = load_config(Path(args.config))
        result = run_pipeline(config)
        if args.validate_only:
            print(
                f"Validação concluída: {len(result.published)} registros publicáveis "
                f"e {len(result.quarantine)} em quarentena."
            )
            return 0
        outputs = publish(result, config, overwrite=args.overwrite or config.overwrite)
        print(
            f"Pipeline concluído: {len(result.published)} registros publicados "
            f"em {len(outputs)} arquivos."
        )
        return 0
    except ConfigurationError as exc:
        print(f"Configuração inválida: {exc}")
        return 2
    except (StructuralError, QualityGateError) as exc:
        print(f"Processamento interrompido: {exc}")
        return 3
    except OutputExistsError as exc:
        print(str(exc))
        return 4
    except PublicationError as exc:
        print(f"Publicação não concluída: {exc}")
        return 5
    except Exception:
        print("O pipeline encontrou um erro inesperado.")
        return 5


def cli_entry() -> None:
    raise SystemExit(run_cli())


if __name__ == "__main__":
    cli_entry()
