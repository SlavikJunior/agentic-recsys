# RecSys: ограничения, production и бизнес

## Подходы и цена решений

Content-based TF-IDF обеспечивает объяснимость по текстовым признакам и помогает новым товарам с метаданными, но однообразие и отсутствие качественного текста ограничивают качество. Diversity reranking повышает разнообразие, но может снизить relevance; его нужно оценивать отдельной trade-off curve, а не объявлять универсальным улучшением.

Item-/user-CF используют реальные совместные взаимодействия, но чувствительны к разреженности, популярности и cold start. Shrinkage/min-support уменьшают случайное сходство, одновременно ухудшая хвост. Hybrid объединяет сигналы и даёт fallback, но требует согласованного score/rank protocol и validation tuning; выбор весов по test создаёт leakage. Popularity/category/brand эвристики сохраняют доступность при аварии ML, но могут усиливать concentration и не дают полноценной персонализации.

OneTrans объединяет sequence/non-sequence признаки в одном stack. Это повышает выразительность interactions, но требует правильного causal masking, train-only vocabulary и prefix-safe cache. Candidate-specific NS не должны влиять на shared S prefix. Pyramid сокращает query вычисление, сохраняя полный текущий K/V: обычное обрезание input — другой алгоритм. Плохой cache key может незаметно смешать истории/model versions и вернуть неверные рекомендации; потому нужны exact-history/model SHA keys и equivalence tests.

В существующих Amazon данных одна review stream, отсутствуют impressions/watch duration/online CTR. Не создаём из одного события фиктивные click/cart/purchase потоки. Static metadata snapshot может содержать будущую информацию; average_rating/rating_number исключаются, metadata ablation/disabled protocol фиксируется manifest. Closed-world item mapping не доказывает unseen-item generalization.

## Интерпретация измерений

Report builder вставляет measured JSON по выбранному run manifest: размеры, seed, train/valid/test selection, архитектуру, epochs, checkpoint SHA, качество, latency, segments и paired CI. Нельзя переносить цифры из раннего benchmark как итоговую нагрузку. `estimated_epoch_seconds` — экстраполяция tiny timing, `train_seconds` — фактическое время; они подписываются раздельно. Sampled alternatives в objective не являются наблюдёнными отрицательными кликами; test оценивается по полному каталогу.

Первоначальный сравнительный run использует заранее выбранную ограниченную test user выборку; это обозначается числом users_evaluated рядом с catalog_items. Наличие train на полном корпусе не делает test всех пользователей автоматически полным. Если размер test расширен позднее, используется новый manifest; отчёт не смешивает runs. Paired bootstrap CI относится к выбранному protocol/выборке, не ко всем будущим пользователям. Неперекрытие/пересечение нуля интерпретируется для конкретной разницы, а не как универсальная причинность.

Низкий long-tail Recall и высокая Gini показывают концентрацию: даже если средний ranking полезен, товарный охват может не отвечать цели бизнеса. На малой capacity/числе эпох модель может проиграть классическим baseline. Это допустимый отрицательный результат, который нельзя скрывать выбором только выигранной метрики или менять названием метода. Дополнительные tuning/абляции выбираются на valid; результаты test не используются для нового «победителя» без отдельного final holdout.

## Производственные сценарии

| Риск | Мера | Побочный эффект / проверка |
|---|---|---|
| Cold-start user | Ограниченный onboarding, popularity/content fallback | Опрос увеличивает трение/ранний отток; проверить completion/retention, а не только offline Recall. |
| Cold-start item | Метаданные и exploration quota | Ошибки metadata и spam; риск отдачи места нерелевантным товарам. Нужен отдельный временной item-cold split. |
| Latency / overloading | Bounded candidate chunks, cache, timeout/circuit fallback | Cache stale, memory pressure и концентрация fallback; измерять p50/p95/p99 под заданной concurrency и cold/warm отдельно. |
| Model/data drift | Feature/rank distribution, freshness, quality cohorts, shadow eval | Дрейф распределения не равен падению качества; проверять proxy label delay и проводить backfill evaluation. |
| Availability | Ready/liveness, checkpoint SHA/schema validation, fallback | Здоровый HTTP процесс может отдавать старую/пустую модель; нужны semantic probes и возраст модели. |
| Bias / ethics | Category/availability/safety filters, diversity and exposure monitoring | Фильтры снижают relevance, ошибочные bans ограничивают ассортимент; отслеживать cohort impacts и причины исключения. |
| Privacy / poisoning | Минимизировать user history, access scope, validate ingestion | Потеря части сигналов и сложнее дебаг; не публиковать raw user identifiers в отчёте. |
| Feedback loop | Holdout exploration и delayed causal evaluation | Exploration расходует трафик; без него популярность усиливает саму себя, а наблюдаемые labels остаются biased. |

## Мониторинг и бизнес-цели

ML: Recall/NDCG/MRR/MAP, coverage/novelty/diversity/Gini, head/mid/tail и user activity segments, score drift и invalid/seen recommendation rate. Service: QPS, error/timeout, full-catalog latency, cache hits/misses/invalidation, model/checkpoint age, memory. Business: CTR, conversion, add-to-cart, GMV/session, retention, abandonment и exposure fairness — только если есть реальные event definitions/denominators; ни reviews, ни fixture clicks не дают этих величин.

А/В план: user-level randomization, заранее primary/guardrail metrics и минимально интересующий эффект, sample-size/power на baseline rates, exposure logging и sample ratio mismatch check, достаточная длительность для сезонности, анализ novelty effect. Без проведённого A/B ни statistical offline improvement, ни статья ByteDance не доказывают бизнес-рост нашего сервиса.

Эффект решений рассматривается совместно: релевантность, стоимость serving, coverage и риск. Победа над baseline не является gate этого задания; gates — fidelity, воспроизводимость, корректный protocol, честный анализ и реально работающий deployment/monitoring.

## Результат связанного agent audit

Реальный `vm-real-onetrans-v022-20261126` использовал SHA-pinned OneTrans/hybrid results и пять AC, завершился REJECTED. NDCG@10 OneTrans 0.011453990515457878 против hybrid 0.02838754726703061 на 1000 test users при 26322 catalog items; преимущество OneTrans не получено. Модель усекла последние десятичные знаки двух claims, judge ошибочно согласился, strict typed-value verifier отклонил. Различия7.8e-17/1e-17 не меняют сравнение ranking, но нарушают заранее заданный exact contract; tolerance не введена posthoc. Это честный отрицательный semantic-quality результат Auditor и отдельное ограничение интерфейса numeric claims, а не изменение измеренных RecSys метрик.

Фактический OneTransHTTPendpoint8002, checkpointSHA, metrics/logs/dashboardcaptures подтверждаются отдельными runtime/observability evidence. Offline качество и live инфраструктурные графики не дают onlineCTR/GMV: событийных знаменателей и A/B нет, такие панели/рост не выдумываются.
