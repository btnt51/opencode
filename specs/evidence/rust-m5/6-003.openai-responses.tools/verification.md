# Вызовы и результаты инструментов OpenAI Responses на Linux ARM64

Группа 73 включает две ячейки. В M0.33.r03 для них нет выбранного наблюдения. В таблице приведены позиции в passingTitles ранее принятой проверки на ec718a9f. Сверены 26 файлов с 0cb1d0f04e, включая запись GPT-5.5 из packages/ai/test/fixtures/recordings/openai-responses. Новый запуск Original не требуется. Запись используется для локальной проверки двух запросов по HTTP. У событий инструментов с признаком providerExecuted предмет проверки ограничен преобразованием данных. Внешние инструменты не запускаются.

| Позиция | Проверка | Ячейки |
| --- | --- | --- |
| 1174 | OpenAI Responses route > continues a streamed tool call with only the new tool output | tools.result |
| 1175 | OpenAI Responses route > continues a tool call from authoritative completed response output | tools.result |
| 1200 | OpenAI Responses route > keeps primitive tool errors as plain text | tools.result |
| 1201 | OpenAI Responses route > keeps non-JSON tool errors as plain text | tools.result |
| 1272 | OpenAI Responses route > assembles streamed function call input | tools.call |
| 1288 | OpenAI Responses route > decodes web_search_call as provider-executed tool-call + tool-result | tools.call |
| 1289 | OpenAI Responses route > decodes computer_call as provider-executed tool-call + tool-result | tools.call |
| 1294 | OpenAI Responses route > decodes code_interpreter_call as provider-executed events with code input | tools.call |
| 1593 | LLMResponse reducer > assembles tool-call content only after the completed tool call event | tools.call |
| 1648 | ToolStream > keeps accumulated identity when later deltas contain empty strings | tools.call |

В двух запросах HTTP по записи GPT-5.5 проверены полные тела, фактическое продолжение с результатом get_weather, сохранение непрозрачного блока и итоговый текст Paris is sunny. Подтверждена отправка по ws одного function_call_output с previous_response_id. При изменении истории подготовлен полный запрос.

Прошли 69 целевых проверок, 216 тестов Rust при 10 пропущенных, 40 публичных сценариев и 35 корневых задач из кеша. В первом прогоне ожидаемый input ошибочно повторял function_call. После исправления эталона фактическое сообщение WS сверено независимо от prepare_continuation. Ревью RK01–05 прошло без замечаний. Проверки fmt, check, clippy с запретом предупреждений и сборка release прошли. Дерево bridge-host совпало с предыдущей проверкой. Для продолжения по WebSocket вызывающий передаёт предыдущий запрос и события явно. Защищённое соединение wss и повторное подключение не проверены.
