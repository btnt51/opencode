# Публичный контракт M5.15.r.stdio.cancel-disconnect v1.0

Псевдоним 6-016.stdio.cancel-disconnect.

**SD01.** Новые файлы только в rust/e2e/tests/mcp-stdio-cancel/. Переиспользовать разрешённый профиль [SL02](rust-m5-mcp-stdio-list-tester-v1.1.md) и [SC01](rust-m5-mcp-stdio-call-tester-v1.0.md). Внешний явный CONFIG, внешние POLICY/PERMISSIONS, канонический Python, существующий пустой каталог INSTRUCTIONS, logical Agent, --max-steps 2 и синтетическая модель. У MCP задать timeout.execution 30000.

Координатор предоставляет те же абсолютные runtime-пути, OPENCODE_TEST_MCP_STDIO_PYTHON и неизменённый OPENCODE_TEST_MCP_STDIO_FIXTURE. Копировать байты без изменений. Проверить SHA-256 44e955dced4ddb04f1d3b833ed87338b56091e9f2c92f20c2a50e3aebdd6a9ad до и после. В server.environment сохранить MCP_CATALOG_MARKER со значением local-catalog и добавить MCP_CANCEL_MODE. Для двух случаев отдельные окружения и журналы.

**SD02.** Режим cooperative. Уникальные Session/item/call ID. Модель вызывает echo_echo с {"message":"STDIO_INTERRUPT"}. Дождаться соответствующего pending в cancel-events.jsonl. Затем отправить

```json
{"id":"interrupt","op":"session.interrupt","sessionID":"SID","awaitSettlement":true}
```

Ответ успешен, result.interrupted равен true. Одно execution.interrupted связано с Session и исходным item, reason user. Для него нет execution.completed, успешного tool.completed и retry. В журнале ровно один соответствующий cancel. У него version "2.0", has_id равен false, matches равен true, request_id совпадает с удержанным вызовом по значению и JSON-типу. Есть stopped того же вызова. Нет watchdog. Сопоставлять ID в рамках одного запуска сервера.

**SD03.** Следующий prompt с новым itemID в той же Session завершается STDIO_NEXT_DONE. Его запрос модели содержит ровно один исходный результат инструмента с прежним модельным call ID и точным компактным content

```json
{"error":{"type":"aborted","message":"Tool execution interrupted"},"content":[]}
```

В плоской публичной истории тот же ошибочный результат, без успешного echo и дубликатов, новый item завершён успешно. Повторное использование процесса не требуется.

В SD02–SD03 для отменённой записи истории обязательны привязка исходного вызова, status aborted, error.type aborted и точное нормализованное содержимое, совпадающее с результатом в следующей посылке модели. Отдельных требований к isError, output и точному error.code нет. Отсутствие поля isError не делает отменённую запись успешной.

В SD03 дождаться execution.completed с sessionID и новым itemID. В истории найти сообщение user с тем же новым itemID и отправленным текстом, затем следующее сообщение assistant с точным content STDIO_NEXT_DONE. У lastExecution проверить новый itemID, status completed и reason null. Дополнительного поля itemID у сообщения assistant не требуется. В проверяемом интервале нет других prompt.

**SD04.** В свежем профиле режим hold. Модель вызывает echo с уникальным call ID и {"message":"STDIO_HOLD"}. После соответствующего pending отправить Agent close. Сервер получает EOF и его процесс прекращает работу без разблокировки или убийства тестировщиком. Маркер term не обязателен. Сигналы могут приходиться на оболочку процесса. Аварийный watchdog через 30 с недопустим.

В JSONL до EOF одно execution.interrupted с reason shutdown для активного item, без успешного завершения. Допустим tool.aborted. Ответ close с тем же ID, ok равным true, result равным null. Код выхода 0 и очистка за 10 с с отправки close.

**SD05.** Проверить исчезновение настоящего bridge-профиля до своей уборки. Координатор независимо подтверждает завершение процессов и сбор детей. Состояние Z означает прекращение работы. Не приписывать продукту сбор сирот наблюдателем. Принудительная уборка допустима только после фиксации провала. Из продуктового rust/e2e выполнить

```sh
python3 -m unittest discover -s tests/mcp-stdio-cancel -p 'test_*.py' -v
```
