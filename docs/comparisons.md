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
