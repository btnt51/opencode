# Реализация M5.03.r.minimax-chat.tools v1.0

6-003.minimax-chat.tools. Группа 48, кандидат 38d5fbc4cd.

**MK01.** Семь назначенных сценариев и два общих совпадают с Alibaba tools. Повторить сборку и буферизацию, передачу изображений, фильтрацию, соответствующие правила идентификаторов, завершённый вызов и пустые фрагменты на прежних профилях. Исторических выбранных примеров нет.

**MK02.** Два явных generate с настоящим loopback HTTP/SSE и исходным EOF. В обоих нет маркера конца. Ожидается reasoning_split true, без явной настройки поля reasoning. Второй запрос использует фактическое сообщение и ID из первого.

**MK03.** Проверить одновременную передачу reasoning_content и одного объединённого reasoning_details с type/id/format/index/text. Сверить всю историю и счётчики с записью. Результат предоставляет вызывающий код, внешнего действия нет.

**MK04.** Без изменений продукта, только новый тест и его запись. Сохранить M4, ограничения, сокрытие секретов, redirects и учёт Session. Новый запуск Original не требуется.

## Публичный контракт M5.03.r.minimax-chat.tools v1.0

6-003.minimax-chat.tools. Только новый rust/cli/tests/minimax_chat_tools.rs и fixture под rust/cli/tests/fixtures/minimax-chat/.

**MK01.** Разрешена дословная копия specs/evidence/rust-m5/6-003.minimax-chat.tools/m3-continues-a-tool-loop-with-default-thinking.json SHA-256 0f2461520efa11bbbd776a9449fd8f90ccc19f32a555be445a55ec56546d6c7c. Прежние публичные generate/from_events, собственный /v1/chat/completions, без внешнего сервиса и Bun.

**MK02.** Model {id:"MiniMax-M3",provider:"minimax",route:{id:"minimax-chat"}}, generation.maxTokens 1536. Начальный user и tools из записи. Не задавать thinking, reasoningSplit и compatibility.reasoningField. Первый toolChoice {type:"auto"}, второй {type:"none"}. Во второй запрос передать исходный user строкой, фактическое normalized assistant message через from_events и результат с фактическим ID

    {"role":"tool","content":[{"type":"tool-result","id":"ACTUAL_CALL_ID","name":"get_weather","result":{"type":"json","value":{"condition":"sunny","temperature":"18C"}}}]}

Без cache hints. Полностью сравнить оба POST тела с записью. Вернуть оба неизменённых SSE тела с чистым EOF, без [DONE]. Один запрос за каждый явный generate.

**MK03.** Ровно один get_weather для Paris с ID call_b20d520207124ba0917031bd, reason tool-calls/raw tool_calls. Проверить полный reasoning через from_events и объединённую деталь по второму записанному запросу. Скаляр и detail не удваивают текст. Второй ответ точно «The weather in Paris is currently sunny with a temperature of 18°C.», поле reasoning полностью совпадает с объединением записанных фрагментов reasoning_content второго ответа. Stop/raw stop, без новых вызовов. Usage 428/75/503 → 304/40/344, без reasoningTokens, полный raw usage под minimax.

**MK04.** Сохранить исходные профили Alibaba, сроки и очистку. Из rust/cli, для Python прежние абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST без PYTHONPATH.

    cargo test --release --locked --offline --test minimax_chat_tools --test minimax_chat_text --test alibaba_chat_tools --test alibaba_chat_text
    python3 tests/test_minimax_chat_product.py -v
