"""JSON adapter for the shared index; downloads remain in the existing ops."""

import argparse
from contextlib import redirect_stdout
import json
import re
import subprocess
import tempfile
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / 'core/deployment'))

from modules.ollama_framework.deployment.model_store import inspect_model  # noqa: E402
from modules.ollama_framework.deployment.ollama_models_loader import load_resolved_models, ResolvedOllamaModel  # noqa: E402
from modules.ollama_framework.deployment.pull_setup_models import pull_models  # noqa: E402


def _publish(root, tag, artifact):
    from core.shared.tools.artifacts import digest
    from modules.ollama_framework.deployment.ollama_ops import OllamaOps
    from modules.ollama_framework.deployment.paths import build_ollama_env, get_ollama_executable, get_ollama_base_url
    from runtime_requirements.phase import updating

    if not updating() or root != PROJECT_ROOT.resolve() or not artifact:
        raise ValueError('Публикация модели разрешена только при обновлении системы')
    folder = root / 'virtual_env' / 'trained_models' / 'artifacts'
    if (artifact.resolve() != artifact or not artifact.is_relative_to(folder)
            or len(artifact.relative_to(folder).parts) != 3 or artifact.suffix != '.gguf'
            or not re.fullmatch(r'[a-z0-9][a-z0-9_-]*:[a-f0-9]{16}', tag)
            or tag != f'{artifact.parent.name}:{artifact.stem[:16]}' or digest(artifact) != artifact.stem):
        raise ValueError('Неверная версия или контрольная сумма GGUF')
    binary = get_ollama_executable(root)
    if not binary:
        raise ValueError('Ollama не установлен')
    ops = OllamaOps()
    ops.ensure_ollama_running()
    client = ops.get_ollama_client()
    if not ops.is_model_installed(tag):
        with tempfile.TemporaryDirectory(dir=artifact.parent) as work:
            modelfile = Path(work) / 'Modelfile'
            modelfile.write_text(f'FROM ../{artifact.name}\n', encoding='utf-8')
            result = subprocess.run([str(binary), 'create', tag, '-f', str(modelfile)],
                                    cwd=work, env=build_ollama_env({'OLLAMA_HOST': get_ollama_base_url()}, root),
                                    stdin=subprocess.DEVNULL, stdout=sys.stderr, timeout=3600)
            if result.returncode:
                raise RuntimeError('Ollama не зарегистрировал версию')
    client.show(tag)
    client.generate(model=tag, prompt=' ', options={'num_predict': 1}, keep_alive=0)
    return {'published': tag}


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['list', 'resolve', 'install', 'publish'])
    parser.add_argument('--root', type=Path, default=PROJECT_ROOT)
    parser.add_argument('--artifact', type=Path)
    parser.add_argument('--model', default='')
    parser.add_argument('--force', action='store_true')
    args = parser.parse_args(argv)
    root = args.root.resolve()
    try:
        if args.action == 'publish':
            with redirect_stdout(sys.stderr):
                result = _publish(root, args.model, args.artifact)
        elif args.action == 'list':
            models = []
            for model in load_resolved_models(str(root)):
                models.append({**inspect_model(root, model.name), 'required':model.required,
                               'source_module':model.source_module, 'source_file':model.source_file})
            result = {'models':models}
        else:
            if args.action == 'install':
                if root != PROJECT_ROOT.resolve():
                    raise ValueError('Установка моделей требует кода провайдера из выбранного корня')
                with redirect_stdout(sys.stderr):
                    code = pull_models(root, (ResolvedOllamaModel(name=args.model),), force=args.force)
                if code:
                    return code
            result = inspect_model(root, args.model)
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except (OSError, ValueError, RuntimeError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
