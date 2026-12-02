# Блок 2. Часть 2: современная RecSys


## Сведения о работе

| Поле | Значение |
|---|---|
| Автор | Романов Вячеслав Романович |
| Группа | 11-412, 3 курс, ИТИС КФУ |
| Дисциплина | Программная инженерия |
| Преподаватель | Коростелева Диана Маратовна |
| Команда | не формировалась — все этапы выполнены самостоятельно |

Исходный RecSys репозиторий: [https://github.com/SlavikJunior/recsys-ecommerce](https://github.com/SlavikJunior/recsys-ecommerce).

## Стек

Python 3.12, PyTorch (OneTrans), numpy/pandas/scipy, FastAPI/uvicorn, pytest и ruff, Docker Compose, Prometheus/Grafana/Alertmanager, GitHub Actions; отчёт собран pandoc+tectonic, диаграммы — Graphviz.

Архитектура сервиса и C4-диаграммы приведены в отчёте части 1 (блок 1, часть 3): тот же RecSys-сервис, для которого здесь измерена современная модель.

## Фрагменты кода

RRF-гибрид baseline (`recsys-ecommerce/src/recsys/models/hybrid.py`), с которым сравнивается OneTrans:

```python
data = self._require_data()
for model, weight in zip(self.models, self.weights, strict=True):
    scores = model.score_users(user_idx).astype(np.float32, copy=True)
    scores[data.train_csr[user_idx].nonzero()] = -np.inf
    top = np.argpartition(-scores, self.top_n - 1, axis=1)[:, :self.top_n]
    order = np.argsort(-np.take_along_axis(scores, top, axis=1), axis=1)
    ranked = np.take_along_axis(top, order, axis=1)
    ranks = np.arange(self.top_n, dtype=np.float32)
    contribution = weight / (self.rrf_k + 1.0 + ranks)
    np.put_along_axis(
        fused, ranked,
        np.take_along_axis(fused, ranked, axis=1) + contribution[None, :],
        axis=1)
```

## Выводы

- OneTrans на этом датасете и протоколе проигрывает RRF-гибриду: NDCG@10 0.0115 против 0.0284; отрицательный результат сохранён, а не подменён.
- Причина — холодный industrial checkpoint и домен Video_Games, а не ошибка протокола: test один, пользователи те же, каталог тот же.
- Ценность части 2 — воспроизводимое сравнение и честный вывод: современная модель не всегда лучше сильного baseline.

# Фактический эксперимент OneTrans

| Поле | Значение |
| --- | --- |
| created_at | 2026-11-26T10:56:19.997154+00:00 |
| category | Video_Games |
| dataset_fingerprint | \texttt{7e54eb72\allowbreak{}439c5153\allowbreak{}874b91cd\allowbreak{}51c96067\allowbreak{}0cd6b662\allowbreak{}c09d68b2\allowbreak{}c7864e8f\allowbreak{}8d05b55e} |
| users | 95268 |
| items | 26322 |
| train_events | 628416 |
| device | cpu |

**Protocol:** leave-last-out; train-only histories for valid/test; closed-world catalog; train-seen excluded; full catalog scores; fixed uniform users before training

**Objective:** sampled next-item softmax; sampled alternatives are not observed negative clicks

Architecture:

```json
{
  "width": 32,
  "heads": 4,
  "ns_tokens": 3,
  "history_length": 32,
  "pyramid": [
    8,
    0
  ],
  "expansion": 2
}
```

Experiment config:

```json
{
  "seed": 42,
  "selection_seed": 20261126,
  "epochs": 3,
  "batch_size": 256,
  "negatives": 15,
  "learning_rate": 0.002,
  "weight_decay": 0.0001,
  "validation_users": 256,
  "test_users": 1000,
  "candidate_batch": 2048,
  "metadata": false,
  "threads": 4
}
```

## Одинаковый test protocol

| Модель | Users | Items | R@10 | NDCG@10 | Cov@20 | Gini@20 |
| --- | --- | --- | --- | --- | --- | --- |
| content_based | 1000 | 26322 | 0.014000 | 0.007442 | 0.315630 | 0.827464 |
| hybrid | 1000 | 26322 | 0.054000 | 0.028388 | 0.204164 | 0.927341 |
| item_cf | 1000 | 26322 | 0.051000 | 0.028973 | 0.311564 | 0.842417 |
| onetrans | 1000 | 26322 | 0.024000 | 0.011454 | 0.005281 | 0.998944 |
| popularity | 1000 | 26322 | 0.022000 | 0.010517 | 0.000988 | 0.999232 |
| user_cf | 1000 | 26322 | 0.055000 | 0.027156 | 0.169554 | 0.941591 |

**Ограничение:** test использует выбранную подвыборку пользователей; полный каталог не означает всех test users.

![NDCG@10: OneTrans против hybrid_rrf на одном test protocol](../../../docs/reports/figures/ndcg-comparison.png){width=95%}

Столбцы — измеренные значения; отрицательная разница не скрывается и не заменяется другим test.

## Paired NDCG@10: OneTrans минус baseline

| Baseline | Разница | CI low | CI high | Users |
| --- | --- | --- | --- | --- |
| content_based | 0.004012 | -0.002521 | 0.010726 | 1000 |
| hybrid | -0.016934 | -0.025100 | -0.009093 | 1000 |
| item_cf | -0.017520 | -0.026730 | -0.007881 | 1000 |
| popularity | 0.000937 | -0.000962 | 0.002869 | 1000 |
| user_cf | -0.015702 | -0.023434 | -0.008194 | 1000 |

Отрицательная разница — реальный отрицательный результат, а не основание скрыть модель или сменить test. Бизнес-эффект из неё не выводится.

## Training trajectory

| Epoch | Examples | Loss | Train, s | Valid NDCG@10 | Peak RSS MB |
| --- | --- | --- | --- | --- | --- |
| 1 | 533148 | 2.095163 | 67.08 | 0.017762 | 1152.31 |
| 2 | 533148 | 1.825208 | 64.59 | 0.014340 | 1152.31 |
| 3 | 533148 | 1.648127 | 64.33 | 0.012160 | 1152.31 |

## Сегменты и latency

| Сегмент | Users | Recall@10 | NDCG@10 |
| --- | --- | --- | --- |
| users_3_9 | 870 | 0.025287 | 0.012096 |
| users_10_19 | 97 | 0.020619 | 0.009595 |
| users_20_plus | 33 | 0.000000 | 0.000000 |
| item_tail_lt50 | 521 | 0.000000 | 0.000000 |
| item_mid_50_500 | 412 | 0.000000 | 0.000000 |
| item_head_500_plus | 67 | 0.358209 | 0.170955 |

Latency record (фиксированный протокол этого run):

```json
{
  "p50": 0.046602562491898425,
  "p95": 0.055327750011929314
}
```

Cache counters:

```json
{
  "exact_hits": 12000,
  "misses": 1000,
  "append_first_layer_kv_reused": 0,
  "deep_layers_recomputed": 1000,
  "invalidations": 0
}
```

Checkpoint SHA256:

```
de64463ec829c44e96953379b402494b71a6216fd655446edea43485f8071dc7
```

## Реальный HTTP smoke / serving

| Поле | Измерение |
| --- | --- |
| requests | 100 |
| serial | True |
| seconds | 4.7728552499902435 |
| QPS | 20.95181914435901 |
| p50 seconds | 0.04685733349469956 |
| p95 seconds | 0.05246165834978456 |

Это последовательная localhost-нагрузка, не доказательство p95 при production concurrency. Health сообщает реальный model/checkpoint; raw user IDs в PDF не включаются.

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

# OneTrans: воспроизводимый второй блок

Реализован промышленный ranker OneTrans (ByteDance/NTU, первая публикация
30.10.2025), адаптированный к next-item задаче Amazon Video_Games. Это собственная
уменьшенная реализация по [первичной статье, v3](https://arxiv.org/html/2510.26104v3),
а не production веса ByteDance. Факт промышленного применения описан авторами
в §4.6 и Table 2. Чужой GMV uplift не является результатом этого стенда.

## Архитектура и fidelity

История S и non-sequential NS токены проходят единый causal stack. NS получаются
Auto-Split проекцией, параметры QKV/FFN общие у S и отдельные у каждого NS.
Блоки имеют RMSNorm pre-norm и residual; pyramid сокращает queries/outputs,
сохраняя все K/V входа соответствующего слоя. Отдельные S/NS проходы вычисляют
тот же результат, что общий reference graph. [OneTrans §3](https://arxiv.org/html/2510.26104v3#S3).

| Fidelity | Код | Проверка |
|---|---|---|
| F01 unified S/NS | `OneTrans.uncached`, `encode_prefix`, `score_cached` | `test_cache_matches_combined_graph_with_padding_and_empty` |
| F02 Auto-Split | `OneTrans.nonsequential_tokens` | combined/reference equivalence, gradients |
| F03 S projection/time merge | `OneTrans.sequential_tokens`, `OneTransFeatures.from_data`, `chronological_merge` | `test_chronological_multistream_merge_preserves_real_type`, train-prefix test |
| F04 RMSNorm/residual | `OneTransBlock` | reference equivalence, finite loss/gradients |
| F05 mixed causal QKV | `MixedProjection`, `OneTransBlock.forward` | `test_causal_future_and_ns_do_not_change_prefix`, specific params test |
| F06 mixed FFN | `MixedFFN` | specific params/gradients, loss reduction |
| F07 pyramid full K/V | `OneTransBlock.prefix`, `forward` | `test_pyramid_queries_see_full_keys_before_slicing` |
| F08 candidate head | `OneTrans.score_cached`, `uncached` | candidate/chunk equivalence |
| F09 candidate cache | `PrefixCache`, `OneTransRecommender.prefix_for` | `test_checkpoint_mapping_and_chunk_invariance` |
| F10 cross-request reuse | `prefix_for`, first-layer reuse в `prefix` | `test_append_reuses_first_layer_kv_and_recomputes_deep` |
| F11 objective/protocol | `recsys.eval.block2` | negative sampler, frozen selection, leakage and fingerprint tests |
| F12 bounded runtime | `recommend`, candidate chunks | CPU/MPS benchmark, full-catalog final evaluation |

Набор данных содержит один реальный review поток. Общая функция merge сохраняет
типы нескольких потоков, но основной модельный прогон обучает единственный
S projection и один behavior type; cart/click события не фабрикуются. Метаданные
brand/category поддержаны как опция, в основном эксперименте выключены.
Snapshot `average_rating`/`rating_number` не используются из-за риска будущих
агрегатов. Item identity vocabulary обучается только на train; holdout-only item
получает unknown embedding. User embedding относится к известным train users.

Cross-request cache не обещает полный инкрементальный deep stack при движущейся
pyramid. При append до лимита переиспользуются K/V первого слоя; глубокие слои
пересчитываются. При смене окна/порядка история инвалидирует cache. Это явно
отражено счётчиками `append_first_layer_kv_reused`, `deep_layers_recomputed`,
`invalidations`, `exact_hits`, `misses`. Повтор одного префикса переиспользует
все его layer caches. Переобучение/load создаёт новый cache. CUDA FlashAttention
не заявляется: реализация использует математически эквивалентный PyTorch SDPA.

## Протокол и ограничения

Train: 628 416 событий, 533 148 next-item prefix примеров за эпоху. Все train
примеры используются три эпохи с seed 42. Отрицательные альтернативы выбираются
равномерно из train-observed каталога с исключением target и представленной
истории; это sampled-softmax, не observed negative clicks. История обрезается
до 32 событий. Возможны false negatives среди будущих/старых взаимодействий;
отсутствие impression logs не позволяет оценить настоящий CTR.

Valid: заранее выбранные 256 users; checkpoint выбирается по valid NDCG@10.
Test: заранее замороженная uniform выборка 1000 users с selection seed 20261126;
все модели оцениваются на тех же users/targets по полному каталогу 26 322 items.
Полнокаталожная оценка не означает всех 95 268 test users. Отдельные segments и
paired bootstrap показывают неопределённость этой выборки. Valid/test используют
только train историю, исключаются train-seen items. Результат не является
индуктивной оценкой новых items: mapping строится по union split.

`stats.json` содержит 98 906 users и 26 354 items после five-core до окончательного
user фильтра; `make_splits` удаляет пользователей с недостаточной train историей.
`load_dataset` строит mapping по фактически оставшимся train+valid+test, поэтому
получается 95 268 users и 26 322 items. Использованы существующие parquet без
перегенерации; SHA каждой части сохранён в manifest. У всех baseline те же данные.

Width 32, четыре головы, три NS токена, pyramid `[8, 0]`, FFN expansion 2,
3 963 041 параметр. Собственный head/softmax loss, размер и single behavior input
обозначены адаптацией; online CTR/CVR, private features и distributed serving
ByteDance не воспроизводятся. Нельзя выдавать этот эксперимент за повтор их A/B.

## Команды

Из корня `recsys-ecommerce`; существующая среда `uv sync` содержит зависимости.
Для worktree явно задать `PYTHONPATH=src` и `RECSYS_DATA_DIR` на общий каталог data.

```sh
uv run python -m recsys.eval.block2 benchmark --config configs/block2.toml --output artifacts/block2/run-20261126 --device cpu
uv run python -m recsys.eval.block2 train --config configs/block2.toml --output artifacts/block2/run-20261126 --device cpu
uv run python -m recsys.eval.block2 evaluate --config configs/block2.toml --output artifacts/block2/run-20261126 --device cpu
uv run python -m recsys.serving.onetrans_api --checkpoint artifacts/block2/run-20261126/model.pt --port 8002
```

Существующий checkpoint и финальные test результаты не перезаписываются: для
нового эксперимента нужен новый `--output`. Нельзя изменять config/inputs/cohort
внутри существующего run. Source SHA каждого этапа сохраняется в отдельном
`provenance_<stage>_<device>.json`; исходный training snapshot сохранён локально
в `training-source/`. Последующие изменения только typing/документации не заменяют
это происхождение фактического обучения.

HTTP: `GET /health` показывает SHA реального checkpoint и dataset fingerprint;
`GET /recommend?user_id=...&k=10` отдаёт ранжирование; неизвестный user получает
явно помеченный popularity fallback. `GET /metrics` — отдельные Prometheus
requests/latency/cache counters. Старый API и registry не изменены.

Артефакты: `manifest.json`, frozen `selection.npz`, CPU/MPS benchmarks,
`training.json`, `checkpoint.json`, `model.pt`, `test_*.json`, `predictions_*.npz`,
`paired_ndcg10.json`. `model.pt` — локальный бинарный checkpoint, намеренно не Git
asset; отчёт ссылается на его SHA. Rollback — остановить отдельный процесс 8002;
предыдущий сервис и исходные данные не затронуты.

# OneTrans: фактически реализованные блоки и доказательства

Дата: 2026-11-26. Это evidence после Execute, не план. Метод: OneTrans,
arXiv:2510.26104v3 (первая публикация 2025-10-30), промышленное применение
ByteDance описано в [первичной статье §4.6](https://arxiv.org/html/2510.26104v3#S4.SS6).
Результаты ниже — собственная уменьшенная next-item адаптация на Amazon, а не
повтор production A/B авторов. Подробный протокол: [onetrans.md](onetrans.md).

| ID | Реальный блок / точка кода | Исполнимое доказательство |
|---|---|---|
| F01 | Общий S/NS causal graph: `src/recsys/models/onetrans.py:277`, эквивалентный split: `:243`, `:258` | `tests/test_onetrans.py:36`: combined vs cached, padding/empty |
| F02 | NS Auto-Split из user/candidate/context: `onetrans.py:234` | `tests/test_onetrans.py:36`, `:70`: эквивалентность и gradient |
| F03 | S field projection: `onetrans.py:228`; chronological train ordering: `onetrans_features.py:27`; merge helper: `:74` | `tests/test_onetrans.py:102`, `:119` |
| F04 | RMSNorm pre-norm/residual: `onetrans.py:103`, `:168` | `tests/test_onetrans.py:36`, `:86`: finite values, реальное снижение loss |
| F05 | QKV shared для S, отдельные NS: `onetrans.py:66`; causal mask `:168` | `tests/test_onetrans.py:59`, `:70`: future isolation, независимые параметры |
| F06 | Mixed FFN: `onetrans.py:81` | `tests/test_onetrans.py:36`, `:70`, `:86` |
| F07 | Pyramid Q tail / полный K,V входа слоя: `onetrans.py:129`, `:168` | `tests/test_onetrans.py:48`: exact full-attention затем slice |
| F08 | Настоящий candidate score head: `onetrans.py:258`, `:277` | `tests/test_onetrans.py:127`; `test_onetrans_api.py:18` |
| F09 | Все layer caches общего S prefix: `onetrans.py:48`; LRU: `onetrans_recommender.py:103` | `tests/test_onetrans.py:127`: chunks 1/32 совпадают; HTTP counters |
| F10 | Между запросами: exact hits; append KV первого слоя; глубокие пересчитываются: `onetrans_recommender.py:103`, `onetrans.py:129` | `tests/test_onetrans.py:149`: append равен fresh; window shift invalidates; явные layer/recompute counters |
| F11 | Train-only features/prefix: `onetrans_features.py:27`, `:59`; train/eval CLI: `src/recsys/eval/block2.py` | leakage test `test_onetrans.py:102`; negative/bootstrap tests `tests/test_block2_evaluation.py`; fingerprint rejection `:127`; замороженный `selection.npz` |
| F12 | Bounded catalog batches/streaming top-k: `onetrans_recommender.py:153`; PyTorch SDPA | `benchmark_cpu.json`, `benchmark_mps.json`, `test_onetrans.json`, 100-request `http_smoke.json` |

Пути коротких имён в таблице относятся к `src/recsys/models/`. Артефакты относятся
к `artifacts/block2/run-20261126/`. Функции тестов и смысл проверок также приведены
в runbook; строки даны для текущего Execute snapshot.

Важные границы fidelity: один реальный review stream, один S behavior type;
helper для нескольких потоков проверен отдельно, но multi-behavior production
данные не фабриковались. История 32 события, width 32, heads 4, NS 3,
pyramid `[8,0]`, expansion 2; 3 963 041 параметр. Metadata выключены.
Custom next-item sampled-softmax head заменяет недоступные CTR/CVR labels;
никаких synthetic watch-duration/RL substitutes. FlashAttention CUDA kernels,
private features, distributed ByteDance serving и полный deep-layer incremental
cache не заявляются. Безопасная invalidation/пересчёт сохраняет точное scoring.

## Фактический эксперимент

Train: 628 416 событий, 533 148 prefix examples ×3 epochs, seed 42. Loss:
2.095163 →1.825208 →1.648127. Train CPU: 196.003 s суммарно, validation 36.537 s.
Checkpoint выбран по valid NDCG@10 на 256 заранее выбранных users: epoch 1,
valid NDCG@10=0.017762. SHA256:
`de64463ec829c44e96953379b402494b71a6216fd655446edea43485f8071dc7`.

Test: **1000 замороженных пользователей, полный каталог 26 322**, одинаковые
users/targets/split для всех моделей, train-seen исключены. Это не оценка всех
95 268 test users. Данные/код/config/cohort SHA записаны в manifest и provenance.

| Модель | Recall@10 | NDCG@10 | Coverage@20 | Scoring 1000 users, s |
|---|---:|---:|---:|---:|
| OneTrans | 0.024 | 0.011454 | 0.005281 | 47.402 |
| Popularity | 0.022 | 0.010517 | 0.000988 | 0.173 |
| Content | 0.014 | 0.007442 | 0.315630 | 0.631 |
| Item-CF | 0.051 | 0.028973 | 0.311564 | 0.072 |
| User-CF | 0.055 | 0.027156 | 0.169554 | 0.060 |
| Hybrid | 0.054 | 0.028388 | 0.204164 | 1.060 |

OneTrans проиграл hybrid: paired mean ΔNDCG@10=-0.016934,
95% bootstrap CI [-0.025100,-0.009093], 2000 paired resamples.
Отличие от popularity неубедительно: CI [-0.000962,0.002869] включает ноль.
У 521 tail target (train count<50) у OneTrans нет попаданий@10, у hybrid —12.
Результат показывает popularity concentration; positive production uplift не
заявляется, hyperparameters после просмотра test не менялись.

## HTTP и gates

Реальный HTTP deployment: `recsys.serving.onetrans_api`, localhost:8002.
100 последовательных запросов: 4.772855 s, 20.9518 req/s,
p50=46.857 ms, p95=52.462 ms, max=68.421 ms. Все 100 ранжирований имеют
20 уникальных допустимых unseen IDs и SHA ожидаемого checkpoint. Проверены
unknown-user popularity fallback и invalid k→422. Это serial нагрузка,
не предел concurrent throughput. Сырые ответы и метрики: `http_smoke.json`,
`http_metrics.prom`. API оставлен работающим для демонстрации; restart-команда
в runbook. Старые API/registry/deploy не изменялись.

Проверки Execute worktree: 28 pytest passed; ruff check pass;
ruff format --check:50 files; mypy:29 source files без ошибок;
`uv build` собрал wheel и sdist. Независимая Validate стадия ещё должна оценить
это доказательство относительно полного задания.

# Историческое обоснование выбора (до реализации)

# Fidelity decision: промышленный метод RecSys — 2026-11-26

Статус: документ исследования, не реализация. Архитектурное согласование получено пользователем во время стадии; изменения кода этим агентом не выполнялись. По дополнительному поручению оркестратора актуализирован также основной `block2-plan-2026-11-26.md`. Дата проверки источников: 2026-11-26.

## Рекомендация

Выбрать **OneTrans**, адаптированный к next-item ranking на имеющемся Video_Games, вместо OneRec-V2 без обязательной feedback-части. Это смена кандидата на основании fidelity gate, а не сужение задания до Two-Tower. OneTrans не требует RL, поэтому нет необходимости выдумывать watch duration или reward labels. Реализовать все его основные алгоритмические блоки и отдельно проверить serving cache.

Первое размещение OneTrans — 30.10.2025; проверенная версия v3 — 02.02.2026. Авторы связаны с ByteDance и NTU. Статья описывает промышленный ranker, а не generative retrieval. Production evidence: §4.6 — user-level A/B в Feeds и Mall, Table 2 отмечает реально развёрнутые модели. Это доказательство применения метода у авторов, не нашего внедрения. [Метаданные](https://arxiv.org/abs/2510.26104), [полный первичный текст](https://arxiv.org/html/2510.26104v3).

R03 закрывается первичной публикацией и разбором промышленного метода; R04 будет закрыт только реальным обучением, checkpoint, inference, deployment и проверенной matrix ниже. Сейчас ни один из этих пунктов не объявлен выполненным. Полного совпадения с закрытыми весами, производственными признаками и метриками ByteDance на Amazon получить нельзя; задание требует реализации алгоритма, а не повторения чужого production uplift.

## Проверенные доступные входы

`recsys-ecommerce/src/recsys/data/prepare.py` сохраняет `user_id`, `item_id`, `rating`, `timestamp`, `rank_from_end`. Проверены реальные столбцы `data/processed/Video_Games/train.parquet`. Число train отзывов по rating: 1→37 657, 2→27 727, 3→55 344, 4→107 596, 5→400 092, всего 628 416. Это наблюдаемые ratings, не клики и не impressions.

`items.parquet` формируется с title, brand, categories, top_category, price и другими полями. Для обучения нужны только существующие значения, явная обработка missing, train-only vocab/statistics. `average_rating` и `rating_number` из статического снимка могут включать будущее относительно event time: их исключить из основного эксперимента. Снимок price/категорий тоже не является гарантированным historical snapshot; статические метаданные допустимы только с явно обозначенной closed-world оценкой и отдельной абляцией без них.

Есть одна реальная последовательность review events с timestamp. Нет нескольких источников click/cart/purchase, request IDs, impressions, watch duration, real CTR/CVR labels или моментальных снимков признаков. Не размножать одно review событие в фиктивные cart/click потоки. Архитектура должна поддерживать несколько реальных потоков, но основной Amazon experiment использует один; это ограничение данных, не удаление блока модели.

## Матрица OneTrans: блок → реализация → evidence

Краткое изложение первичного алгоритма (§3): S и NS токены объединяются; Auto-Split строит NS токены; S проецируются по типу поведения. Применяются pre-norm RMSNorm, mixed causal QKV и mixed FFN: S параметры общие, NS отдельные. Pyramid сокращает хвост запросов, сохраняя полный K/V текущего слоя. Cache разделяет S обработку и candidate-specific NS; предусмотрено переиспользование между запросами. FlashAttention/mixed precision/recomputation — оптимизации исполнения. Источник: [OneTrans §3.2–3.5](https://arxiv.org/html/2510.26104v3#S3).

| ID | Блок статьи | Что реализовать на наших данных | Приёмочное доказательство |
|---|---|---|---|
| F01 | Unified S/NS tokens | История item events перед NS user/candidate/context; все токены одной ширины; никакого отдельного late-fusion sequence encoder | Shape/order tests, state_dict и forward trace показывают единый stack |
| F02 | NS Auto-Split | Конкатенация embedding доступных полей → один MLP → reshape в несколько NS токенов; missing field явный | Сравнение reshape/MLP с ручным reference; все NS слоты получают gradient |
| F03 | S projection и merge | Общая проекция event fields для каждого типа; timestamp sort; поддержка type indicators и SEP при нескольких потоках | Реальные timestamps не меняют порядок; fixture с двумя типами проверяет merge; основной run честно one-stream |
| F04 | Pre-norm residual block | RMSNorm до attention и FFN; корректные residual пути | Численная эквивалентность small reference; finite gradients на padding/empty history |
| F05 | Mixed causal QKV | Одна S матрица и отдельные Q/K/V для каждого NS слота; NS видят предшествующую историю, будущие токены запрещены | Разные NS параметры; perturbation future/padding не меняет ранние outputs; S outputs не зависят от candidate |
| F06 | Mixed FFN | S FFN общий, NS FFN независимые; слоты сохраняют identity при сокращении истории | Parameter-sharing tests; gradients разных NS слотов не смешиваются по ошибке |
| F07 | Pyramid | На слое вычислять Q для retained tail и NS, K/V — для всего входа слоя; сокращать только выход | Сравнение с full attention и последующим exact slice; сравнение FLOPs/shapes; NS не теряются |
| F08 | Candidate scoring | Head поверх финальных NS; один score для пары user/candidate | Batch-vs-single равенство; изменение candidate влияет на score, prefix остаётся общим |
| F09 | Candidate KV reuse | Prefix S вычисляется один раз для user/history; разные candidate NS используют его по слоям | Cached/uncached scores и top-k совпадают в допуске; измерены cache hits и latency |
| F10 | Cross-request KV | Cache keys включают model SHA и fingerprint истории/схемы; append path и invalidation | Полный пересчёт против reuse после append; нет reuse после model update/history truncation/reorder |
| F11 | Training и ranking | Собственный явно описанный next-item objective; основной протокол сравнения общий для всех моделей | Нет valid/test в train history; frozen config/seed/splits/SHA; checkpoints восстанавливают те же outputs |
| F12 | Оптимизации | PyTorch attention reference; memory-bounded batches; precision/recomputation включать только после проверки | CPU/MPS runtime измерен; ускорение и GPU MFU авторов не приписываются нашему устройству |

Пункты F01–F10 обязательны для заявления о полном core implementation. Одного `nn.TransformerEncoder` с item embeddings недостаточно. F12 не требует NVIDIA FlashAttention на Apple: отсутствие конкретного CUDA kernel допустимо как documented hardware deviation при совпадающей математике.

Для F10 есть инженерная неопределённость: при sliding-window history и меняющихся границах pyramid нельзя слепо дописывать KV. Корректность важнее cache hit rate: хранить достаточный layer state и валидировать границы, при несовместимости делать полный пересчёт. Пока append equivalence не доказана, cross-request reuse не считать реализованным. Cached serving не должен менять ранжирование.

Публикация не задаёт в прочитанном методическом разделе однозначно все детали position encoding/head/loss для нашей задачи. Не приписывать ей выдуманные RoPE/SwiGLU/softmax objective; дополнительные решения обозначить собственными и покрыть тестами. Точную width/depth/pyramid schedule зафиксировать в config до train; маленькая модель сохраняет блоки, а не пропускает их.

## Протокол обучения и оценки — собственная адаптация

Рекомендуемый основной objective: next-item ranking на реальных последовательностях, с честно обозначенным train-time candidate sampling либо exact chunked catalog objective. Sampling создаёт контрастивные альтернативы, **не** реальные отрицательные клики. Это не synthetic substitute для отсутствующего RL или duration: RL вообще не часть выбранного метода. Если принципиально запрещено любое candidate sampling, выбирать полнокаталожный objective с bounded chunks, а не называть неизвестные события наблюдёнными отрицаниями.

Дополнительный grounded experiment возможен по реальным ratings: positive ≥4, negative ≤2, neutral 3 исключается; пороги и selection bias описать. Такой head предсказывает условную положительную оценку среди оставивших отзыв, не CTR. Он не заменяет общую next-item оценку baseline.

Сохранить исходный leave-last-out как основной сравнительный protocol: train events обучают историю/веса; valid выбирает конфигурацию; test используется один раз для финальных выводов. Для одинаковости исключать train-seen везде; отдельный realistic протокол train+valid history на test допускается только при пересчёте всех baseline. Item/user mapping из union split — известный transductive protocol, не unseen-item inference. Внутри train next-item примеры строить по префиксу до target; никакой aggregate feature не использует будущие события этого пользователя.

Test ranking **по всему каталогу**, не по 100 sampled candidates. Scoring вести по пользователям и candidates ограниченными пакетами, поддерживать streaming top-k; не создавать giant tensor users×items×sequence. На validation можно определить candidate chunk size, но нельзя менять сравниваемый каталог. Качество: Recall/NDCG/MRR/MAP и coverage/novelty/diversity, segments и paired CI. Latency отдельно по fixed history/candidate count/batch/hardware, warm/cold cache и batch-vs-single. Для reviewer сохранить per-user results, config и raw timings. Качество ниже hybrid — допустимый результат исследования.

## Почему не OneRec / OneRec-V2

OneRec (26.02.2025) — production генерация сессий Kuaishou: semantic IDs, encoder-decoder/MoE, session-wise targets, reward model и iterative DPO. Сессии отбираются по engagement; reward использует session watch time и взаимодействия. Amazon reviews не содержат настоящие sessions, impressions и duration; нарезать каждые пять отзывов и выдать их за показанную сессию было бы подменой. Удалить RM/DPO — также потеря ключевой части. Источник: [OneRec §3, §5.5](https://arxiv.org/html/2502.18965v1).

OneRec-V2 (28.08.2025) — production Kuaishou/Kuaishou Lite; кроме lazy decoder с shared KV/GQA/semantic IDs, ключевые блоки — duration-aware reward shaping и feedback-driven GBPO. На Amazon нет требуемого real video feedback. Ratings не эквивалентны duration buckets/dislikes в этом алгоритме. Поэтому уменьшенный SFT-only вариант — неполная V2, не рекомендуемый способ закрыть R04. Источник: [OneRec-V2 §2–4](https://arxiv.org/html/2508.20900v1).

Альтернатива при желании именно V2: настоящий публичный video-feedback dataset вместо Amazon и повтор baseline на нём; доступность необходимых сигналов нужно проверить отдельно. Это больший объём данных и новый протокол, тогда как OneTrans сохраняет имеющийся e-commerce case.

## RankMixer: запасной production путь

ByteDance RankMixer (2025) содержит feature tokens, parameter-free multi-head token mixing и per-token FFN; также описан Sparse-MoE вариант. Авторы сообщают full-traffic Douyin deployment dense модели, а не только offline benchmark. [Первичная статья](https://arxiv.org/html/2507.15551v3).

На Video_Games его feature-interaction core проще и дешевле воспроизвести, чем OneTrans. Он хорош, если основной вопрос — scalable interaction ranking, но temporal sequence часть пришлось бы добавлять отдельно: это менее цельная демонстрация для существующего next-item case. Отсутствие MoE не делает реализацию неполной **dense** RankMixer, однако её нельзя выдавать за sparse вариант. Избран OneTrans, потому что единый sequence+feature stack полезнее для исследования и не требует отсутствующих RL сигналов. RankMixer — резерв после конкретного ресурсного замера, не незаметная замена во время реализации.

## Официальный deployable checkpoint: что реально даёт

[OpenOneRec/OneRec-1.7B](https://huggingface.co/OpenOneRec/OneRec-1.7B) — официальный checkpoint на Qwen3, BF16; [исходники](https://github.com/Kuaishou-OneRec/OpenOneRec) содержат tokenizer, pretrain, distillation, RL, benchmarks. Публичный релиз обозначен 01.01.2026, technical report 31.12.2025. Это **OpenOneRec foundation model**, не выпущенные веса того же lazy decoder OneRec-V2. [Model card](https://huggingface.co/OpenOneRec/OneRec-1.7B/blob/main/README.md?code=true).

Собственная оценка ресурса: 1.7B×2 bytes ≈3.4 GB только веса; даже с overhead inference-кандидат разумен для 24 GB, но это оценка нижней границы, не доказательство реального fit/latency. Full optimizer training и совместное резидентное размещение нескольких моделей — отдельный вопрос. GPU/backend совместимость, реальные peak RAM и loading ещё не проверены.

Официальный training pipeline предусматривает GPU/distributed инфраструктуру; [pretrain README](https://github.com/Kuaishou-OneRec/OpenOneRec/blob/main/pretrain/README.md) показывает NCCL/FSDP/MPI, поэтому неизменённый recipe не считать macOS-ready. Для новых Amazon IDs нужны tokenizer/alignment, а не подача произвольных item numbers в chat template. Официальный benchmark использует свои product/video IDs: готовый checkpoint не гарантирует Amazon ranking без adaptation. Не найдено первичного доказательства, что именно этот публичный checkpoint уже обслуживает production; нельзя переносить факт deployment OneRec-V2 на него.

Вывод: официальный 1.7B годится как дополнительное deploy/inference исследование, но сам по себе не устраняет fidelity/production mismatch и не предпочтительнее OneTrans для R03/R04.

## Исходники и gate перед кодом

В проверенной статье OneTrans нет ссылки на официальный implementation/checkpoint. Найденные [WestbrookLong/OneTrans_Pytorch](https://github.com/WestbrookLong/OneTrans_Pytorch) и [Akko2003/OneTrans](https://github.com/Akko2003/OneTrans) — сторонние репликации, не доказательство author-code fidelity. Их можно изучить после проверки лицензий/commit SHA, но causal/pyramid/cache правила сверять с первичной статьёй. Не выполнять чужие install scripts как часть чтения. Реализация в нашем PyTorch проекте может быть собственной по опубликованным формулам.

Предлагаемое изменение конкретного plan: `models/onetrans.py`, `models/onetrans_features.py`, отдельный `eval/block2.py`, `serving/block2_api.py`; schema действующего сервиса сохраняется. Имя runtime модели — `onetrans`, отчёт описывает next-item adaptation и размер. Не сохранять файлы/labels `onerec_v2`, если реально выбран другой метод.

Архитектурное подтверждение получено. До основного train нужны: зафиксированные no-leakage feature schema/objective; замер tiny batch на доступном backend; короткая проверка uncached/cached equivalence и memory-bound catalog scoring. Tiny run доказывает pipeline, затем обязательны настоящее обучение на documented данных, baseline comparison и service deployment. Этот документ устраняет методический RL blocker, но не подменяет экспериментальные доказательства готовности.

# Обзор современной RecSys: 2025–2026

Research gate завершён: **31 уникальная статья** с первой публикацией не ранее 2025 года. Проверены первичные arXiv metadata/abstract и выбранные фрагменты method/evaluation каждого источника. Это содержательный обзор выбранных разделов, **не полный постраничный разбор всех статей и не воспроизведение экспериментов**. Все метрики ниже — сообщения авторов. Дата доступа: 2026-11-26.

Даты берутся из `[v1]` на arXiv, а не из conference year или latest revision. Используются текущие metadata заголовков/авторов; изменения версии у PinRec/GenRank отмечены. Семейство OneRec включает самостоятельные technical reports, но не считается несколькими независимыми подтверждениями одного эффекта. Метаданные и аналитические поля доступны в соседнем JSON.

Распределение корпуса по году первой публикации:

| Год первой публикации | Работ |
| --- | --- |
| 2025 | 27 |
| 2026 | 4 |
| Всего | 31 |


## Синтез и решение для реализации

Промышленные архитектуры не сводятся к одному «генеративному Transformer». OneRec делает session generation и preference alignment; TBGRecall меняет единицу обучения на session и отделяет nearline retrieval; COBRA смешивает sparse и dense пространство; OneTrans объединяет последовательности и feature interaction; RankMixer оптимизирует аппаратную эффективность feature mixing. Поэтому смена имени существующего Two-Tower не закрывает задание.

Основной кандидат — [OneTrans](https://arxiv.org/abs/2510.26104): production A/B описан, ключевые архитектурные блоки опубликованы, обязательного недоступного feedback RL нет. Уменьшенная адаптация должна сохранять unified tokenization, token-specific non-sequential/shared sequential параметры и корректное attention/cache поведение. Частные impression features и промышленный масштаб на Amazon не воспроизводятся; это честно фиксируется в fidelity matrix и отчёте. Матрицу реализации ведёт Execute/Plan, этот обзор её не заменяет.

[RankMixer](https://arxiv.org/abs/2507.15551) — резервный промышленный ranker без RL, но не генеративный retrieval. [TBGRecall](https://arxiv.org/abs/2508.11977) — сильная session-retrieval альтернатива при использовании RecFlow и корректной session semantics. [COBRA](https://arxiv.org/abs/2503.02453) — альтернатива с публичным offline протоколом и промышленным A/B, но требует реализации SID+dense cascade+BeamFusion.

У [RPG](https://arxiv.org/abs/2506.05781), [GRID](https://arxiv.org/abs/2507.22224) и [MiniOneRec](https://arxiv.org/abs/2510.24431) есть открытые ключевые блоки; это делает их удобнее для воспроизводимости, но академическая публикация авторов из бигтеха не доказывает production deployment. Ни один найденный источник не позволяет заявить одновременно полностью открытый исходный промышленный training corpus, exact serving pipeline и независимую репликацию online эффекта. Выбор OneTrans — реализация опубликованного промышленного алгоритма в ограниченной среде, а не обещание повторить исходный GMV lift.

В SID направлении нет универсального лучшего tokenizer: [GRID](https://arxiv.org/abs/2507.22224), [scaling study](https://arxiv.org/abs/2509.25522) и [reproducibility study](https://arxiv.org/abs/2609.24430) показывают зависимость от protocol/data/capacity. Проверять collisions, utilization, code length и модельную ёмкость следует вместе с ranking metrics. Для [cold-start](https://arxiv.org/abs/2603.29845) нужен самостоятельный протокол, поскольку обычная 5-core warm-start оценка его не доказывает.

Практический протокол: одинаковые users/items/splits для всех baseline; tokenizer/negative sampling только train; selection по valid; full-catalog test с seen filtering; paired confidence intervals; память/latency/training time рядом с Recall/NDCG. CTR на синтетическом трафике проверяет мониторинг, а не доказывает business uplift. Версии источников фиксируются: PinRec и GenRank меняли название/содержание, а GenCTR впервые опубликован в 2025, хотя online experiment описывает 2023.

## Уровни промышленного доказательства

`offline_only` — benchmarks, без подтверждённого внедрения; `systems_measurement` — измерения системного компонента; `production_shadow` — production-like shadow traffic без прямой причинной оценки бизнес-метрик; `online_ab_reported` — авторский online A/B; `production_reported` — заявленное действующее внедрение. Даже последние два уровня не являются нашей независимой верификацией.

## Карточки работ

### 1. OneRec: Unifying Retrieve and Rank with Generative Recommender and Iterative Preference Alignment

[Первичный источник](https://arxiv.org/abs/2502.18965) · arXiv:2502.18965 · Wed, 26 Feb 2025 · DOI: 10.48550/arXiv.2502.18965

Авторы: Deng, Jiaxin; Wang, Shiyao; Cai, Kuo; Ren, Lejian; Hu, Qigen; Ding, Weifeng; Luo, Qiang; Zhou, Guorui.

Организация: Kuaishou.

**Метод.** Encoder-decoder с sparse MoE генерирует сессию; IPA выбирает preference пары через reward model и DPO.

**Данные и оценка.** Закрытые short-video логи; offline ablations и online 1% трафика. Основной текст v1 сообщает watch-time +1.68%, abstract округляет до +1.6%.

**Ограничения и критическая интерпретация.** Reward model и пользовательские взаимодействия закрыты; авторы отмечают слабые интерактивные показатели. Удаление IPA меняет проверяемый метод.

**Применимость.** Для обзора единого retrieval/ranking; полная реплика на Amazon требует отдельной fidelity договорённости.

**Evidence:** `online_ab_reported`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2502.18965v1).

### 2. OneRec Technical Report

[Первичный источник](https://arxiv.org/abs/2506.13695) · arXiv:2506.13695 · Mon, 16 Jun 2025 · DOI: 10.48550/arXiv.2506.13695

Авторы: Zhou, Guorui; Deng, Jiaxin; Zhang, Jinghao; Cai, Kuo; Ren, Lejian; Luo, Qiang; Wang, Qianqian; Hu, Qigen; Huang, Rui; Wang, Shiyao; Ding, Weifeng; Li, Wuchao; Luo, Xinchen; Wang, Xingmei; Cheng, Zexuan; Zhang, Zixing; Zhang, Bin; Wang, Boxuan; Ma, Chaoyi; Song, Chengru; Wang, Chenhui; Wang, Di; Meng, Dongxue; Yang, Fan; Zhang, Fangyu; Jiang, Feng; Zhang, Fuxing; Wang, Gang; Zhang, Guowang; Li, Han; Hu, Hengrui; Lin, Hezheng; Cheng, Hongtao; Cao, Hongyang; Wang, Huanjie; Huang, Jiaming; Chen, Jiapeng; Liu, Jiaqiang; Jia, Jinghui; Gai, Kun; Hu, Lantao; Zeng, Liang; Yu, Liao; Wang, Qiang; Zhou, Qidong; Wang, Shengzhe; He, Shihui; Yang, Shuang; Yang, Shujie; Huang, Sui; Wu, Tao; He, Tiantian; Gao, Tingting; Yuan, Wei; Liang, Xiao; Xu, Xiaoxiao; Liu, Xugang; Wang, Yan; Wang, Yi; Liu, Yiwu; Song, Yue; Zhang, Yufei; Wu, Yunfan; Zhao, Yunfeng; Liu, Zhanyu.

Организация: Kuaishou.

**Метод.** Развивает OneRec: lifelong sequence compression, MoE, RL preference alignment и инфраструктурная оптимизация.

**Данные и оценка.** Kuaishou/Kuaishou Lite; production traffic, MFU/OPEX и business A/B. Это отдельный technical report, не независимая реплика раннего OneRec.

**Ограничения и критическая интерпретация.** Есть reward hacking и частные данные; OPEX авторов зависит от GPU/нагрузки и не переносится на ноутбук.

**Применимость.** Аргумент измерять не только Recall, но MFU, стоимость и fresh serving.

**Evidence:** `production_reported`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2506.13695v1).

### 3. OneRec-V2 Technical Report

[Первичный источник](https://arxiv.org/abs/2508.20900) · arXiv:2508.20900 · Thu, 28 Aug 2025 · DOI: 10.48550/arXiv.2508.20900

Авторы: Zhou, Guorui; Hu, Hengrui; Cheng, Hongtao; Wang, Huanjie; Deng, Jiaxin; Zhang, Jinghao; Cai, Kuo; Ren, Lejian; Ren, Lu; Yu, Liao; Zheng, Pengfei; Luo, Qiang; Wang, Qianqian; Hu, Qigen; Huang, Rui; Tang, Ruiming; Wang, Shiyao; Yang, Shujie; Wu, Tao; Li, Wuchao; Luo, Xinchen; Wang, Xingmei; Su, Yi; Wu, Yunfan; Cheng, Zexuan; Liu, Zhanyu; Zhang, Zixing; Zhang, Bin; Wang, Boxuan; Ma, Chaoyi; Song, Chengru; Wang, Chenhui; Chu, Chenglong; Wang, Di; Meng, Dongxue; Zang, Dunju; Yang, Fan; Zhang, Fangyu; Jiang, Feng; Zhang, Fuxing; Wang, Gang; Zhang, Guowang; Li, Han; Bao, Honghui; Cao, Hongyang; Huang, Jiaming; Chen, Jiapeng; Liu, Jiaqiang; Jia, Jinghui; Gai, Kun; Hu, Lantao; Zeng, Liang; Wang, Qiang; Zhou, Qidong; Zhang, Rongzhou; Wang, Shengzhe; He, Shihui; Yang, Shuang; Mao, Siyang; Huang, Sui; He, Tiantian; Gao, Tingting; Yuan, Wei; Liang, Xiao; Xu, Xiaoxiao; Liu, Xugang; Wang, Yan; Zhou, Yang; Wang, Yi; Liu, Yiwu; Song, Yue; Zhang, Yufei; Zhao, Yunfeng; Ling, Zhixin; Li, Ziming.

Организация: Kuaishou.

**Метод.** Lazy decoder: общий KV контекста, GQA и SID; duration-aware feedback shaping и GBPO.

**Данные и оценка.** Закрытые логи; абляции архитектуры и online A/B на Kuaishou/Lite.

**Ограничения и критическая интерпретация.** Real-feedback RL невозможно восстановить по Amazon reviews; перенос только decoder архитектуры не равен полному OneRec-V2.

**Применимость.** Отклонён как основной эксперимент из-за отсутствия нужной обратной связи.

**Evidence:** `online_ab_reported`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2508.20900v1).

### 4. OneTrans: Unified Feature Interaction and Sequence Modeling with One Transformer in Industrial Recommender

[Первичный источник](https://arxiv.org/abs/2510.26104) · arXiv:2510.26104 · Thu, 30 Oct 2025 · DOI: 10.48550/arXiv.2510.26104

Авторы: Zhang, Zhaoqi; Pei, Haolei; Guo, Jun; Wang, Tianyu; Feng, Yufei; Sun, Hui; Liu, Shaowei; Sun, Aixin.

Организация: ByteDance.

**Метод.** Единый tokenizer для sequence и non-sequence features; shared sequential/token-specific non-sequential параметры, causal attention и KV reuse.

**Данные и оценка.** Производственные ranking logs с chronological split и feature snapshot на impression time; CTR/CVR AUC/UAUC, online GMV.

**Ограничения и критическая интерпретация.** Данные и промышленная feature schema закрыты; offline negatives из reviews не равны logged impressions. Нельзя обещать +5.68% GMV своего сервиса.

**Применимость.** Основной кандидат: ключевые архитектурные блоки описаны без обязательного feedback RL; уменьшенную адаптацию маркировать явно.

**Evidence:** `online_ab_reported`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2510.26104).

### 5. Sparse Meets Dense: Unified Generative Recommendations with Cascaded Sparse-Dense Representations

[Первичный источник](https://arxiv.org/abs/2503.02453) · arXiv:2503.02453 · Tue, 4 Mar 2025 · DOI: 10.48550/arXiv.2503.02453

Авторы: Yang, Yuhao; Ji, Zhi; Li, Zhaopeng; Li, Yi; Mo, Zhonglin; Ding, Yue; Chen, Kai; Zhang, Zijian; Li, Jie; Li, Shuanglong; Liu, Lin.

Организация: Baidu.

**Метод.** COBRA каскадирует sparse SID и dense vector; BeamFusion объединяет beam и nearest-neighbor scores.

**Данные и оценка.** Amazon Beauty/Sports/Toys и Baidu logs; online 10% трафика в январе 2025, conversion/ARPU.

**Ограничения и критическая интерпретация.** Сложность tokenizer+generator+ANN; production logs закрыты, ANN нужен отдельный recall/latency контроль.

**Применимость.** Возможная полноценная альтернатива OneTrans для retrieval; требует реализации BeamFusion, а не смены названия TT.

**Evidence:** `online_ab_reported`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2503.02453).

### 6. Generative Recommendation with Semantic IDs: A Practitioner's Handbook

[Первичный источник](https://arxiv.org/abs/2507.22224) · arXiv:2507.22224 · Tue, 29 Jul 2025 · DOI: 10.48550/arXiv.2507.22224

Авторы: Ju, Clark Mingxuan; Collins, Liam; Neves, Leonardo; Kumar, Bhuvesh; Wang, Louis Yufeng; Zhao, Tong; Shah, Neil.

Организация: Snap Inc..

**Метод.** GRID разделяет tokenizer/generator и систематически сравнивает quantizers, архитектуру, augmentation и decoding.

**Данные и оценка.** Amazon Beauty/Sports/Toys, 5-core leave-last-out; Recall/NDCG. RK-Means и дополнительные user tokens не дают универсально ожидаемого эффекта.

**Ограничения и критическая интерпретация.** Исследование абляций на небольших benchmarks; не заявлено промышленное внедрение GRID.

**Применимость.** Основа дизайна контролируемых абляций; открытый framework <https://github.com/snap-research/GRID>.

**Evidence:** `offline_only`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2507.22224v1).

### 7. Understanding Generative Recommendation with Semantic IDs from a Model-scaling View

[Первичный источник](https://arxiv.org/abs/2509.25522) · arXiv:2509.25522 · Mon, 29 Sep 2025 · DOI: 10.48550/arXiv.2509.25522

Авторы: Liu, Jingzhe; Collins, Liam; Tang, Jiliang; Zhao, Tong; Shah, Neil; Ju, Clark Mingxuan.

Организация: не фиксируется без отдельной проверки affiliations.

**Метод.** Изолированно масштабирует encoder/tokenizer/recommender SID-пайплайна и сравнивает LLM-as-RS.

**Данные и оценка.** Amazon Beauty/Sports/Toys, Recall/NDCG; модельный диапазон 44M–14B.

**Ограничения и критическая интерпретация.** Авторы прямо не заявляют универсального превосходства: SID экономнее; масштабирование на этих данных не доказывает индустриальные scaling laws.

**Применимость.** Проверять learning curve и бюджет вместо предположения «больше модель — лучше».

**Evidence:** `offline_only`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2509.25522v1).

### 8. What Makes a Good Semantic ID for Generative Recommendation? A Reproducibility Study

[Первичный источник](https://arxiv.org/abs/2609.24430) · arXiv:2609.24430 · Mon, 21 Sep 2026 · DOI: 10.48550/arXiv.2609.24430

Авторы: Chen, Yufei; Fu, Junchen; Zhao, Jujia; Zhao, Yukun; Ren, Zhaochun.

Организация: не фиксируется без отдельной проверки affiliations.

**Метод.** Контролируемое сравнение SID construction, code length, codebook balance и semantic neighbourhood.

**Данные и оценка.** Amazon Video Games, MicroLens, Yelp упомянуты в experimental section; cross-dataset diagnostics.

**Ограничения и критическая интерпретация.** Нет единственного лучшего tokenizer; равномерность codebook сама по себе не доказывает качество.

**Применимость.** Прямо релевантна Video_Games: мерить collisions/utilization вместе с Recall; <https://github.com/layingfish/SID-Repro>.

**Evidence:** `offline_only`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2609.24430v1).

### 9. PinRec: Unified Generative Retrieval for Pinterest Recommender Systems

[Первичный источник](https://arxiv.org/abs/2504.10507) · arXiv:2504.10507 · Wed, 9 Apr 2025 · DOI: 10.48550/arXiv.2504.10507

Авторы: Botta, Edoardo; Yang, Jaewon; Hsu, Yi-Ping; Bhasin, Laksh; Chen, Yilin; Agarwal, Prabhat; Badrinath, Anirudhan; Xu, Jiajing; Rosenberg, Charles.

Организация: Pinterest.

**Метод.** PinRec: последовательная генерация item embeddings, multi-token и outcome conditioning; поздние версии добавляют unified surfaces pretraining/finetuning.

**Данные и оценка.** Pinterest proprietary logs; retrieval accuracy/diversity, онлайн outcome budgets. Заголовок и авторский состав менялись между v1 и latest.

**Ограничения и критическая интерпретация.** Нельзя смешивать результаты разных версий; conditioning на истинном outcome offline требует осторожной интерпретации.

**Применимость.** Полезны controllable objectives и одинаковый output-budget при сравнении MT; public production reproduction не подтверждена.

**Evidence:** `online_ab_reported`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2504.10507v1).

### 10. PinFM: Foundation Model for User Activity Sequences at a Billion-scale Visual Discovery Platform

[Первичный источник](https://arxiv.org/abs/2507.12704) · arXiv:2507.12704 · Thu, 17 Jul 2025 · DOI: 10.48550/arXiv.2507.12704

Авторы: Chen, Xiangyi; Rajesh, Kousik; Lawhon, Matthew; Wang, Zelun; Li, Hanyu; Li, Haomiao; Joshi, Saurabh Vishwas; Eksombatchai, Pong; Yang, Jaewon; Hsu, Yi-Ping; Xu, Jiajing; Rosenberg, Charles.

Организация: Pinterest.

**Метод.** PinFM pretrain+finetune для user histories; DCAT и совместная обработка candidate/context.

**Данные и оценка.** Два года history, три недели HF/I2I finetuning; 20B+ параметры, internal ranking и A/B; quantization study.

**Ограничения и критическая интерпретация.** Закрытые данные, очень большой compute; pretraining модель не является standalone generative retrieval.

**Применимость.** Разнести offline precompute и request work; измерять quantization tradeoff, new-item качество.

**Evidence:** `production_reported`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2507.12704v1).

### 11. MTGR: Industrial-Scale Generative Recommendation Framework in Meituan

[Первичный источник](https://arxiv.org/abs/2505.18654) · arXiv:2505.18654 · Sat, 24 May 2025 · DOI: 10.48550/arXiv.2505.18654

Авторы: Han, Ruidong; Yin, Bin; Chen, Shangyu; Jiang, He; Jiang, Fei; Li, Xiang; Ma, Chi; Huang, Mincong; Li, Xiaoguang; Jing, Chunzhen; Han, Yueming; Zhou, Menglei; Yu, Lei; Liu, Chuan; Lin, Wei.

Организация: Meituan.

**Метод.** MTGR сохраняет cross features в HSTU-based модели; user compression, GLN, dynamic masking.

**Данные и оценка.** 10-дневные offline logs и >6 месяцев для online сравнения с давно обученным DLRM.

**Ограничения и критическая интерпретация.** Обычные public ID datasets лишены богатых cross features; поэтому удаление features исказит смысл результатов.

**Применимость.** Обосновывает сохранение side features и строгую защиту leakage в sequence ranking.

**Evidence:** `production_reported`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2505.18654v1).

### 12. EGA-V2: An End-to-end Generative Framework for Industrial Advertising

[Первичный источник](https://arxiv.org/abs/2505.17549) · arXiv:2505.17549 · Fri, 23 May 2025 · DOI: 10.48550/arXiv.2505.17549

Авторы: Zheng, Zuowu; Wang, Ze; Yang, Fan; Fan, Jiangke; Zhang, Teng; Wang, Yongkang; Wang, Xingxing.

Организация: не фиксируется без отдельной проверки affiliations.

**Метод.** EGA-V2 объединяет POI/creative generation, allocation/payment, hierarchical tokenization и preference reward.

**Данные и оценка.** LBS advertising logs, 200M requests, 2M users; v1 full text содержит online 2% трафика 2–8 апреля 2025.

**Ограничения и критическая интерпретация.** Abstract фокусируется на offline/potential, однако full text сообщает A/B. Закрытые auction/creative labels не воспроизводимы на Amazon.

**Применимость.** Пример того, почему единый RecSys не заменяет auction constraints; не выбирать как основной ecommerce retrieval.

**Evidence:** `online_ab_reported`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2505.17549v1).

### 13. TBGRecall: A Generative Retrieval Model for E-commerce Recommendation Scenarios

[Первичный источник](https://arxiv.org/abs/2508.11977) · arXiv:2508.11977 · Sat, 16 Aug 2025 · DOI: 10.48550/arXiv.2508.11977

Авторы: Liang, Zida; Wu, Changfa; Huang, Dunxian; Sun, Weiqiang; Wang, Ziyang; Yan, Yuliang; Wu, Jian; Jiang, Yuning; Zheng, Bo; Chen, Ke; Zhou, Silu; Zhang, Yu.

Организация: Taobao.

**Метод.** TBGRecall: Next Session Prediction, session mask, HSTU и контрастивные цели; partial incremental training и nearline ANN.

**Данные и оценка.** RecFlow и Taobao; 7-дневный A/B на 5% homepage traffic; nearline cached top-k.

**Ограничения и критическая интерпретация.** Sessions/impressions/pay labels нужны для исходной задачи; timestamps reviews не дают ту же семантику сессии.

**Применимость.** Сильная альтернатива без feedback RL, особенно с RecFlow; сохранять NSP и incremental/nearline design.

**Evidence:** `online_ab_reported`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2508.11977).

### 14. Towards Large-scale Generative Ranking

[Первичный источник](https://arxiv.org/abs/2505.04180) · arXiv:2505.04180 · Wed, 7 May 2025 · DOI: 10.48550/arXiv.2505.04180

Авторы: Huang, Yanhua; Chen, Yuqi; Cao, Xiong; Yang, Rui; Qi, Mingliang; Zhu, Yinghao; Han, Qingchang; Liu, Yaowei; Liu, Zhaoyu; Yao, Xuefeng; Jia, Yuting; Ma, Leilei; Zhang, Yinqi; Zhu, Taoyu; Zhang, Liujie; Chen, Lei; Chen, Weihang; Zhu, Min; Xu, Ruiwen; Zhang, Lei.

Организация: Xiaohongshu.

**Метод.** GenRank/RankGPT action-oriented packing: item служит контекстом действия; position/time bias сокращают sequence overhead.

**Данные и оценка.** 15 дней exposure logs для offline; online обучают по >3 месяцам, A/B длится 15 дней.

**Ограничения и критическая интерпретация.** v1 текст использует RankGPT, current abstract GenRank: фиксировать версию. Impression/action labels закрыты.

**Применимость.** Показывает, что прирост может идти от архитектуры, а не generative training objective.

**Evidence:** `online_ab_reported`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2505.04180v1).

### 15. MiniOneRec: An Open-Source Framework for Scaling Generative Recommendation

[Первичный источник](https://arxiv.org/abs/2510.24431) · arXiv:2510.24431 · Tue, 28 Oct 2025 · DOI: 10.48550/arXiv.2510.24431

Авторы: Kong, Xiaoyu; Sheng, Leheng; Tan, Junfei; Chen, Yuxin; Wu, Jiancan; Zhang, An; Wang, Xiang; He, Xiangnan.

Организация: USTC; NUS.

**Метод.** MiniOneRec: RQ-VAE SID, full-process alignment, Qwen SFT и constrained RL с hybrid rewards.

**Данные и оценка.** Amazon Office/Industrial, HR/NDCG и transfer/ablation; публичный end-to-end pipeline.

**Ограничения и критическая интерпретация.** Открытая исследовательская система не равна production OneRec. 0.5B–7B training требует значимого compute.

**Применимость.** Резерв для воспроизводимого SID эксперимента; <https://github.com/AkaliKong/MiniOneRec>.

**Evidence:** `offline_only`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2510.24431v1).

### 16. RankMixer: Scaling Up Ranking Models in Industrial Recommenders

[Первичный источник](https://arxiv.org/abs/2507.15551) · arXiv:2507.15551 · Mon, 21 Jul 2025 · DOI: 10.48550/arXiv.2507.15551

Авторы: Zhu, Jie; Fan, Zhifang; Zhu, Xiaoxie; Jiang, Yuchen; Wang, Hangyu; Han, Xintian; Ding, Haoran; Wang, Xinmin; Zhao, Wenlin; Gong, Zhen; Yang, Huizhi; Chai, Zheng; Chen, Zhe; Zheng, Yuchao; Chen, Qiwei; Zhang, Feng; Zhou, Xun; Xu, Peng; Yang, Xiao; Wu, Di; Liu, Zuotao.

Организация: ByteDance.

**Метод.** RankMixer использует multi-head token mixing и per-token FFN; sparse-MoE расширение необязательно для dense варианта.

**Данные и оценка.** Douyin production logs с >300 features; online A/B и full-traffic serving dense 1B.

**Ограничения и критическая интерпретация.** Не generative retrieval; trillion-scale quality и MFU нельзя воспроизвести на Amazon/CPU.

**Применимость.** Альтернатива промышленного ranker без RL; implement mixing+per-token FFN, не обычный MLP.

**Evidence:** `production_reported`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2507.15551).

### 17. Flow Matching for Collaborative Filtering

[Первичный источник](https://arxiv.org/abs/2502.07303) · arXiv:2502.07303 · Tue, 11 Feb 2025 · DOI: 10.48550/arXiv.2502.07303

Авторы: Liu, Chengkai; Zhang, Yangtian; Wang, Jianling; Ying, Rex; Caverlee, James.

Организация: не фиксируется без отдельной проверки affiliations.

**Метод.** FlowCF сочетает behavior-guided prior с дискретным flow matching для implicit feedback.

**Данные и оценка.** ML-1M/20M и Amazon Beauty, 8:1:1; all-ranking Recall/NDCG@10,20; две sampling итерации.

**Ограничения и критическая интерпретация.** Иной split и rating binarization, чем текущий leave-last-out; публичное исследование без deployment evidence.

**Применимость.** Честный современный академический baseline; <https://github.com/chengkai-liu/FlowCF>.

**Evidence:** `offline_only`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2502.07303v1).

### 18. Unlocking Scaling Law in Industrial Recommendation Systems with a Three-step Paradigm based Large User Model

[Первичный источник](https://arxiv.org/abs/2502.08309) · arXiv:2502.08309 · Wed, 12 Feb 2025 · DOI: 10.48550/arXiv.2502.08309

Авторы: Yan, Bencheng; Liu, Shilei; Zeng, Zhiyuan; Wang, Zihao; Zhang, Yizhen; Yuan, Yujin; Liu, Langming; Liu, Jiaqi; Wang, Di; Su, Wenbo; Pengjie, Wang; Xu, Jian; Zheng, Bo.

Организация: не фиксируется без отдельной проверки affiliations.

**Метод.** LUM разделяет generative modeling и downstream discriminative integration по трёхстадийному подходу.

**Данные и оценка.** Public и industrial datasets, масштаб до 7B; abstract/full text сообщают deployment/A/B.

**Ограничения и критическая интерпретация.** Generative objective не обеспечивает калибровку CTR автоматически; точные частные features невоспроизводимы.

**Применимость.** Поддерживает модульную интеграцию новой модели, сохраняя нужные бизнес-фичи.

**Evidence:** `online_ab_reported`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2502.08309v1).

### 19. Generating Long Semantic IDs in Parallel for Recommendation

[Первичный источник](https://arxiv.org/abs/2506.05781) · arXiv:2506.05781 · Fri, 6 Jun 2025 · DOI: 10.48550/arXiv.2506.05781

Авторы: Hou, Yupeng; Li, Jiacheng; Shin, Ashley; Jeon, Jinsung; Santhanam, Abhishek; Shao, Wei; Hassani, Kaveh; Yao, Ning; McAuley, Julian.

Организация: Meta AI; UCSD.

**Метод.** RPG генерирует длинные неупорядоченные SID параллельно и декодирует через graph propagation.

**Данные и оценка.** Amazon Beauty/Sports/Toys/CDs, leave-last-out, ranking и efficiency/cold-start ablations.

**Ограничения и критическая интерпретация.** Членство авторов в Meta не доказывает production deployment; графовая структура и кодировка нужны для fidelity.

**Применимость.** Сильный открытый метод без обязательного RL: <https://github.com/facebookresearch/RPG_KDD2025>.

**Evidence:** `offline_only`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2506.05781v1).

### 20. Semantic IDs for Joint Generative Search and Recommendation

[Первичный источник](https://arxiv.org/abs/2508.10478) · arXiv:2508.10478 · Thu, 14 Aug 2025 · DOI: 10.48550/arXiv.2508.10478

Авторы: Penha, Gustavo; D'Amico, Edoardo; De Nadai, Marco; Palumbo, Enrico; Tamborrino, Alexandre; Vardasbi, Ali; Lefarov, Max; Lin, Shawn; Heath, Timothy; Fabbri, Francesco; Bouchard, Hugues.

Организация: Spotify.

**Метод.** Jointly-trained search/recommendation embeddings дискретизируются в общие SID через residual quantization.

**Данные и оценка.** MovieLens25M-derived corpus; 1.24M interactions; search queries генерируются Gemini, не реальные search logs.

**Ограничения и критическая интерпретация.** Равномерные синтетические queries создают другой popularity distribution; не считать их доказательством Spotify production uplift.

**Применимость.** Проверять semantic encoder под целевую задачу; RQ-KMeans может обойти RQ-VAE.

**Evidence:** `offline_only`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2508.10478v1).

### 21. OneRec-Think: In-Text Reasoning for Generative Recommendation

[Первичный источник](https://arxiv.org/abs/2510.11639) · arXiv:2510.11639 · Mon, 13 Oct 2025 · DOI: 10.48550/arXiv.2510.11639

Авторы: Liu, Zhanyu; Wang, Shiyao; Wang, Xingmei; Zhang, Rongzhou; Deng, Jiaxin; Bao, Honghui; Zhang, Jinghao; Li, Wuchao; Zheng, Pengfei; Wu, Xiangyu; Hu, Yifei; Hu, Qigen; Luo, Xinchen; Ren, Lejian; Zhang, Zixing; Wang, Qianqian; Cai, Kuo; Wu, Yunfan; Cheng, Hongtao; Cheng, Zexuan; Ren, Lu; Wang, Huanjie; Su, Yi; Tang, Ruiming; Gai, Kun; Zhou, Guorui.

Организация: Kuaishou.

**Метод.** OneRec-Think: itemic-text alignment, reasoning activation и reinforcement; Think-Ahead для deployment latency.

**Данные и оценка.** Amazon Beauty/Toys/Sports и промышленный short-video A/B.

**Ограничения и критическая интерпретация.** Public implementation намеренно упрощает reasoning из-за качества benchmark histories; она не production Think-Ahead.

**Применимость.** Источник открытых ключевых блоков <https://github.com/wangshy31/OneRec-Think>, но нужен явный fidelity gap.

**Evidence:** `online_ab_reported`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2510.11639v1).

### 22. PLUM: Adapting Pre-trained Language Models for Industrial-scale Generative Recommendations

[Первичный источник](https://arxiv.org/abs/2510.07784) · arXiv:2510.07784 · Thu, 9 Oct 2025 · DOI: 10.48550/arXiv.2510.07784

Авторы: He, Ruining; Heldt, Lukasz; Hong, Lichan; Keshavan, Raghunandan; Mao, Shifan; Mehta, Nikhil; Su, Zhengyang; Tsai, Alicia; Wang, Yueqi; Wang, Shao-Chuan; Yi, Xinyang; Baugher, Lexi; Cakici, Baykal; Chi, Ed; Goodrow, Cristos; Han, Ningren; Ma, He; Rosales, Romer; Van Soest, Abby; Tandon, Devansh; Wu, Su-Lin; Yang, Weilong; Zheng, Yilin.

Организация: YouTube.

**Метод.** PLUM: semantic/multimodal tokenization, CPT на domain corpus, task-specific SID retrieval finetuning.

**Данные и оценка.** Internal YouTube next-day recall@10, scaling и online deployment long/short video surfaces.

**Ограничения и критическая интерпретация.** Публичные core ideas без public training data; обычный T5 SID не воспроизводит CPT/multimodal pipeline.

**Применимость.** Промышленный кандидат без обязательного feedback RL, но дороже и сложнее OneTrans.

**Evidence:** `production_reported`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2510.07784v1).

### 23. DiscRec: Disentangled Semantic-Collaborative Modeling for Generative Recommendation

[Первичный источник](https://arxiv.org/abs/2506.15576) · arXiv:2506.15576 · Wed, 18 Jun 2025 · DOI: 10.48550/arXiv.2506.15576

Авторы: Liu, Chang; Bai, Yimeng; Zhao, Xiaoyan; Zhang, Yang; Feng, Fuli; Rong, Wenge.

Организация: не фиксируется без отдельной проверки affiliations.

**Метод.** DiscRec отделяет semantic/collaborative ветви и объединяет gated fusion; item-level position embeddings.

**Данные и оценка.** Четыре real-world datasets; ranking comparisons и branch/position ablations.

**Ограничения и критическая интерпретация.** В данном чтении имена четырёх datasets не извлечены: не подставлять произвольные Amazon категории; production не показан.

**Применимость.** Абляция смешения контента и поведения; код <https://github.com/Ten-Mao/DiscRec>.

**Evidence:** `offline_only`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2506.15576v1).

### 24. Generative Click-through Rate Prediction with Applications to Search Advertising

[Первичный источник](https://arxiv.org/abs/2507.11246) · arXiv:2507.11246 · Tue, 15 Jul 2025 · DOI: 10.48550/arXiv.2507.11246

Авторы: Kong, Lingwei; Wang, Lu; Peng, Changping; Lin, Zhangang; Law, Ching; Shao, Jingping.

Организация: не фиксируется без отдельной проверки affiliations.

**Метод.** GenCTR: category-conditioned next-item pretrain, затем discriminative CTR finetune.

**Данные и оценка.** GCTR search-ad logs, три дня train/следующий день test; online двухнедельный A/B в октябре 2023.

**Ограничения и критическая интерпретация.** Первая публикация 2025, эксперимент старше; намерение выпустить код/данные не означает состоявшийся release.

**Применимость.** Пример связи sequence pretraining и CTR; не использовать как доказательство нынешнего public reproducibility.

**Evidence:** `online_ab_reported`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2507.11246v1).

### 25. Reinforced Preference Optimization for Recommendation

[Первичный источник](https://arxiv.org/abs/2510.12211) · arXiv:2510.12211 · Tue, 14 Oct 2025 · DOI: 10.48550/arXiv.2510.12211

Авторы: Tan, Junfei; Chen, Yuxin; Zhang, An; Jiang, Junguang; Liu, Bin; Xu, Ziru; Zhu, Han; Xu, Jian; Zheng, Bo; Wang, Xiang.

Организация: не фиксируется без отдельной проверки affiliations.

**Метод.** ReRe применяет RLVR, constrained beam sampling и ranking-aware rewards для hard negatives.

**Данные и оценка.** Amazon Toys/Industrial и Yelp; разные backbone families/scales.

**Ограничения и критическая интерпретация.** Offline verifiable reward не равен causally observed preference; beam costs и invalid/repeated items требуют учёта.

**Применимость.** <https://github.com/sober-clever/ReRe>; пригоден для абляций preference tuning, не standalone production proof.

**Evidence:** `offline_only`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2510.12211v1).

### 26. Scaling Generative Recommendations with Context Parallelism on Hierarchical Sequential Transducers

[Первичный источник](https://arxiv.org/abs/2508.04711) · arXiv:2508.04711 · Wed, 23 Jul 2025 · DOI: 10.48550/arXiv.2508.04711

Авторы: Dong, Yue; Li, Han; Li, Shen; Patel, Nikhil; Liu, Xing; Wang, Xiaodong; Zhuge, Chuanhao.

Организация: не фиксируется без отдельной проверки affiliations.

**Метод.** Jagged context parallelism для HSTU распределяет историю по GPU и снижает activation memory.

**Данные и оценка.** Измеряют поддерживаемую sequence length и scaling factor с DDP; архитектура HSTU исходно 2024.

**Ограничения и критическая интерпретация.** Работа 2025 является системным расширением, не новым standalone алгоритмом; multi-GPU benefit на ноутбуке не проверяется.

**Применимость.** Обосновывает ограничение history/compute и необходимость отдельно мерить padding waste.

**Evidence:** `systems_measurement`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2508.04711v1).

### 27. OpenOneRec Technical Report

[Первичный источник](https://arxiv.org/abs/2512.24762) · arXiv:2512.24762 · Wed, 31 Dec 2025 · DOI: 10.48550/arXiv.2512.24762

Авторы: Zhou, Guorui; Bao, Honghui; Huang, Jiaming; Deng, Jiaxin; Zhang, Jinghao; She, Junda; Cai, Kuo; Ren, Lejian; Ren, Lu; Luo, Qiang; Wang, Qianqian; Hu, Qigen; Zhang, Rongzhou; Tang, Ruiming; Wang, Shiyao; Li, Wuchao; Wu, Xiangyu; Luo, Xinchen; Wang, Xingmei; Hu, Yifei; Wu, Yunfan; Liu, Zhanyu; Zhang, Zhiyang; Zhang, Zixing; Chen, Bo; Wen, Bin; Ma, Chaoyi; Song, Chengru; Chu, Chenglong; Lian, Defu; Yang, Fan; Jiang, Feng; Cheng, Hongtao; Wang, Huanjie; Gai, Kun; Zheng, Pengfei; Wang, Qiang; Huang, Rui; Mao, Siyang; Gao, Tingting; Yuan, Wei; Wang, Yan; Zhou, Yang; Su, Yi; Cheng, Zexuan; Ling, Zhixin; Li, Ziming.

Организация: Kuaishou.

**Метод.** OpenOneRec публикует data/training pipeline и RecIF-Bench; OneRec-Foundation на Qwen с alignment/co-pretrain/SFT/RL.

**Данные и оценка.** 96M interactions, 160k users, восемь задач; transfer на десять Amazon datasets.

**Ограничения и критическая интерпретация.** Pro variant использует частный промышленный corpus; public foundation не идентичен production OneRec-V2.

**Применимость.** Подходит для последующих public reproducibility экспериментов; <https://github.com/Kuaishou-OneRec/OpenOneRec>.

**Evidence:** `offline_only`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2512.24762v1).

### 28. GFlowGR: Fine-tuning Generative Recommendation Frameworks with Generative Flow Networks

[Первичный источник](https://arxiv.org/abs/2506.16114) · arXiv:2506.16114 · Thu, 19 Jun 2025 · DOI: 10.48550/arXiv.2506.16114

Авторы: Wang, Yejing; Zhou, Shengyu; Lu, Jinyu; Liu, Qidong; Li, Xinhang; Zhang, Wenlin; Li, Feng; Wang, Pengjie; Yu, Chuan; Xu, Jian; Zheng, Bo; Zhao, Xiangyu.

Организация: не фиксируется без отдельной проверки affiliations.

**Метод.** GFlowGR использует GFlowNets, adaptive trajectories и collaborative reward для exploration unobserved positives.

**Данные и оценка.** Yelp/Beauty, два GR backbones; HR/NDCG@5,10, seeds42/43/44, sensitivity и ablations.

**Ограничения и критическая интерпретация.** Pseudo-positive/reward model могут усилить ошибки collaborative teacher. В проверенном v1 нет надёжного production evidence.

**Применимость.** Useful design: три seed, reward-weight sensitivity; не переносить online claims из поздних вторичных обзоров.

**Evidence:** `offline_only`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2506.16114v1).

### 29. Towards Generalizable and Efficient Large-Scale Generative Recommenders

[Первичный источник](https://arxiv.org/abs/2605.23312) · arXiv:2605.23312 · Fri, 22 May 2026 · DOI: 10.48550/arXiv.2605.23312

Авторы: Xu, Qiuling; Hsiao, Ko-Jen; Bhattacharya, Moumita.

Организация: не фиксируется без отдельной проверки affiliations.

**Метод.** Масштабирование generative backbone + task-headroom, multi-token prediction, efficient decoder, semantic cold-start tower.

**Данные и оценка.** 2T-token refresh cycles; недельная shadow оценка 1M users, MRR по tasks/cold titles.

**Ограничения и критическая интерпретация.** Основное количественное сравнение — shadow, не randomized business A/B; неназванные Task A/B/C затрудняют воспроизведение.

**Применимость.** Демонстрирует, что cache staleness и freshness важнее одного model-size scaling.

**Evidence:** `production_shadow`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2605.23312v1).

### 30. Cold-Starts in Generative Recommendation: A Reproducibility Study

[Первичный источник](https://arxiv.org/abs/2603.29845) · arXiv:2603.29845 · Tue, 31 Mar 2026 · DOI: 10.48550/arXiv.2603.29845

Авторы: Zhang, Zhen; Zhao, Jujia; Ma, Xinyu; Xin, Xin; de Rijke, Maarten; Ren, Zhaochun.

Организация: не фиксируется без отдельной проверки affiliations.

**Метод.** Разделяет model scale, identifier design и training strategy в user/item cold-start протоколах.

**Данные и оценка.** Amazon Toys, MicroLens, Steam; отдельные warm/user-cold/item-cold tests.

**Ограничения и критическая интерпретация.** Обычный 5-core warm-start test не закрывает cold-start claims; улучшение от metadata надо изолировать.

**Применимость.** Добавить отдельные cold-start cohorts в итоговые ограничения/протокол, не выводить их из overall Recall.

**Evidence:** `offline_only`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2603.29845v1).

### 31. Learning Better Reasoning for Generative Recommendation with Semantic IDs

[Первичный источник](https://arxiv.org/abs/2609.29973) · arXiv:2609.29973 · Thu, 24 Sep 2026 · DOI: 10.48550/arXiv.2609.29973

Авторы: Zhu, Mengdan; Zhao, Yufan; Di, Sophie; Zhao, Yao; Di, Tao; Yan, Yulan; Iyer, Sridhar; Zhao, Liang.

Организация: не фиксируется без отдельной проверки affiliations.

**Метод.** Evo-Rec отбирает reasoning traces по predictive utility, затем применяет ranking-aware RL с constrained catalog decoding.

**Данные и оценка.** Amazon Games/Office/Industrial; Best-of-N и rank-aware comparisons.

**Ограничения и критическая интерпретация.** Выбор trace на ground truth допустим при train, но опасен leakage при eval; более длинное рассуждение не гарантирует лучшего ответа.

**Применимость.** Особенно релевантен Video_Games; отделить deterministic metric truth от LLM commentary.

**Evidence:** `offline_only`. Прочитаны abstract и выбранные method/evaluation passages; [полный текст](https://arxiv.org/html/2609.29973v1).

## Что осталось для итогового audit

Этот research gate не означает завершения второго блока. Нужны собственные training/serving/eval результаты, тесты fidelity, скриншоты живого мониторинга и PDF. Для глубокого литературного разбора следует дополнить карточки точными таблицами/формулами и подтвердить dataset names там, где они явно не извлечены; открытые repository URLs означают наличие кода, а не проверенную совместимость или пройденную репликацию. Полные тексты читались выборочно, все страницы целиком не проверены. До финальной сдачи проверить соответствие числа и глубины карточек ожиданию преподавателя «разобрать несколько десятков статей».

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
