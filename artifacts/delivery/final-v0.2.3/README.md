# Блок 2: пакет для проверки

Пакет прошёл финальную сборку; публикация sibling компонентов отдельно не выполнена.

Внутри: два PDF, отдельные архивы исходников Auditor/runtime/observability, точный `experiment-auditor-source.tar.gz`, указанный в PDF, архив фактических evidence, frozen wheel версии из release manifest и SHA manifests. Веса LLM/RecSys, VM image/state, private keys, .venv и .git не включены. Модели скачиваются отдельно по models-manifest.json с проверкой SHA; VM ключи генерируются заново. Секреты и постоянные настройки хоста архивы не устанавливают.

RecSys код находится в [исходном репозитории](https://github.com/SlavikJunior/recsys-ecommerce). Auditor/runtime/observability пока локальные: эта ссылка не выдаётся за факт их публикации. Исходное задание Part1 не требует их отдельной публикации; локальные source archives приложены для проверки. Никакого push этой стадией не выполнялось.

Распаковывайте исходники/evidence в один корневой каталог, сохраняя имена agentic-recsys, block2-runtime, block2-observability, recsys-ecommerce. Прочитайте README.md и docs/spec.md внутри Auditor и runtime runbook. Никакие внешние скрипты автоматически не исполняются при распаковке. Зависимости фиксирует uv.lock, точную выполненную версию/схему/source fingerprint показывает runtime release manifest. Инструкции VM provisioning должны быть исполнены до restricted runtime mode, затем negative isolation tests повторяются в госте.

Ключевые ограничения: выбранные test1000users при полном каталоге26322items; OneTrans уступил hybrid по NDCG@10; offline цифры не доказывают online GMV/CTR. Исходные v1 LLM negative evals сохраняются, v2 regression на тех же кейсах не является unseen generalization. Полный status каждого требования определяется независимым evidence index, а не наличием архива.

SHA256 каждого вложения находится в delivery-manifest.json и SHA256SUMS; PDF hashes дополнительно подтверждены pdf-build-manifest.json. До загрузки в ЦОР откройте оба PDF и проверьте, что это актуальная final сборка, а не draft. Загрузка/защита остаются действиями пользователя.
