# RecSys Experiment Auditor

Единый LangGraph workflow: типизированный LLM decision gate → researcher → независимые metric/risk analysts → synthesizer → judge другого семейства → детерминированный verifier. SQLite checkpoints, episodic outcomes и verified facts с SHA/revision/TTL образуют три слоя памяти. Вывод модели не может изменить allowlist или отменить verifier.

```sh
uv sync --locked
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy src
uv build
```

Для inference нужен реальный OpenAI-compatible сервер, поддерживающий `response_format.type=json_schema`. В `configs/models.toml` укажите точные advertised model IDs: small/strong из одного семейства, judge из другого. Конфиг содержит три разных модели; имена в исходном конфиге — кандидаты для настройки, факт загрузки ими не подтверждается. HTTP timeout ограничен, автоматического fallback на mock/другую модель нет. Credentials не требуются для локального сервера; публичный API этот core не настраивает.

Глобальные CLI-параметры предшествуют subcommand:

```sh
uv run auditor --config configs/models.toml eval-models --suite evals/model-selection.jsonl
uv run auditor --config configs/models.toml demo --scenario accept
uv run auditor --config configs/models.toml demo --scenario reject
uv run auditor --config configs/models.toml demo --scenario resume
uv run auditor --config configs/models.toml audit task.json --corpus /absolute/read-only/corpus
uv run auditor --config configs/models.toml audit task.json --corpus /absolute/read-only/corpus --resume
uv run auditor verify-corpus --catalog papers.json --min-papers 30 --min-year 2025
uv run auditor verify-evidence --run-id YOUR_RUN_ID
uv run auditor metrics --port 8011
```

`demo` использует явно маркированные **fixture-данные**, но делает реальные вызовы LLM. Это демонстрация поведения агента, не эксперимент RecSys. Reject-сценарий намеренно задаёт противоречивый критерий, который детерминированный verifier обязан отклонить. Resume останавливается после research и открывает новый runtime с SQLite checkpoint. Реальные результаты RecSys передавайте через `audit task.json` с их действительными SHA.

Артефакты находятся в `artifacts/runs/<task-id>/`: неизменяемый контракт, анализы отдельных ролей, отчёты, verdict, итог. Повторный ID с изменённым контрактом запрещён; для нового эксперимента используйте новый ID. Недоступный сервер, неверная схема или исчерпание бюджета — ERROR и код возврата 2, а не фиктивный ACCEPTED. Отказной demo успешен только при фактическом REJECTED. Unit-тесты используют явно тестовый клиент, CLI не имеет режима mock.

JSONL события и OTel spans связываются run_id/trace_id/span_id. Для экспорта задайте `AUDITOR_OTLP_ENDPOINT=http://.../v1/traces`; без него spans остаются в JSONL. `/metrics` экспортирует агрегаты реальных записей вызовов, token usage только если сервер её сообщил. `auditor_gpu_sampler_available=0` означает N/A, не нулевую загрузку GPU. HTTP exporter слушает только loopback. CPU exporter относится к самому exporter, не к inference server.

Локальный стенд проверен в QEMU/HVF Ubuntu с отдельным ядром, UID1001, read-only corpus и restricted gateway: 14/14 isolation checks и 9/9 gateway checks passed. Фактические версии, raw результаты и SHA находятся в `../block2-runtime/evidence/final-runtime-index.json` и `final-artifacts-sha256.json`; observability evidence — в `../block2-observability/evidence/`. Наличие этих результатов не заменяет независимую проверку матрицы требований.

После первоначальных проверок добавлен bounded continuous runner:

```sh
uv run auditor --config ../block2-runtime/models-host.toml --artifacts ../block2-runtime/artifacts-v022 continuous-eval --baseline ../block2-runtime/artifacts-v022/model-evaluation.json --output ../block2-runtime/artifacts-v022/continuous --max-runs 2 --interval-seconds 60 --drift-threshold 0.05
uv run auditor build-reports --agent-artifacts ../block2-runtime/artifacts-v022
uv run auditor build-reports --agent-artifacts ../block2-runtime/artifacts-v022 --final --evidence-index docs/evidence-index.json
```

