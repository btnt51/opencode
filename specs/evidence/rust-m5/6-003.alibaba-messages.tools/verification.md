# Инструменты Alibaba Messages на Linux ARM64

В [группе 8](../6-003/attempt-06.json) обе ячейки наследуют проверки [Anthropic Messages](../6-003.anthropic-messages.tools/attempt-01.json). Сверены идентификаторы шести сценариев и двух общих проверок. В исторических ячейках M0.33.r03 нет выбранных примеров. На ревизиях 0cb1d0f04e и ec718a9f сверены 19 файлов, включая записи из packages/ai/test/fixtures/recordings/alibaba-messages.

[Именованный выбор](qwen-3-8-max-obeys-named-tool-choice.json) соответствует позиции 7 [журнала](../../rust-m0r3-epic-mandatory/protocol-original3.json). При наличии вызова get_weather ответ заканчивается end_turn. В [цепочке из трёх запросов](qwen-3-8-max-replays-reasoning-through-a-tool-loop-and-follow-up.json) из позиции 40 первый ответ завершается tool_use. Входы восстановлены по packages/ai/test/provider/alibaba-capabilities.recorded.test.ts и alibaba.recorded.test.ts. Погода задана тестовым результатом. Реальный поиск не выполняется. Новый запуск Original не требуется.

Alibaba Messages ставит метку кеша на последнее определение инструмента и перемещает метку сообщения при продолжении. Совпали четыре тела запросов и результат 18C.

18 целевых, 185 Rust, 10 пропущено, 37 публичных и 35 корневых задач из кеша. Локальные ответы HTTP/SSE. Ревью BT01–05 прошло без замечаний. В двух продолжениях использованы настоящие сообщения из from_events. Профиль Alibaba Chat сохранён. Проверки fmt, check, clippy с запретом предупреждений и сборка release прошли. После каждого публичного набора временный каталог удалён и дочерних процессов не осталось.
