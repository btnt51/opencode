# Учёт токенов OpenAI Responses на Linux ARM64

Группа 74 включает две ячейки. В M0.33.r04 нет выбранных исторических наблюдений. В таблице приведены позиции в passingTitles ранее принятой проверки на ec718a9f. Сверены 26 файлов с 0cb1d0f04e, включая две записи из packages/ai/test/fixtures/recordings/openai-responses-cache. Использованы закреплённые тесты, исходники и записанные ответы. Дополнительный запуск Original не требуется. Локальный повтор проверяет преобразование счётчиков. Обращений к облачному кешу нет.

| Позиция | Проверка | Ячейки |
| --- | --- | --- |
| 1212 | OpenAI Responses route > maps OpenAI provider options to Responses options | cache |
| 1221 | OpenAI Responses route > maps the request prompt cache key | cache |
| 1222 | OpenAI Responses route > omits the prompt cache key when caching is disabled | cache |
| 1272 | OpenAI Responses route > assembles streamed function call input | cache, usage |
| 1288 | OpenAI Responses route > decodes web_search_call as provider-executed tool-call + tool-result | usage |
| 1289 | OpenAI Responses route > decodes computer_call as provider-executed tool-call + tool-result | usage |
| 1294 | OpenAI Responses route > decodes code_interpreter_call as provider-executed events with code input | usage |
| 1586 | LLMResponse reducer > assembles interleaved reasoning and text with end metadata | usage |
| 1591 | LLMResponse reducer > uses terminal usage when present and keeps prior usage when finish omits it | usage |

Проверены настройки Responses и отключение prompt_cache_key. В записи GPT-6.2-sol из 4764 входных токенов 4761 записан, затем 4761 прочитан, оба раза вне кеша 3. Во втором запросе GPT-4.1-mini из 4765 прочитано 4608, осталось 157. Полные исходные данные сохранены, включая TTL и явные нули.

Прошли 75 целевых проверок, 222 теста Rust при 10 пропущенных, 40 публичных сценариев и 35 корневых задач из кеша. Первый прогон выявил отсутствие reasoningEffort low и лишнее temperature null при подготовке GPT-6.2-sol в тесте. После исправления все четыре тела совпали с записями целиком. Ревью OU01–05 прошло без замечаний. Проверки fmt, check, clippy с запретом предупреждений и сборка release прошли. Дерево bridge-host совпало с предыдущей проверкой.