Continuous runner фиксирует suite/baseline/config/source fingerprints, ограничен `max-runs`, проверяет SHA/type/model/suite каждого iteration artifact при resume и не считает подменённый outcome доказательством STABLE. Базовый eval содержит 13 разработанных случаев; повтор на них после изменения схемы — regression, не unseen generalization. `evals/decision-dev-v2.jsonl` — отдельный development suite. В версии 0.2.0 Decision wire schema выражает связь choice/allowed через три полных oneOf branches; aftervalidator сохраняется. Исходные v1 отрицательные результаты не перезаписываются и интерпретируются отдельно.

Report builder создаёт **два PDF-черновика**, исходный Markdown, input SHA manifest и source archive в `artifacts/reports/draft/`. Для final требуется независимый evidence index со всеми 25 A/R criteria в статусе verified, verification notes и SHA каждого артефакта. Index сверяется до и после сборки. Победа OneTrans над baseline не является gate. Путь `docs/evidence-index.json` должен содержать независимый проверенный index; builder его не выдумывает и при отсутствии/подмене доказательств отказывает.

PDF собирается pandoc+tectonic, диаграммы Graphviz; Cyrillic fonts Arial/Menlo и пакеты TeX требуются среде. Seven C4 views и три sequence хранятся в `docs/diagrams/` как DOT/SVG/PNG. PDF renderer для визуальной проверки: `swiftc -module-cache-path /private/tmp/block2-swift-cache scripts/render_pdf.swift -o /private/tmp/block2-render-pdf`, затем `render_pdf input.pdf page output.png`. Изображения схем — технические диаграммы; screenshots должны показывать фактические runtime views.

## Зафиксированные результаты предметного Auditor 0.2.2

Frozen13×3 regression: Qwen 1.7B: 7/13, Qwen 4B: 11/13, SmolLM 3B: 12/13; все39ответов schema-valid, usage присутствует. Это повтор разработанного suite после config/prompt/schema changes, не unseen benchmark. Small/strong/judge используются по фиксированным ролям; matched all-strong workflow baseline отсутствует, поэтому выигрыш end-to-end routing/cost не заявляется.

Реальные LLM fixture demos: accept ACCEPTED(6calls), contradictory reject REJECTED(8calls), restart/resume ACCEPTED(6calls total без replay). Continuous2×39calls: STABLE/STABLE; повторный resume не добавил LLM calls. Domain audit настоящих OneTrans/hybrid metrics завершился REJECTED: модель усекла два float claims, независимый strict verifier отклонил их при ошибочно положительном judge. Контракт точности posthoc не ослаблялся. Это ограничение качества, а не успешный domain report. Raw исходные ошибки, v1/v2 и переход context8192→32768 сохранены; подробности и SHA в docs/spec.md и runtime evidence.

RecSys исходники опубликованы в https://github.com/SlavikJunior/recsys-ecommerce; remote main на проверке — f42896123c484e4cf00e4e4fda8543f9b19b5c3d. Auditor/runtime/monitoring поставляются локальными архивами; Part1 не требует их отдельной публикации. Отдельный coding-task harness и его проверенные границы описаны ниже и в `docs/harness.md`.

## Coding harness по HARNESS_SPEC

Дополнительно реализован общий coding-task harness: строгий JSON-контракт и DAG, изолированные workspaces, параллельные независимые шаги, durable SQLite checkpoints, resume без повторного запуска завершённых шагов, ограниченный repair pass и детерминированный verifier. QEMU backend запускает каждый шаг в свежем VM snapshot от непривилегированного `taskrunner`; CLI принимает только зарегистрированные command IDs и проверяет роли, инструменты и backend policy. LLM возвращают ограниченный JSON/patch формат, записи проверяются на разрешённые пути.

Проверяемые сценарии и ограничения описаны в [docs/harness.md](docs/harness.md). QEMU E2E `harness-demo-accept-v15` завершился ACCEPTED: researcher, два параллельных implementer и три отдельные проверки unit, integration, CLI E2E. Отдельный `harness-demo-reject-v5` завершился REJECTED на ложном критерии. Smoke `harness-smoke-v7` подтвердил UID 1002 и запрет чтения защищённых путей.
