"""
Удаление Ollama из virtual_env/packages без Django.

Вызов: ergoms package-uninstall ollama [--purge-extra]
       ergoms ollama_framework:uninstall-ollama [--purge-extra]

Скрипт оставлен для прямого вызова с --remove-models (совместимость).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEPLOYMENT_DIR = PROJECT_ROOT / 'core' / 'deployment'
if str(DEPLOYMENT_DIR) not in sys.path:
    sys.path.insert(0, str(DEPLOYMENT_DIR))

from console_tags import configure_stdio_utf8, format_console  # noqa: E402
from project_layout import packages_dir  # noqa: E402


def ollama_dir(root: Path) -> Path:
    return packages_dir(root) / 'ollama'


def ollama_models_dir(root: Path) -> Path:
    return packages_dir(root) / 'ollama_models'


def uninstall_ollama(root: Path, *, remove_models: bool = False) -> int:
    from packages.installer import uninstall_package

    return uninstall_package(root, 'ollama', purge_extra=remove_models)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description='Удаление Ollama из virtual_env/packages')
    parser.add_argument(
        '--root',
        type=Path,
        default=PROJECT_ROOT,
        help='Корень проекта ERGO MS',
    )
    parser.add_argument(
        '--remove-models',
        action='store_true',
        help='Также удалить модели из virtual_env/packages/ollama_models',
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    configure_stdio_utf8()
    args = build_parser().parse_args(argv)
    return uninstall_ollama(args.root.resolve(), remove_models=args.remove_models)


if __name__ == '__main__':
    raise SystemExit(main())
