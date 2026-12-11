<!-- ERGO MS: начало общего блока -->
Этот блок действует в составе ERGO MS при наличии `../../.codex-project-instructions` относительно корня подмодуля. При отдельном клонировании подмодуля применяй его инструкции ниже.

# ergo_ms — инструкции для Codex

Файлы Excel (`.xlsx`, `.xls`, `.xlsm`) создавай только по явной просьбе пользователя. Выгрузки CSV и TSV как самостоятельный результат тоже создавай только по явной просьбе. Краткие сводки и таблицы можно показать в чате.

Перед работой прочитай [общие правила проекта](../../.codex/CODEX.md). В этот файл сборщик включает корневые правила с `alwaysApply: true`. Для каждого затронутого модуля прочитай также `modules/<имя>/AGENTS.md`, если он есть.

При запуске из подмодуля Codex загружает общий блок из его `AGENTS.md` вместе с инструкциями самого подмодуля. При изменении корневого `AGENTS.md` обнови общие блоки утилитой `.codex/scripts/sync_submodule_agents.py` в тех подмодулях, которые обновляешь.

Хуки проекта описаны в [`.codex/hooks.json`](../../.codex/hooks.json). Codex запускает проектный хук после того, как пользователь подтвердит доверие к его текущей версии. Проверить статус можно командой `/hooks` в Codex CLI.

`SessionStart` обновляет копии правил из `.cursor/rules/*.mdc` и `modules/<имя>/.cursor/rules/*.mdc`. Хуки `UserPromptSubmit` и `PreToolUse` подбирают правила по `globs`, когда распознают явный путь к файлу в запросе или вызове инструмента.

Перед созданием нового чата через `create_thread` вызови `list_projects` и укажи пути к затронутым файлам в задании. Если новый чат открывается в этой же локальной рабочей копии, хук отправителя приложит подходящие правила модулей к первому сообщению.

[Оглавление в репозитории](../../.codex/rules-index.md) ведёт к исходным правилам и доступно сразу после клонирования. Если хук не передал нужный текст, открой подходящее правило из оглавления или из `modules/<имя>/.cursor/rules/`. В рабочей копии хук также формирует [подробное оглавление](../../.codex/rules/rules-index.md) с правилами установленных модулей и локальными `*.local.mdc` для доступа к кластеру, SSH и VPN.

Меняй правила в исходных `.mdc`. После правок запусти из корня проекта `python3 -B .codex/scripts/sync_codex_rules.py`. В Windows с проектным окружением используй `.\virtual_env\python\Scripts\python.exe -B .codex/scripts/sync_codex_rules.py`. Флаг `--check` проверяет документы Codex, которые хранятся в Git. Флаг `--runtime-only` обновляет локальные копии и подробное оглавление.
<!-- ERGO MS: конец общего блока -->

# ollama_framework — инструкции агенту

Единая точка runtime-вызовов Ollama и ops-управления сервером в ERGO MS.

## Куда смотреть

- Как должен работать модуль — `BEHAVIOR.md`
- Правила Cursor модуля — `.cursor/rules/ollama-framework.mdc`
- README и `ergoms.help.yaml`
- Мост — `api/integrations.py`
- Ops — `deployment/`, команды `ergoms ollama_framework:…`
- Env ops — `deployment/paths.py` (`read_env`: process → module `.env` → корневой `.env`)

## Запрещено

- Прямой httpx / ollama SDK к `:11434` из других модулей
- `from modules.ollama_framework…` в других модулях (только ModuleBridge)
- Правки classifier ядра ради учёта процесса — только `process_roles.yaml` / `host_lifecycle.yaml` этого модуля (`reserve_host_budget`, `reserve_vram_mb` для бюджета Celery)

## Обязательно

- Вызовы LLM из других модулей — `bridge.call('ollama_framework.<op>', …)`
- HTTP к Ollama уважает `ERGO_HTTP_TRUST_ENV` / `NO_PROXY` из `env/modules.env` (по умолчанию без HTTP_PROXY)
- Вынос API/worker модуля: `api/bridge_manifest.yaml`, `api/schema.yaml` (`isolated: true`); в `host_lifecycle.yaml` / `process_roles.yaml` рядом с демоном `ergo-ollama` есть `install-module-service` для api и worker
- Внутри модуля — `create_client` / runtime / transport
- Транспорт потребителя — `OLLAMA_FRAMEWORK_TRANSPORT=local|http`
- REST: status/models — право `ollama_framework_view`; generate/chat/embed — `ollama_framework_llm`
- Модели setup-full — hook `ollama_models.yaml`; loader в `deployment/ollama_models_loader.py`, pull — `ergoms ollama_framework:pull-setup-models` (фоновый и foreground serve пишут в `logs/ollama-serve.log` через `log_env` / `ERGO_LOG_FILE_OLLAMA`, не `stderr=PIPE`); в конце `setup-full` ядро останавливает serve через `host_lifecycle.yaml` → `stop_commands`
- Foreground `start-ollama` на Windows — Job Object `KILL_ON_JOB_CLOSE` + `CREATE_BREAKAWAY_FROM_JOB` (иначе в терминале Cursor serve переживает закрытие вкладки); фоновый `start_ollama_background` по-прежнему переживает выход родителя
- Embed: сначала `/api/embed`, при 404/501 — fallback на legacy `/api/embeddings` (`prompt`); alias семейства (`embeddinggemma` → `:latest`) логировать один раз на клиент, не на каждый вызов
- Chat с `format`: клиент ставит `think=low`. У gpt-oss bool `think` игнорируется; длинное рассуждение съедает `num_predict`, и вместо JSON приходит проза
- `pull-setup-models` качает только библиотеку Ollama. Снимки Hugging Face `org/name` в `OLLAMA_EMBEDDINGS_MODEL` не тянутся через `ollama pull`: loader берёт `default` из yaml (`embeddinggemma`). Веса Hub — hook `huggingface_models.yaml` и `ergoms pull-huggingface-models`
- Serve слушает `127.0.0.1` (`OLLAMA_HOST` в `build_ollama_env`); LAN — только явным `OLLAMA_HOST=0.0.0.0:11434`
- `OLLAMA_NO_CLOUD=1` остаётся. Файл `id_ed25519` в `virtual_env/cache/ollama/home/.ollama/` при старте не удалять: `ollama pull` открывает его, даже когда облако выключено
- Документация модуля — синхронизировать с кодом (корневой `module-docs.mdc`)

## Команды

```bash
ergoms ollama_framework:install-ollama
ergoms ollama_framework:pull-setup-models
ergoms ollama_framework:start-ollama
ergoms ollama_framework:ollama-status
ergoms help module ollama_framework
```
