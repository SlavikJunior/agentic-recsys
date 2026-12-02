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
