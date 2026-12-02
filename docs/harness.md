# Coding-task harness

## Назначение и границы

Это отдельный workflow для выполнения ограниченных инженерных задач. Он дополняет RecSys Experiment Auditor, не переименовывая его аналитические роли в implementers. Harness не выдаёт LLM произвольный shell: контракт перечисляет роли, задачи, зависимости, разрешённые write scopes, acceptance criteria и идентификаторы команд. Backend сопоставляет эти идентификаторы с локальным доверенным registry.

Предметные измерения Auditor выполнены на версии 0.2.2. Coding harness и его QEMU E2E `accept-v15`/`reject-v5` относятся к исходникам 0.2.3; они не меняют исторические результаты предметного эксперимента.

## Поток выполнения

1. Pydantic валидирует строгий контракт, уникальность ID, ссылки зависимостей, защищённые входы и лимиты бюджета. Хэши входных файлов сохраняются и сверяются при resume.
2. Planner проверяет DAG и независимость параллельных implementer scopes.
3. Каждый шаг запускается в отдельном workspace; зависимый шаг наследует результаты предшественников в порядке DAG, а для независимых шагов используется bounded parallelism.
4. QEMU backend создаёт отдельный VM snapshot на шаг и передаёт только объявленные входы. Guest `taskrunner` непривилегированный; egress ограничен inference gateway.
5. LLM исследует задачу или выдаёт JSON patch по allowlisted путям. Worker проверяет формат, размер, пути и изменённые файлы.
6. Verifier выполняет только зарегистрированные проверки. Harness сохраняет результат, stdout/stderr и checkpoint; `--resume` сверяет fingerprint и пропускает завершённые шаги.
7. Каждый acceptance criterion привязан к отдельной команде verifier. Для старых контрактов с одной командой ID выводится автоматически. При неуспехе допускается ограниченное число repair attempts; итог `accepted`/`rejected` не генерируется свободным текстом модели.

## Реальные прогоны

Evidence сохранено в `artifacts/` и проектах fixture.

| Сценарий | Результат | Что подтверждено |
|---|---|---|
| `harness-demo-accept-v15` | ACCEPTED, 50.151 s | Qwen3 1.7B researcher; два параллельных Qwen3 4B implementer внесли два ненулевых diff; QEMU verifier выполнил unit, integration и CLI E2E. |
| `harness-demo-reject-v5` | REJECTED, 12.182 s | Заведомо ложный assertion `2 + 2 == 5` завершился кодом 1; criterion отмечен failed. |
| `harness-guest-smoke-v7` | ACCEPTED, 11.833 s | `taskrunner` UID 1002; чтение corpus, auditor runtime/home и artifact roots запрещено; model config доступен; smoke unit test прошёл. |

Результаты accept/reject: `artifacts/harness-demo-v15/tasks/harness-demo-accept-v15/verdict.json` и `artifacts/harness-reject-v5/tasks/harness-demo-reject-v5/verdict.json`. Полные команды, логи, манифест входов, права и хэши core/worker/host adapter находятся рядом в `run-metadata.json` и других файлах задачи. `accept-v15` зафиксировал 6 команд, 0 ретраев, 5584 входных и 289 выходных токенов; три защищённых файла тестов совпали по SHA с исходными. Денежная стоимость не указана, потому что локальному inference не задан тариф. Sandbox smoke находится в `artifacts/harness-smoke/tasks/harness-guest-smoke-v7/`; общие VM isolation checks — в `../block2-runtime/artifacts/isolation-probe.json`. Предыдущий `accept-v5` заменён: один из двух implementer тогда вернул пустой diff, поэтому тот прогон не служит доказательством двух содержательных изменений.

Предыдущий `accept-v9` корректно завершился REJECTED: модель дважды вернула невалидный JSON для шага `implement-greeting`; verifier обнаружил непрошедший тест. План v10 уточняет ожидаемый формат результата. Ошибки и попытки v9 сохранены в `artifacts/harness-demo-v9/`; этот отказ не пересчитан как успех.

## Сверка с Definition of Done

| Требование HARNESS_SPEC | Статус | Проверяемое доказательство |
|---|---|---|
| Контракт валидируется до запуска | Проверено | `tests/test_harness.py::test_contract_rejects_unmapped_acceptance_criterion`; `plan-task` валидирует контракт до запуска backend. |
| DAG исполняется с зависимостями | Проверено | `tests/test_harness.py::test_contract_builds_independent_dag_and_verifier_last`; `test_independent_implementers_run_concurrently_and_reach_verifier`. |
| Параллельные исполнители изолированы по workspace/правам | Проверено на fixture и QEMU smoke | `accept-v15` содержит два разных ненулевых diff; `harness-guest-smoke-v7` и `../block2-runtime/artifacts/isolation-probe.json` подтверждают конкретную VM policy. |
| Артефакты переживают restart | Проверено unit-тестом | `tests/test_harness.py::test_interrupted_run_resumes_from_persisted_task_state`; живой QEMU restart/resume E2E отдельно не заявляется. |
| Tool policy принудительно ограничивает команды | Проверено на worker/backend | `../block2-runtime/tests/test_harness_worker.py::test_guest_worker_rejects_task_supplied_command`; backend сверяет command IDs и роли с registry, пустой implementer diff отклоняется. |
| Есть успешный и корректный отказной E2E | Проверено в QEMU | `accept-v15` ACCEPTED после unit + integration + CLI E2E; `reject-v5` REJECTED на ложном критерии. |
| Ретраи ограничены и причины сохраняются | Реализовано; отдельный retry E2E не выполнен | Контракт задаёт `max_retries`; harness ограничивает repair pass, результаты команд и ошибки сохраняются в run artifacts. |
| Итоговый verdict связывает критерии с evidence | Проверено в обоих E2E и unit | Verdict содержит каждый criterion, command ID, результат и evidence pointer; unit-тест проверяет раздельный результат двух критериев. |

«Проверено» здесь означает воспроизводимые unit или перечисленные QEMU прогоны. Это не независимая сертификация безопасности или полный нагрузочный аудит.

Актуальные результаты локальной проверки исходников и PDF указаны в отчёте `../swarm-report/block2-and-recsys-corrections-2026-11-27.md`.

## Известные ограничения

- Guest может читать стандартные файлы своей ОС; подтверждены запреты на перечисленные corpus/artifact/runtime пути, а не полное сокрытие гостевой файловой системы.
- Единственный разрешённый сетевой путь ведёт к inference gateway. Модельный сервис расположен на host и остаётся отдельной доверенной границей.
- Patch worker поддерживает намеренно узкий формат JSON edits и зарегистрированные команды, не произвольный интерактивный coding agent.
- Команда reviewer зарегистрирована; unit-тест проверяет отсутствие записи и блокировку при `revise`. Отдельный живой QEMU review прогон ещё не выполнен.
- E2E доказывает сценарии на небольшом Python fixture. Он не заменяет независимый аудит всех строк HARNESS_SPEC, долгосрочный нагрузочный тест или production deployment.
- Реальные LLM остаются вероятностными исполнителями; только allowlists, VM policy и verifier дают детерминированные enforcement gates.
