# Текст OpenAI Responses на Linux ARM64

Группа 72 включает три ячейки с 18 назначениями. Ни одна из них не имеет выбранного исторического наблюдения. В таблице приведены позиции в passingTitles ранее принятой проверки на ec718a9f. Для сравнения с 0cb1d0f04e сверены 20 файлов. Точные ссылки и хеши приведены в протоколе приёмки. Нового запуска Original для этих контрактов не требуется. Поведение транспорта Rust проверяется отдельно на loopback.

| Позиция | Проверка | Ячейки |
| --- | --- | --- |
| 1183 | OpenAI Responses route > builds WebSocket and HTTP fallback from the same final request | stream.eof, text.response |
| 1185 | OpenAI Responses route > builds xAI WebSocket requests without OpenAI handshake headers | stream.eof |
| 1189 | OpenAI Responses route > closes a direct WebSocket execution after partial consumption | text.request |
| 1214 | OpenAI Responses route > accepts the full ResponseIncludable union | text.request |
| 1242 | OpenAI Responses route > closes sequential output messages before starting the next | text.request, text.response |
| 1251 | OpenAI Responses route > concludes text at implicit message boundaries | text.response |
| 1257 | OpenAI Responses route > continues a stateless reasoning conversation | text.response |
| 1272 | OpenAI Responses route > assembles streamed function call input | stream.eof, text.request |
| 1283 | OpenAI Responses route > does not finalize pending function calls from incomplete response output | stream.eof |
| 1584 | raw provider events > stream emits every frame before its own events only when requested | stream.eof, text.response |
| 1585 | raw provider events > generate ignores raw events | text.response |
| 1599 | provider error classification > classifies provider token limit messages as context overflow | text.request |
| 1610 | provider error classification > classifies OpenRouter typed policy errors across its API skins | stream.eof, text.request |

Попытка 5 обнаружила расхождение при полном сравнении HTTP body. Подготовленный запрос содержал input, при отправке дополнительно появлялся массив messages. Проверка только значимых полей двух успешных вызовов через сервер этого не обнаружила. В целевом наборе прошли три теста из семи. Для остальных случаев аналитик подтвердил, что недостающий лимит в запросе без maxTokens, usageRef в эталоне вместо usage и ожидание ошибки на коротком terminal без LF требуют исправления проверок.

В попытке 6 HTTP и WebSocket используют общее подготовленное тело запроса. Для связывания двух представлений проверяется равенство окончательного объекта с исключением stream, stream_options и background и с добавлением type response.create. По HTTP проверено полное равенство тела на приёмнике, через сервер оба пакета отправили input без messages. Для xAI зафиксированы заголовки и response.create на локальном WS. При остановке чтения на первом событии OpenAI WS наблюдалось закрытие до отправки terminal. Прямой транспорт использует ws. Для wss поддержана подготовка URL, попытка выполнения отклоняется до соединения. Использование защищённого сокета, переключение на HTTP после разрыва и повторное подключение в этой группе не подтверждены.

Исходный toMatchObject проверял подмножество полей assistant. По open-responses.ts строки 715–729 полное сообщение содержит type message и status completed. В cases.json зафиксированы все четыре элемента input. Повторный запрос с инструментом строится по собранному ответу. Отдельно проверены полные необработанные события, terminal без LF, обрыв и превышение размера строки.

Встроен OpenAI Responses для разовой генерации через оба пакета OpenAI с отдельным сохранением маршрута Chat. Проверены HTTP, прямой локальный WS с остановкой чтения, один профиль xAI WS, replay и обрывы. Прямой вызов wss отклоняется до соединения.

Прошли 62 целевые проверки, 209 тестов Rust при 10 пропущенных, 40 публичных сценариев и 35 корневых задач из кеша. Ревью выявило примесь messages, отсутствие отдельной проверки raw Responses и неверную длину строки без LF. Полные сравнения запросов и событий прошли, повторное ревью закрыло все три замечания. Проверки fmt, check, clippy с запретом предупреждений и сборка release прошли. Дерево bridge-host совпало с предыдущей проверкой.
