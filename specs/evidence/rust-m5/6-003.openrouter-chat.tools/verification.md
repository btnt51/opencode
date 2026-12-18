# M5.03.r.openrouter-chat.tools на Linux ARM64

В [группе 78](../6-003/attempt-06.json) десять привязок к семи общим сценариям Chat и двум проверкам сборки событий. Случай с картинкой после инструмента относится к обеим ячейкам. Сверены 13 файлов ревизий 0cb1d0f04e и ec718a9f.

[Запись с вызовом инструмента](openrouter-reasoning-tool-loop.json) соответствует passingTitles 952 в [журнале](../../rust-m0r3-epic-mandatory/protocol-original3.json). В packages/ai/test/provider/openai-chat-reasoning.recorded.test.ts выбран OpenRouter.configure. В packages/ai/test/recorded-scenarios.ts weatherToolLoopRequest задаёт cache none. В этом профиле не ожидаются автоматические метки кеша Claude. Явное temperature false в вызове goldenWeatherToolLoopRequest означает отсутствие поля в запросе. Повторный запуск Original не требуется.

Первый ответ содержит один вызов get_weather с аргументом Paris. Для второго запроса вызывающая сторона предоставляет температуру 22 и условие sunny. Это проверка протокола с локальным приёмником без внешнего исполнения инструмента и обращения к облаку.

Подтверждены разные правила ID для openai/gpt-4o-mini и vendor/plain-model через один шлюз, а также OpenAI и Azure. Полные тела обоих запросов совпали с записью, исходные причины завершения tool_use и end_turn. Независимое ревью OK01–05 без замечаний. Успешны 17 целевых, 161 Rust при 10 пропущенных, HTTP OpenRouter, форматирование, check, clippy, release и 35 кэшированных корневых задач. Для остальных 34 публичных проверок использованы результаты группы 77 с той же сборкой.
