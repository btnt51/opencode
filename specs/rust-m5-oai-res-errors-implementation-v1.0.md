# Реализация M5.03.r.openai-responses.errors v1.0

6-003.openai-responses.errors, группа 70. Только верификация на 897c19c3a0, без записи файлов. При несоответствии сообщить координатору. RE01–02. Сохранить отказ и полный повтор по обеим ревизиям. RE03. Проверить прямой WS partial consumption, назначение 1189. RE04. Сохранить ограничение размеров и защиту ключа. RE05. В /groups/70 только исторический EC01 (provider.error, current:null) и текущий 1189 (stream.cancel), без общих назначений. Опора на принятые группы 72 и 71. Новый запуск Original не требуется. Выводы об исполнении Rust относятся к локальному WS.

## Публичный контракт M5.03.r.openai-responses.errors v1.0

6-003.openai-responses.errors, группа 70. Только верификация существующих проверок на 897c19c3a0 без правок. Публичные тесты из rust/cli/tests/. Все соединения на собственный loopback с синтетическими данными. Координатор запускает из rust/cli cargo test --release --locked --offline --test openai_responses_reasoning_continuation --test openai_responses_text --test openai_chat_errors.

RE01. В openai_responses_reasoning_continuation повторить ec01_websocket_continuation_rejection_requires_explicit_full_retry. Этапы Ready., отказ incremental, явный полный retry, Recovered. Публичная ошибка reason Transport, provider_code previous_response_not_found, status 400, transport websocket, operation read, phase receive, delivery rejected, recovery retry-full. Сообщение с префиксом "previous_response_not_found: " и точным ID из записи. Проверить запросы, фрагменты, историю и usage целиком. Исключить автоматический повтор.

RE02. Повторить current_websocket_continuation_rejection_requires_explicit_full_retry с собственными ожидаемыми данными и таким же префиксом. Профили независимы.

RE03. В openai_responses_text повторить openai_responses_partial_websocket_stream_closes_after_consumer_break. Публичный stream с caller.transport websocket получает один callback {"type":"step-start","index":0}. После ControlFlow::Break(()) результат Ok(()). Подтверждение закрытия соединения вторым участником до terminal без снятия удержания. Три секунды ограничивают ожидание теста.

RE04. Повторить безопасные ошибки, отсутствие синтетического ключа в публичной диагностике, лимиты и восстановление. Повторить openai_chat_errors. Отдельная проверка отражённого секрета в WS не заявляется.

RE05. Достаточны указанные проверки. Новые тесты и записи не нужны. При сбое передать результат координатору без изменения ожиданий.
