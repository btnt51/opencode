# Публичная проверка финального corpus

Версия CST 1.0, истории 3-036–041, по своим зависимостям. Сначала план. Использовать существующие публичные suites. Новые тесты не требуются при наличии подходящих проверок.

- CST01. В specs/rust-m2-corpus.json проверить охват 3-001–035, уникальность привязок story/case, версии, входы, ожидаемые результаты и ссылки на существующие evidence с SHA-256. Смысл формулировок сверяет reviewer.
- CST02. Для финальной проверки должен быть один revision, SHA-256 binary и версия host. Ранее принятые evidence сохраняют исходную версию.
- CST03. Проверить реальные переходы prompt→tool→answer→reopen, call ID/result, normalized/raw usage и исключение stored usage из следующего provider request, единственный terminal, cleanup и повторное использование. Использовать существующие inventory/reference-map, selected-plugin request transform, durable-usage, safe-tool-cancel, retained M2 agent/HTTP/accounting, bridge/retry/lifecycle cases.
- CST04. Catalog plan до live-исполнения содержит источник, время и минимально дорогую подходящую платную text/tool модель, выбранную по правилам M2C.
- CST05. Проверяются отдельно stream (один запрос), echo/continuation (два) и отмена после видимой delta (один). Отчёт фиксирует сохранённую историю и подтверждённое завершение локальных ресурсов. Общий предел четыре inference requests, остановка при первой неуспешной фазе, без дополнительного диагностического запроса или fallback. Live выполняет координатор существующим harness; tester не получает credentials.
- CST06. Для принятия требуется полное успешное выполнение обязательных проверок и независимое review на итоговой версии. Отчёт включает фактические counts/results/durations, сохранённый scope ранее полученного evidence и объективные blockers.

Из rust/ существующие операции: PYTHONPATH=e2e python3 -m unittest test_m2a_agent test_m2b_http test_m2c_live; python3 -m unittest discover -s e2e/tests/m2-durable-usage; аналогично для m2-request-transform и m2-safe-tool-cancel. Конечный перечень и привязки задаёт manifest. Ограничение для tester: только публичный контракт, manifest/evidence и тестовые каталоги. Не читать production.
