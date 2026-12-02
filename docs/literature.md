# Обзор современной RecSys: 2025–2026

Research gate завершён: **31 уникальная статья** с первой публикацией не ранее 2025 года. Проверены первичные arXiv metadata/abstract и выбранные фрагменты method/evaluation каждого источника. Это содержательный обзор выбранных разделов, **не полный постраничный разбор всех статей и не воспроизведение экспериментов**. Все метрики ниже — сообщения авторов. Дата доступа: 2026-11-26.

Даты берутся из `[v1]` на arXiv, а не из conference year или latest revision. Используются текущие metadata заголовков/авторов; изменения версии у PinRec/GenRank отмечены. Семейство OneRec включает самостоятельные technical reports, но не считается несколькими независимыми подтверждениями одного эффекта. Метаданные и аналитические поля доступны в соседнем JSON.

Распределение корпуса по году первой публикации:

{{PAPERS_BY_YEAR}}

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
