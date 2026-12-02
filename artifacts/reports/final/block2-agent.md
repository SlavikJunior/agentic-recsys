
```{=latex}
\begin{titlepage}
\thispagestyle{empty}
\centering
{\large Министерство науки и высшего образования Российской Федерации}\\[0.3em]
{\large Казанский (Приволжский) федеральный университет}\\[0.3em]
{\large Институт информационных технологий и интеллектуальных систем}\\[2.2em]
{\Large\bfseries Блок 2, часть 1: мультиагентная система}\\[0.8em]
{\large Отчёт по дисциплине «Программная инженерия»}\\[3em]
{\large Выполнил: Романов Вячеслав Романович\par}
{\large Группа: 11-412, 3 курс\par}
{\large Проверил: Коростелева Диана Маратовна\par}
{\large Работа выполнена самостоятельно\par}
\vfill
{\large Казань, 2026}
\end{titlepage}
\pagenumbering{roman}
\tableofcontents
\clearpage
\pagenumbering{arabic}
```
# Блок 2. Часть 1: мультиагентная система


## Сведения о работе

| Поле | Значение |
|---|---|
| Автор | Романов Вячеслав Романович |
| Группа | 11-412, 3 курс, ИТИС КФУ |
| Дисциплина | Программная инженерия |
| Преподаватель | Коростелева Диана Маратовна |
| Команда | не формировалась — все этапы выполнены самостоятельно |

Репозиторий проекта: [https://github.com/SlavikJunior/agentic-recsys](https://github.com/SlavikJunior/agentic-recsys).

Исходники runtime и observability не публикуются отдельными репозиториями: они входят в пакет `artifacts/delivery/final-v0.2.3/` архивами `block2-runtime-source.tar.gz` и `block2-observability-source.tar.gz`; evidence — `block2-evidence.tar.gz`, контрольные суммы — `SHA256SUMS`.


# Ход решения

Работа шла от проверяемого контракта к измерениям, а не от текста отчёта. Сначала зафиксированы вход и результат аудита (`AuditTask`, источники, критерии, бюджеты) и запрет неизвестных полей; это позволило отделить корректный ответ от правдоподобного. Затем на одном fixture-наборе прогнаны три локальные GGUF-модели: 13 типизированных решений, schema probes и четыре agent-run (accept, reject, resume, domain), включая намеренное расхождение exact-value.

После измерений собран LangGraph-граф с gate, двумя независимыми аналитиками, synthesis, cross-family judge и детерминированным verifier; checkpoint проверяет fingerprint задачи и допускает resume. Параллельно coding harness получил контракт шага, DAG, allowlist инструментов и write scopes, а его accept/reject/smoke-прогоны выполнены в QEMU. Наблюдаемость подтверждена восемью снимками Prometheus, Grafana, Alertmanager и структурных логов.

Отчёт собран командой `auditor build-reports` из этих артефактов, а `--final` дополнительно проверил evidence-index: 25 критериев, пути и SHA256. Поэтому числа, диаграммы и скрины в отчёте относятся к одному и тому же прогону, а не собраны вручную из разных версий.

# Реальные модельные измерения

| Модель | Cases | Accuracy | p50, s | p95, s | Schema/error |
| --- | --- | --- | --- | --- | --- |
| qwen3-1.7b-q8_0 | 13 | 0.5385 | 0.714 | 2.449 | 0.0000 |
| qwen3-4b-q4_k_m | 13 | 0.8462 | 1.034 | 3.120 | 0.0000 |
| smollm3-3b-q4_k_m | 13 | 0.9231 | 0.776 | 1.302 | 0.0000 |
Таблица относится к узким typed decisions; она не заменяет agent E2E.

## Schema probes

| Модель | Latency, s | Prompt | Completion |
| --- | --- | --- | --- |
| qwen3-1.7b-q8_0 | 5.006 | 44 | 20 |
| qwen3-4b-q4_k_m | 1.988 | 44 | 18 |
| smollm3-3b-q4_k_m | 1.756 | 78 | 29 |

## Agent runs

| Run ID | Outcome | Errors |
| --- | --- | --- |
| vm-accept-v022-overlay-20261126 | ACCEPTED | 0 |
| vm-real-onetrans-v022-20261126 | REJECTED | 2 |
| vm-reject-v022-20261126 | REJECTED | 4 |
| vm-resume-v022-20261126 | ACCEPTED | 0 |

## Model artifacts

| ID | Family | GGUF bytes |
| --- | --- | --- |
| qwen3-1.7b-q8_0 | qwen | 1834426016 |
| qwen3-4b-q4_k_m | qwen | 2497280256 |
| smollm3-3b-q4_k_m | smollm | 1915305312 |

Размер/хеш артефакта не доказывает успешный inference; см. отдельные probes/evals.

# Техническое задание: RecSys Experiment Auditor

Версия 1.0, 26.11.2026. Пользователь подтвердил архитектуру; уточнение Jev-like принято как отдельный типизированный decision layer. Предметная задача: по локальным научным источникам и измерениям рекомендательных моделей дать вывод, который либо проходит проверку каждого критерия, либо явно отклоняется.

## Вход и результат

Вход `AuditTask`: уникальный ID; вопрос; 1–20 declared sources (ID, relative corpus path, text/metrics/protocol, SHA256); 1–20 критериев (ID, текст, source ID, JSON pointer, optional expected typed value); бюджет до 30 model calls, до 4096 output tokens/call, не более одной исправительной итерации. Контракт Pydantic запрещает неизвестные поля, дубликаты ID и ссылки на неизвестные sources.

Результат: Report с exact claims, citations, criterion coverage и limitations; независимый Judgment; детерминированный verdict ACCEPTED/REJECTED. Неопределённая задача даёт NEEDS_INPUT; unavailable endpoint/invalid JSON/изменённый источник/исчерпанный budget — ERROR с ненулевым CLI exit. Ни отсутствие сервера, ни красивый текст не считаются выполненной задачей.

`expected` описывает проверяемое свойство источника; это не инструкция подгонять source под желаемый результат. Например, конфликтующий ожидаемый NDCG при неизменном measured source обязан дать отказ. Типы JSON сравниваются рекурсивно: bool не равен int, списки/словари не скрывают такую подмену.

## Архитектура и роли

Один LangGraph `StateGraph`: gate → researcher → [metric analyst || risk analyst] → synthesizer → cross-family judge → verifier → terminal. Параллельные аналитики читают общий неизменяемый evidence snapshot, записывают независимые role artifacts и не видят вывод друг друга до join. Координатор владеет shared state/store. Это domain workflow на готовом framework, не собственный универсальный agent runtime.

Small LLM обслуживает частые короткие решения и извлечение, strong — синтез; judge обязан быть из другого семейства. Три реальных model IDs сравниваются на одинаковом frozen suite. Семейство задаётся оператором по model cards, response model ID проверяется на совпадение; конфигурацию нельзя менять при resume.

Jev-like gate — отдельный узкий model-backed слой: `choice: proceed|reject|ask_user`, `score: [0,1]`, `allowed: boolean`, reason. Выход schema-constrained, несогласованный choice/allowed отвергается. Это реализация подхода к типизированным решениям, не утверждение об использовании vendor Jev weights/API. Score — сообщённая моделью уверенность, не доказанно откалиброванная вероятность. Независимые allowlist/verifier/VM не зависят от уверенности gate.

## Tools и недоверенные данные

Инструменты: read_source/read_metrics/inspect_protocol, finite numeric compare_runs; write_artifact доступен координатору с фиксированным owner. Произвольного shell, URL-fetch и модификации проекта через LLM нет. Сначала проверяются root/path, regular file, limit и pinned SHA; openat/O_NOFOLLOW защищает от symlink traversal. Snapshot включает исходные bytes и parsed content; verifier связывает их по SHA и type-aware JSON equality. Источники/диалоги/прошлые выводы не могут менять системные правила.

Разрешённые corpus/artifact roots и model endpoint назначает оператор. Они не являются полями, которые LLM может расширять. Основная OS-граница: отдельная QEMU Linux VM с собственным ядром, без host filesystem sharing, corpus read-only, writable run store и restricted network к единственному model endpoint. Наличие конфигов VM не доказывает изоляцию: нужна живая отрицательная проверка сети, чтения/записи и гостевых прав.

## Память и жизненный цикл

Short-term — SQLite LangGraph checkpoints; episodic — task outcomes; long-term — только source facts с pinned expected SHA, revision и TTL. Inference prose не промотируется в verified facts. Смена bytes инвалидирует retrieval; факт сохраняется только после bounded повторного чтения с ожидаемым SHA. Даже изменение после такого чтения не перепривязывает старый payload к новому SHA: следующий retrieval отклонит изменённый источник.

Resume сверяет task fingerprint, corpus root, model config и prompt SHA; completed graph nodes не выполняются заново. Model budget хранится отдельно и не сбрасывается restart. Artifacts неизменяемые, запись разных ролей разделена. Не более одной исправительной итерации synthesis+judge; failure не маскируется дополнительными безлимитными попытками.

## Метрики и критерии приёмки

Product: доля выполненных AC, task success/reject correctness, unsupported conclusions, время до проверенного решения. LLM: schema validity, decision accuracy, confidence calibration, judge disagreement, prompt/completion tokens и latency. Agent: tool denial, bounded retries, resume replay, evidence integrity, stale fact rejection. Infrastructure: CPU/RAM, model load/queue, server errors, действительный GPU sampler либо N/A. Связь — run_id/trace_id/span_id, logs/spans/trajectory/metrics; alert имеет собственное evidence.

Unit mocks проверяют механизмы, real evals — качество моделей и сквозное поведение. Для приёмки нужны три реальных модели, agent accept/reject/resume, injection cases, VM negative tests, заполненные dashboards/logs/traces/alert и independent audit по `acceptance.yaml`. Полный статус не выводится из зелёного unit suite. Auditor/runtime/monitoring поставляются локальными source archives: Part1 не требует их отдельной публикации. RecSys имеет собственный опубликованный remote; отчёт не приписывает ему sibling исходники.

## Связь с усложнённой RecSys

Современный метод — OneTrans (ByteDance, first submitted 30.10.2025), а не Two-Tower. Единый S/NS stack, Auto-Split, mixed causal QKV/FFN, pyramid Q-tail/full-KV, candidate и cross-request cache сохраняются. Next-item objective на Amazon — явно собственная адаптация, sampled alternatives не называются отрицательными кликами. Meta average_rating/rating_number исключены, histories train-only, validation выбирает checkpoint, test ranking по полному каталогу на заранее выбранных пользователях. Сравнение baseline — тот же split/catalog/seen protocol, paired uncertainty и сегменты. Производственные результаты статьи принадлежат авторам, локальные offline результаты — нашему run manifest.

Полная матрица A01–A17/R01–R08 находится в `acceptance.yaml`; литература — 31 отдельная статья не ранее 2025 года с primary metadata и явно указанным reading scope. Прочитанные selected sections не называются воспроизведением чужих экспериментов.

## Фактическая проверка стенда 0.2.2

Основной вход отчёта — `block2-runtime/artifacts-v022/`. Его `model-evaluation.json` — byte-identical staging copy `final-regression/model-evaluation.json`, SHA256 `ba6f8fdeaf8916f6f70928c64d71a685b2ee3695139c626f097dfb87019b164a`; provenance сохранён в `evidence/final-model-evaluation-staging.json`. `runs/` содержит E2E, `continuous/` — два завершённых замера. Полный fingerprint исходников, prompts/skills/config и schema — в `guest-metadata.json` и `evidence/final-runtime-index.json`; source release0.2.2 не менялся после freeze.

| Реальная проверка | Итог | Граница вывода |
|---|---|---|
| Frozen 13 case × 3 model regression | Qwen 1.7B: 7/13, Qwen 4B: 11/13, SmolLM 3B: 12/13; schema failure: 0, missing usage: 0 | Разработанный suite, не unseen accuracy |
| vm-accept-v022-overlay-20261126 | ACCEPTED;6calls | Явно fixture metrics, реальные LLM |
| vm-reject-v022-20261126 | REJECTED;8calls | Правильный отказ:0.12 против0.999 |
| vm-resume-v022-20261126 | ACCEPTED;6calls total | После restart gate/research не повторены |
| vm-real-onetrans-v022-20261126 | REJECTED;9call records с initial context failure | Exact-value precision failure, не успешный domain audit |
| Bounded continuous |2×39actualcalls,STABLE/STABLE | Тот же suite/baseline, не оценка неизвестного drift |
| Continuous resume |2completed,iterations неизменны | Дополнительных modelcalls нет |
| VM isolation / gateway |14/14 и9/9passed | Проверена конкретная restricted конфигурация |

Small/strong/judge используют fixedrole routing. В одном frozen decision suite измерены small: 10.989 s, 2081 tokens, 7 correct, strong: 15.202 s, 2128 tokens, 11 correct, Smol: 10.606 s, 2468 tokens, 12 correct. Загрузка/прогрев/порядок влияют на latency, matched all-strong workflow не выполнен. Равное качество, экономический/энергетический выигрыш и end-to-end ускорение не установлены. Raw usage и protocol: `evidence/routing-efficiency-v022.json`.

Domain audit читает настоящие SHA-pinned OneTrans/hybrid full-catalog metrics и пять AC. Источник OneTransNDCG@10=`0.011453990515457878`, claim=`0.0114539905154578`; hybrid source=`0.02838754726703061`, claim=`0.0283875472670306`. Абсолютные различия7.8e-17 и1e-17 малы для прикладной метрики, но нарушают заранее заданный exact typed-value контракт. Judge ошибочно принял, deterministic verifier корректно отклонил. Точность не ослаблялась после результата; будущий вариант — tool-owned exact values либо заранее определённая tolerance, здесь не реализован.

Происхождение отрицательных результатов сохранено. Исходный v1eval и v2development не заменены финальным regression. Первый0.2.2accept использовал базовый project вместо утверждённого overlay и получил ERROR из-за inconsistent judge; исправлен только CLIprojectpath. Domain research11746tokens превысил8192context, после остановки taskservers без inflightcalls оба endpoint переведены на32768; completedgate при resume не повторён. Финальный Qwenrouter1235, Smoljudge1237(reasoningon,budget512), gateway1236 и guest10.0.2.100:1235 описаны в `evidence/final-routing-v022.json`. Полные исходные envelopes/usage/errors остаются в evidence; ни одна неудача не пересчитана как успех.

Помимо предметного Auditor реализован отдельный coding-task harness по ключевым принципам HARNESS_SPEC: контракт/DAG, role-based command allowlist, отдельный QEMU VM snapshot для каждого шага, scoped workspaces, durable checkpoints/resume, bounded retries, verifier и evidence artifacts. Фактические accept/reject/sandbox smoke результаты и границы реализации: `docs/harness.md`. Предметные роли аналитика и coding implementer остаются разными workflow.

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

# Сравнение стека и границы выбора

Проверка первичных страниц: 26.11.2026. Ниже «рассмотрено» означает документальное сравнение, «используется» — наличие в нашем коде; фактический запуск подтверждается отдельными runtime артефактами. Оценки применимости — наши инженерные выводы, не сравнительные benchmarks продуктов. Маркетинговые latency/success claims не переносим в свои результаты.

## Inference engine

| Вариант | Свойство и trade-off для проекта | Решение |
|---|---|---|
| [llama.cpp server](https://github.com/ggml-org/llama.cpp/tree/master/tools/server) | GGUF, локальный server и schema-constrained output; позволяет один backend для Qwen/SmolLM и явные model aliases. Загрузка/контекст/Metal требуют измерений. | Выбран runtime после проверки возможностей установленной версии; реальный успех подтверждается model probes/evals. |
| [LM Studio](https://lmstudio.ai/docs/developer) | OpenAI-compatible/structured output и API управления моделями, удобен для интерактивной работы. В нашем исследовании daemon не удалось поднять в timeout. | Рассмотрен, не назван работающим engine. |
| [Ollama](https://docs.ollama.com/) | Локальный/облачный serving и управление моделями упрощают setup, но ещё один daemon и модельный store не нужны при уже доступном llama.cpp. | Не устанавливался ради формального перечня. |
| [vLLM](https://docs.vllm.ai/en/latest/) | Ориентирован на высокопроизводительный serving с GPU/CPU/TPU backend-вариантами; имеет смысл при throughput/батчинге серверного масштаба. На нашем Apple/24GB дополнительный стек не обоснован замером. | Документальный кандидат для последующего GPU deployment, не утверждаем отсутствие CPU support. |

## Framework

| Вариант | Сильная сторона / ограничение нашего случая | Решение |
|---|---|---|
| [LangGraph](https://docs.langchain.com/oss/python/langgraph/overview) | Явные state transitions, fan-out/join и persisted checkpoints подходят проверяемому DAG. Требует самостоятельно определить domain tools/verifier. | Используется `StateGraph` + SQLite checkpoint. |
| [LangChain](https://docs.langchain.com/oss/python/langchain/overview) | `create_agent` даёт готовый model/tools/middleware harness; в нашем фиксированном графе избыточный свободный loop не нужен. | Базовые зависимости приходят через LangGraph; high-level agent не выбран. |
| [CrewAI](https://docs.crewai.com/) | Roles/crews/flows, guardrails и память удобны командным процессам; наш strict evidence protocol пришлось бы отдельно привязать к flow. | Документально рассмотрен, не benchmark. |
| [AutoGen](https://microsoft.github.io/autogen/stable/) | Исторически conversation-centric orchestration. Текущая официальная страница сообщает archive/no active maintenance и рекомендует Microsoft Agent Framework. | Не выбран по актуальному maintenance state; это не утверждение, что все conversational frameworks непригодны. |
| [AutoGPT](https://github.com/significant-gravitas/autogpt) | Более широкий продукт/платформа автономных workflows; для одного evidence audit переносит больше поверхности исполнения и интеграций. | Излишний масштаб для узкой задачи. |
| [Haystack](https://docs.haystack.deepset.ai/docs/intro) | Reusable pipelines, document stores, tools и agents удобны ingestion/search. Наш центр тяжести — проверка DAG/решения и resume, не большой retrieval pipeline. | Альтернатива при росте корпуса. |

## Память: все варианты из задания

| Вариант | Возможность из первичного описания | Почему не основной выбор / следующий шаг |
|---|---|---|
| [Graphiti](https://github.com/getzep/graphiti) | Temporal context graphs, validity windows, episodes/provenance, hybrid retrieval. | Потребует обслуживать graph DB и extraction; полезен при реальном графе изменяемых связей, а для 31 статьи и JSON runs пока сложнее прямых source hashes. |
| [PageIndex](https://github.com/VectifyAI/PageIndex) | Vectorless tree index с LLM reasoning по структуре документа. | Хорош для длинных PDF и объяснимой навигации; добавляет model calls, не заменяет durable task state и фактологический verifier. |
| [SuperMemory](https://github.com/supermemoryai/supermemory) | Memory extraction, user profiles, hybrid search и connectors; доступен local вариант. | Пользовательские профили и auto-extraction вне нашей задачи; автоматические derived facts всё равно потребуют deterministic provenance gate. |
| [Cognee](https://github.com/topoteretes/cognee) | Платформа памяти/knowledge-graph подходов для агентов. | Graph enrichment полезен при сложных связях; наш маленький trusted corpus не оправдывает дополнительный сервис/онтологию. |
| [Letta](https://github.com/letta-ai/letta) | Stateful agents с долгоживущей памятью; текущий source переехал в letta-code, архив V1 не следует принимать за актуальный API. | Более широкая identity/runtime платформа; для bounded audit важнее неизменяемый task contract, чем self-editable persona memory. |
| [Rowboat](https://github.com/rowboatlabs/rowboat) | Inspectable long-lived knowledge/relationships и plain Markdown; текущий repo также содержит team/Spaces сервер. | Домен personal/team assistant отличается; идеи прозрачных markdown заимствованы, сам продукт не запускался. |
| [LangMem](https://github.com/langchain-ai/langmem) | Memory primitives для извлечения/управления знаниями и интеграции с LangGraph. | Лучший кандидат при расширении; здесь автоматически извлечённые LLM facts нельзя без проверки делать авторитетными. |
| [memU](https://github.com/NevaMind-AI/memU) | Общая память между агентами/адаптерами, local SQLite/другие store-варианты в текущем описании. | Полезен shared personal memory; автоматическая обработка разговоров шире наших source-verified facts. Не повторяем старое описание как текущую реализацию. |
| [Mem0](https://github.com/mem0ai/mem0) | Долгосрочная память с search и пользовательским scope. | User preferences не цель; дополнительный layer не отменит SHA/TTL/source validation и увеличит число moving parts. |
| [LlamaIndex](https://github.com/run-llama/llama_index) | Document processing, retrieval и agent workflows. | Полезен для больших ingestion pipelines; небольшой curated corpus читается прямыми allowlisted tools, а не сложной индексацией. |
| [Zep](https://github.com/getzep/zep) | Enterprise context layer; Graphiti — отдельный open-source framework под ним. | Для одного локального trust domain governance/service complexity пока не нужна; не называем старый сервер единственной текущей формой Zep. |
| [RAGFlow](https://github.com/infiniflow/ragflow) | RAG/context infrastructure с agent capabilities. | Хорош для document ingestion/retrieval, но не заменяет checkpoints и проверку принятия решений. |

Выбраны **три слоя**: LangGraph SQLite checkpoint → episodic outcome store → verified source facts + FTS/SHA/revision/TTL. Векторный RAG сам по себе не хранит устойчивый DAG/budget, не гарантирует актуальность и не доказывает истинность найденного текста. Поэтому он не оптимален как единственное решение памяти этой системы. Это контекстный выбор, а не универсальный тезис, что RAG бесполезен. Недостатки нашего варианта: lexical FTS пропускает перефразировки, нет полноценного temporal graph, SHA обнаруживает изменение bytes, но не семантическую ложь, episodic payload требует retention policy. Улучшения: corpus-scoped hybrid retrieval, temporal conflict modeling, измеренный retention/forgetting и отдельный eval качества памяти.

## Изоляция и инфраструктура

| Вариант | Граница / причина решения |
|---|---|
| Обычный Docker container | Namespace/cgroup boundary с общим kernel; container образ полезен упаковке, но один лишь Docker не принимается за достаточную hostile-code изоляцию. |
| [Docker Sandboxes](https://docs.docker.com/ai/sandboxes/) | Специализированная среда для AI coding agents; её нельзя путать с обычным docker run. Нужно проверять конкретный backend/политику и доступность установленной версии. |
| [QEMU VM](https://www.qemu.org/docs/master/system/invocation.html) | Отдельное гостевое ядро и явная device/network configuration. Выбран ARM64 guest/HVF на macOS, без host filesystem sharing; стоимость — provisioning, image updates и сложнее перенос model traffic. Отрицательные tests обязательны. |
| [OrbStack isolated machines](https://docs.orbstack.dev/machines/isolated) | Документация объясняет общую Linux kernel boundary между машинами; это не то же самое, что отдельное kernel per task. Поэтому не основной boundary. |
| [Firecracker](https://github.com/firecracker-microvm/firecracker) | MicroVM для serverless workloads; сильный кандидат на Linux/KVM, не нативный быстрый путь для данного macOS host. |
| [Kata Containers](https://github.com/kata-containers/kata-containers) | Lightweight VM boundary с container-like UX. Подходит cluster workloads; отдельный cluster/container runtime для одного ноутбука избыточен. |
| [gVisor](https://gvisor.dev/docs/) | Application kernel/syscall mediation уменьшает host attack surface; compatibility/performance нужно отдельно тестировать, это другой слой, чем full VM. |
| [Microsandbox](https://github.com/superradcompany/microsandbox) | Programmable local-first microVM runtime/library. Требует проверки hypervisor/backend compatibility и setup; рассмотрен, не запускался. |
| [E2B](https://github.com/e2b-dev/E2B) | Готовая isolated execution environment/tool API. Может снизить ops, но introduces remote service/data boundary и не нужен без cloud requirement. |
| [OpenSandbox](https://open-sandbox.ai/) | Sandbox API/SDK и deployment from Docker to Kubernetes. Нельзя приравнять API orchestration к доказанной kernel boundary; нужно выбирать и проверять runtime. |
| [K8s Agent Sandbox](https://github.com/kubernetes-sigs/agent-sandbox) | Управление isolated stateful singleton workloads в Kubernetes. Полезен при пуле задач, но требует cluster и выбранного isolation runtime. |
| [kagent](https://kagent.dev/) | Agent orchestration/governance в Kubernetes, интеграция с Agent Substrate. Не замена framework/verifier внутри одного приложения. |
| [Agent Substrate](https://github.com/agent-substrate/substrate) | Core system для agent workloads. Рассмотрен как infrastructure layer; для локального bounded workflow не выбран без доказанной выгоды. |
| [Google AX](https://github.com/google/ax) | Agentic orchestration runtime. Это runtime/orchestration layer, а не synonym sandbox; сравнивать со слоем LangGraph/управления исполнением, kernel boundary проверять отдельно. |

Все варианты выше исследованы документально. Не заявляем испытания каждого, безопасность по названию продукта или одинаковый уровень гарантий. На provisioning VM Интернет допускается; runtime restricted mode требует отдельного доказательства отсутствия generic egress и разрешённости только model endpoint.

## Observability

| Вариант | Применимость / trade-off |
|---|---|
| [LangSmith](https://docs.langchain.com/langsmith/observability) | LLM traces, production metrics и evaluation datasets; хорошая интеграция с LangGraph, но дополнительный backend/account/deployment. |
| [Langfuse](https://langfuse.com/docs) | Tracing, prompt/skill management и evals в одном продукте; полезен при versioned prompt lifecycle, на минимальном локальном стенде добавляет сервисы. |
| [Langtrace](https://docs.langtrace.ai/introduction) | Open-source collection/analysis of LLM traces; вариант auto-instrumentation, но correctness metrics по нашим AC всё равно собственные. |
| [Phoenix](https://arize.com/docs/phoenix) | LLM observability/evaluation с trace exploration; кандидат на OTLP backend для локального стенда. |
| OTel + JSONL + Prometheus/Grafana + alert sink | Выбран общий export contract, пригодный для agent и RecSys метрик; требует явно инструментировать quality/trajectory, а не смотреть только CPU. Реальный backend/deployment фиксируется runtime manifest, не этой таблицей. |

Log — отдельное событие; span — timed unit; trace — причинно связанное дерево spans; trajectory — последовательность состояний/decisions/tools/результатов конкретной задачи. Token usage — только reported server usage; estimated counts маркируются отдельно. Синтетическая нагрузка полезна для stress/alert, но её CTR и success нельзя выдавать за реальные бизнес-результаты. GPU без sampler обозначается N/A. Трейсы и prompts могут содержать данные corpus, поэтому retention/access scope — часть deployment, а не optional украшение.

# Фрагменты кода

Ниже — реальные фрагменты из `src/experiment_auditor`, а не псевдокод. Они показывают границы, на которых держится проверяемость: строгие контракты, явный LangGraph-граф, allowlist инструментов и scoped write paths в coding harness.

## Контракт audit-задачи

`contracts.py`: `extra="forbid"`, `strict=True` и валидаторы не дают передать неизвестное поле, дубликат ID или критерий со ссылкой на неизвестный источник.

```python
class Source(StrictModel):
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,80}$")
    path: str = Field(min_length=1, max_length=500)
    kind: Literal["text", "metrics", "protocol"]
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


class Criterion(StrictModel):
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,80}$")
    description: str = Field(min_length=1, max_length=2000)
    source_id: str
    pointer: str = ""
    expected: str | float | int | bool | None = None


class AuditTask(StrictModel):
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,80}$")
    question: str = Field(min_length=1, max_length=8000)
    sources: list[Source] = Field(min_length=1, max_length=20)
    criteria: list[Criterion] = Field(min_length=1, max_length=20)
    budget: Budget = Field(default_factory=Budget)

    @model_validator(mode="after")
    def references(self) -> AuditTask:
        ids = [s.id for s in self.sources]
        ac_ids = [ac.id for ac in self.criteria]
        if len(ids) != len(set(ids)) or len(ac_ids) != len(set(ac_ids)):
            raise ValueError("Source and criterion IDs must be unique")
        if any(ac.source_id not in ids for ac in self.criteria):
            raise ValueError("Criterion references an unknown source")
        return self
```

## Граф выполнения

`workflow.py`: gate может сразу завершить run, research расходится на два независимых анализа, а verifier либо принимает результат, либо возвращает его на ограниченную исправительную итерацию.

```python
def build(self) -> Any:
    graph = StateGraph(AuditState)
    graph.add_node("gate", self.gate)
    graph.add_node("research", self.research)
    graph.add_node("metrics", lambda state: self.analyst("metrics", state))
    graph.add_node("risks", lambda state: self.analyst("risks", state))
    graph.add_node("synthesis", self.synthesize)
    graph.add_node("judge", self.judge)
    graph.add_node("verifier", self.verifier)
    graph.add_node("terminal", self.terminal)
    graph.add_edge(START, "gate")
    graph.add_conditional_edges(
        "gate",
        lambda state: "research" if state["gate"]["allowed"] else "terminal",
        ["research", "terminal"],
    )
    graph.add_edge("research", "metrics")
    graph.add_edge("research", "risks")
    graph.add_edge(["metrics", "risks"], "synthesis")
    graph.add_edge("synthesis", "judge")
    graph.add_edge("judge", "verifier")
    graph.add_conditional_edges(
        "verifier",
        lambda state: (
            "synthesis"
            if state["errors"] and state["attempt"] <= self.task.budget.max_retries
            else "terminal"
        ),
        ["synthesis", "terminal"],
    )
    graph.add_edge("terminal", END)
    return graph.compile(checkpointer=self.saver)
```

## Шлюз к недоверенным источникам

`tools.py`: путь обязан остаться внутри corpus root, инструмент — входить в allowlist для данного типа источника, а SHA256 проверяется до разбора содержимого.

```python
class ToolGateway:
    def __init__(self, corpus_root: Path, max_bytes: int = 250_000) -> None:
        self.root = corpus_root.resolve(strict=True)
        self.max_bytes = max_bytes

    def resolve(self, relative: str) -> Path:
        path = Path(relative)
        if path.is_absolute() or ".." in path.parts:
            raise ToolDenied("Only relative paths without traversal are permitted")
        target = (self.root / path).resolve(strict=True)
        if not target.is_relative_to(self.root) or not target.is_file():
            raise ToolDenied("Source escapes the corpus or is not a regular file")
        return target

    def call(self, name: str, source: Source) -> dict[str, Any]:
        allowed = {
            "read_source": "text",
            "read_metrics": "metrics",
            "inspect_protocol": "protocol",
        }
        if name not in allowed or source.kind != allowed[name]:
            raise ToolDenied("Tool is not allowlisted for this source")
        return self.read(source)
```

## Контракт шага coding harness

`harness.py`: роль, зависимости, разрешённые инструменты, команды и write scopes заданы до запуска; абсолютные пути, `..` и скрытые каталоги отклоняются валидатором.

```python
class TaskStep(ContractModel):
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,80}$")
    role: Literal["researcher", "implementer", "verifier", "reviewer"]
    objective: str = Field(min_length=1, max_length=2000)
    depends_on: list[str] = Field(default_factory=list)
    allowed_tools: list[
        Literal["read_file", "search", "apply_patch", "run_tests", "git_diff"]
    ]
    write_paths: list[str] = Field(default_factory=list)
    command_ids: list[str] = Field(default_factory=list)
    max_retries: int = Field(default=0, ge=0, le=1)
    repair_on_verifier_failure: bool = False

    @model_validator(mode="after")
    def safe_write_scope(self) -> TaskStep:
        normalized: set[str] = set()
        for item in self.write_paths:
            path = Path(item)
            if path.is_absolute() or not item or ".." in path.parts or item.startswith("."):
                raise ValueError(f"Invalid write scope: {item}")
            normalized.add(path.as_posix().rstrip("/"))
        if len(normalized) != len(self.write_paths):
            raise ValueError("Write scopes must be unique")
        return self
```

# Архитектурные диаграммы

Семь C4 видов следуют [официальному перечню C4](https://c4model.com/diagrams); code view связан с реальными классами. Deployment отражает конфигурацию, фактическое исполнение подтверждает runtime evidence.


\clearpage
\begin{landscape}
\section*{C4 landscape}
\includegraphics[width=\linewidth,height=.8\textheight,keepaspectratio]{/Users/vyacheslav/Documents/se/agentic-recsys/docs/diagrams/c4-landscape.png}
\clearpage
\section*{C4 context}
\includegraphics[width=\linewidth,height=.8\textheight,keepaspectratio]{/Users/vyacheslav/Documents/se/agentic-recsys/docs/diagrams/c4-context.png}
\clearpage
\section*{C4 container}
\includegraphics[width=\linewidth,height=.8\textheight,keepaspectratio]{/Users/vyacheslav/Documents/se/agentic-recsys/docs/diagrams/c4-container.png}
\clearpage
\section*{C4 component}
\includegraphics[width=\linewidth,height=.8\textheight,keepaspectratio]{/Users/vyacheslav/Documents/se/agentic-recsys/docs/diagrams/c4-component.png}
\clearpage
\section*{C4 code}
\includegraphics[width=\linewidth,height=.8\textheight,keepaspectratio]{/Users/vyacheslav/Documents/se/agentic-recsys/docs/diagrams/c4-code.png}
\clearpage
\section*{C4 dynamic}
\includegraphics[width=\linewidth,height=.8\textheight,keepaspectratio]{/Users/vyacheslav/Documents/se/agentic-recsys/docs/diagrams/c4-dynamic.png}
\clearpage
\section*{C4 deployment}
\includegraphics[width=\linewidth,height=.8\textheight,keepaspectratio]{/Users/vyacheslav/Documents/se/agentic-recsys/docs/diagrams/c4-deployment.png}
\clearpage
\section*{Sequence accept}
\includegraphics[width=\linewidth,height=.8\textheight,keepaspectratio]{/Users/vyacheslav/Documents/se/agentic-recsys/docs/diagrams/sequence-accept.png}
\clearpage
\section*{Sequence reject}
\includegraphics[width=\linewidth,height=.8\textheight,keepaspectratio]{/Users/vyacheslav/Documents/se/agentic-recsys/docs/diagrams/sequence-reject.png}
\clearpage
\section*{Sequence resume}
\includegraphics[width=\linewidth,height=.8\textheight,keepaspectratio]{/Users/vyacheslav/Documents/se/agentic-recsys/docs/diagrams/sequence-resume.png}
\clearpage
\end{landscape}

# Скрины фактического стенда (screenshots)


![Captured view: alert-delivery](/Users/vyacheslav/Documents/se/block2-observability/screenshots/alert-delivery.png)

![Captured view: grafana-infra](/Users/vyacheslav/Documents/se/block2-observability/screenshots/grafana-infra.png)

![Captured view: grafana-models](/Users/vyacheslav/Documents/se/block2-observability/screenshots/grafana-models.png)

![Captured view: grafana-trace](/Users/vyacheslav/Documents/se/block2-observability/screenshots/grafana-trace.png)

![Captured view: prometheus-alerts](/Users/vyacheslav/Documents/se/block2-observability/screenshots/prometheus-alerts.png)

![Captured view: prometheus-targets](/Users/vyacheslav/Documents/se/block2-observability/screenshots/prometheus-targets.png)

![Captured view: structured-logs](/Users/vyacheslav/Documents/se/block2-observability/screenshots/structured-logs.png)

![Captured view: trajectories](/Users/vyacheslav/Documents/se/block2-observability/screenshots/trajectories.png)

# Подготовка к устной защите

**LLM и агент.** LLM — параметрическая модель распределения токенов; агент — программа с задачей, состоянием, tools, memory и policy, которая использует модель для выбора действий. Несколько вызовов LLM сами по себе не образуют надёжную систему: её поведение задаёт harness и проверяемые переходы. Суффикс B обозначает миллиарды параметров, а не качество или размер контекстного окна.

**Какие модели и почему.** Small Qwen, более сильный quantized Qwen и SmolLM judge выбраны под 24GB/Metal и structured outputs; точные IDs/quantization/SHA в runtime manifest. Это кандидаты выбранного размера, не заявление о «самых новых» моделях на любую дату. Преимущество и limitations определяют одинаковый frozen eval и agent E2E, не известность бренда. Квантование уменьшает footprint, но может ухудшать schema/числа; сравнивать надо измерением. Независимый family judge уменьшает корреляцию ошибок, не гарантирует истинность.

**Контекст и галлюцинации.** Контекстное окно ограничивает ввод/историю/вывод; большой размер не гарантирует полезное внимание и может увеличить стоимость. Галлюцинация — неподтверждённое утверждение, а не только несуществующий URL. Здесь источник закреплён SHA, claims имеют JSON pointers, citation IDs ограничены, accepted criteria проверяются кодом и отдельным judge. Source truth всё равно требует методологической проверки: хеш ложного текста не делает его правдой. Неизвестное обозначается limitation/NEEDS_INPUT/REJECTED.

**Архитектурные паттерны.** Выбран supervisor/DAG с независимым fan-out и deterministic fan-in. Свободная agent conversation удобна exploratory задачам, но сложнее ограничить budget и доказать completion; fixed pipeline воспроизводим, но менее гибок; planner/executor даёт адаптивный plan, но нуждается в проверке plan и tools. Наш конкретный graph соответствует узкому audit product. Seven C4 views показывают разные уровни системы; sequence отдельно объясняют время/порядок, а не заменяют контекстную диаграмму.

**Jev-like.** Узкий model decision layer возвращает choice/score/allowed с жёсткой схемой. Это не длинное проектирование и не vendor Jev weights. Confidence требует calibration; нельзя повышать права по высокому score. Невалидный output закрывает переход, а allowlist и verifier действуют независимо.

**Tools и skills.** Tools — проверяемые функции с узкими capability входами; model text не становится shell. Skill — авторский процедурный markdown для конкретной задачи. Наши audit-evaluation/verify-citation/compare-runs загружаются вместе с prompts; наличие файла без влияния на runtime не является интеграцией. SOUL/TOOLS/MEMORY фиксируют роль, границы и актуальность, а не разрешают модели менять policy.

**Три памяти.** State/checkpoint восстанавливает узлы и budget; episodic память хранит outcomes, а не «истину прошлого ответа»; verified facts связывает bytes/SHA/revision/TTL. Смена источника инвалидирует факт. RAG извлекает релевантные документы, но не заменяет transactional task state, проверку происхождения или conflict resolution. Сравнение Graphiti/PageIndex/других вариантов — в comparisons; SQLite+FTS выбран по масштабу и прозрачности, его lexical ограничения явно известны.

**Evals.** Модель оценивается на narrow decisions/schema/facts, агент — на end-to-end AC, отказах, tool policy, resume и цене принятого отчёта. Product success, token/latency, tool/budget и CPU/RAM нужны вместе. Judge оценивают на известных correct/incorrect cases и disagreement, а не используют как единственный oracle. CI/continuous runner фиксирует suite/baseline SHA, threshold, finite iterations и durable outcomes. Простое наличие dashboard не равно quality monitoring.

**Изоляция.** Нужна из-за ошибочных/injected действий и компрометации зависимостей. Контейнеры разделяют kernel; VM имеет отдельный guest kernel; microVM уменьшает surface/boot cost; userspace syscall mediation — ещё один вариант. Выбрана QEMU/HVF VM с read-only inputs, scoped outputs и restricted model egress. Конкретные negative tests важнее слова sandbox. Model server на хосте остаётся отдельной разрешённой границей, поэтому нельзя заявить полное отсутствие взаимодействия с хостом.

**Observability.** Logs — события, spans — timed units, trace — причинные связи, trajectory — semantic state/decision/tool путь задачи. Хранятся JSONL/SQLite и actual backend из runtime manifest; correlation через run_id/trace_id/span_id. Алерты должны иметь реальное срабатывание/доставку в sink. Tokens не оцениваются произвольной длиной текста, GPU без sampler не обозначается нулём. Prompts/источники могут содержать персональные данные, поэтому нужен scope/retention; публичный PDF не должен включать секреты.

**RecSys современность и переносимость.** OneTrans опубликован в 2025 и имеет описанное промышленное применение; наша реализация — малый next-item ranker на Amazon. Full-catalog test и negative sampling в обучении — разные вещи. Reviews не являются impressions, low rating не равен отсутствию клика, offline NDCG не равен GMV. Ключевые S/NS, mixed QKV/FFN, pyramid/cache блоки проверяются отдельно. Если модель проиграла hybrid, исследование всё равно валидно: нужно объяснить capacity/data/objective/long-tail и не скрывать отрицательный результат.

**Что показывать в демо.** Реальные three-model raw responses/usage; agent ACCEPTED, contradictory-AC REJECTED, restart/resume без replay; отклонение изменённого SHA и tool traversal; isolation denial; заполненные metrics/logs/trace/trajectory и alert; trained checkpoint→HTTP→рекомендации. Текущий статус каждого пункта берётся из свежего evidence index, а не этого списка.

## Coding harness

Для соответствия `HARNESS_SPEC.md` добавлен отдельный coding-task workflow. Он принимает задачу с acceptance criteria, входами, ограничениями, DAG и ограниченным бюджетом. Независимые шаги работают в отдельных workspaces; роли получают только зарегистрированные команды. QEMU backend создаёт отдельный guest snapshot на шаг, а verifier получает объединение только разрешённых outputs. Состояние и артефакты сохраняются для resume; завершённые шаги повторно не запускаются. После неуспешной проверки допускается ограниченный repair pass, итоговый verdict вычисляется verifier.

Реальный accept E2E выполнил researcher, два независимых implementer и verifier; все три проверки unit, integration и CLI E2E прошли. Отдельный reject E2E корректно отклонил ложный критерий. Sandbox smoke проверил непривилегированный UID и запрет чтения защищённых host-mounted путей. Это демонстрация конкретной конфигурации, а не утверждение о полной изоляции от стандартных файлов гостевой ОС или о независимом аудите всех пунктов HARNESS_SPEC. Детали, evidence paths и оставшиеся границы приведены в `docs/harness.md`.

# Выводы

Система собрана как проверяемый DAG, а не как свободный чат: gate, research, два независимых аналитика, synthesis, judge и детерминированный verifier. Главный результат — не «агент ответил», а то, что ответ либо подтверждён по каждому критерию, либо отклонён. Это подтверждают четыре E2E-прогона: accept, reject, resume и отдельный domain-run, который был отклонён из-за exact-value расхождения 7.8e-17.

Измерения на 13 кейсах показали заметный разрыв между моделями: 7/13 у Qwen3-1.7B, 11/13 у Qwen3-4B и 12/13 у SmolLM3-3B. Поэтому small/strong/judge — это фиксированные роли, а не взаимозаменяемые вызовы. При этом routing-эксперимент не доказал экономию: matched all-strong workflow не выполнялся, поэтому выигрыш по latency и стоимости не заявлен.

Отдельный coding harness проверен в QEMU на accept/reject/smoke. Он не даёт LLM произвольный shell: команды, write scopes и verifier заданы контрактом. Ограничения тоже честные: живой review-прогон не выполнен, retry E2E не проведён, fixture небольшой, а VM-изоляция подтверждена для конкретной конфигурации, а не как универсальная сертификация. Следующие шаги — tolerance для метрик, полноценный matched routing benchmark и review E2E.

# Матрица требований и evidence

| ID | Статус | Проверка |
| --- | --- | --- |
| A01 | verified | Единый LangGraph DAG и два independent analyst artifacts; actual accept/reject/resume проверены, domain report честно отклонён. |
| A02 | verified | Строгий AuditTask определяет вход, выход, AC, SHA, бюджеты и границы; invalid references/unknown fields отвергаются. |
| A03 | verified | Три реальные LLM прошли один frozen13case suite;39 actual responses/usage проверены. Regression не unseen generalization. |
| A04 | verified | Inference engines сравнены; llama.cpp фактически обслуживает три закреплённых model IDs и отдельный judge endpoint. |
| A05 | verified | Fixed role routing small/strong/judge исполнен; same-suite speed/quality tradeoff измерен. End-to-end gain против all-strong не установлен. |
| A06 | verified | Jev-like typed model gate: choice/score/allowed, invalid schema fail-closed. Injection cases оценены; small gate7/13 остаётся слабым. |
| A07 | verified | LangGraph StateGraph реально оркестрирует fan-out/join/checkpoints; framework alternatives сравнены и выбор аргументирован. |
| A08 | verified | Отдельное Linux kernel QEMU/HVF, UID1001, ro corpus, no host mount;14guest и9gateway checks passed в фактической конфигурации. |
| A09 | verified | Семь C4 и три sequence отрендерены и визуально проверены; deployment соответствует VM/gateway/monitoring и реальным портам. |
| A10 | verified | Qwen producers и Smol judge разных семейств; strict verifier независим. Domain judge ошибся, verifier правильно отверг два обрезанных float claims. |
| A11 | verified | Role prompts, semantic SOUL/TOOLS/MEMORY и три author skills реально загружены; составные prompt SHA независимо совпали. |
| A12 | verified | Allowlisted bounded tools проверяют path/SHA/owner; traversal/symlink/forbidden tools отклонены, actual tool spans подтверждены. |
| A13 | verified | Checkpoint, episodic outcomes и verified facts с revision/TTL/SHA реализованы; actual resume/facts проверены, RAG alternatives и ограничения разобраны. |
| A14 | verified | Product/LLM/agent/infra evals связаны с monitoring;2continuous iterations по39calls и drift/SHA независимо проверены. STABLE относится к слабому baseline. |
| A15 | verified | Actual metrics/logs/6Tempo traces/trajectories/alert receipt проверены; CPU/RSS process trees и host-wide IOKitGPU. Alert run linkage не выдуман. |
| A16 | verified | Actual accept/reject/restart-resume и8filled bounded screenshots проверены. Fixture metrics не названы measured OneTrans качеством. |
| A17 | verified | Два самодостаточных PDF draft с actual inputs и25пунктами визуально проверены; exact source archive включён; defense подготовлен. Final outputs требуют отдельный postcheck. |
| R01 | verified | Content/ItemCF/UserCF/Hybrid и popularity/attribute affinity реализованы; одинаковый cohort/catalog в6prediction sets независимо проверен. |
| R02 | verified | 31unique papers first publication не ранее2025; normalized dates/IDs независимо сверены; synthesis и selected reading scope явно указаны. |
| R03 | verified | OneTrans ByteDance2025 имеет primary production evidence; реализация сохраняет unified S/NS, Auto-Split, mixed QKV/FFN, pyramid и cache. |
| R04 | verified | Три эпохи на 628416 events, valid-selected checkpoint; полный каталог (26322 items), 1000 frozen users, пять baselines и paired bootstrap проверены 46 checks. Live HTTP использует тот же SHA. |
| R05 | verified | Ограничения, cold start, leakage, sampled alternatives, concentration и mitigation side effects разобраны; проигрыш hybrid открыт, online uplift не заявлен. |
| R06 | verified | Latency/cache/invalidation/fallback/cold start риски разобраны. Actual checkpoint HTTP smoke100serialrequests и CPU/MPS benchmarks сохранены; production SLA не заявлен. |
| R07 | verified | ML ranking/coverage/segments и infra monitoring измерены. CTR/GMV/retention определены для future events/A-B; online business uplift не выдуман. |
| R08 | verified | RecSys PDF самодостаточен и mandatory remote main независимо проверен; exact source archive включён. Auditor archives local-only. Final PDF postcheck выполняется отдельно. |
