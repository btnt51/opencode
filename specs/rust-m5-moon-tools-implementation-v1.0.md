# Реализация M5.03.r.moonshot-chat.tools v1.0

6-003.moonshot-chat.tools. Группа 58. Кандидат f41008ed3c.

**MW01.** Подписи и проекция схем относятся к AnthropicMessages и сохраняются по коду без зачёта Chat. Шесть общих случаев Chat и два общих сценария проверяются прежними наборами Alibaba. Исторических выбранных примеров нет. Записи версии 0cb1d0f04e достаточны.

**MW02.** Четырнадцать явных вызовов с настоящим HTTP/SSE на шести записях. Provider moonshotai, namespace moonshot, max_tokens. Не добавлять параметры без указания.

**MW03.** Продолжение только из фактической истории и ID. Результат задаёт вызывающая сторона. Без внешнего действия, автоматического цикла или выполнения в Session.

**MW04.** Только тест и записи в путях приложения. Без изменений продукта. Сохранить M4, ограничения, правила полномочий и очистку.

## Публичный контракт M5.03.r.moonshot-chat.tools v1.0

6-003.moonshot-chat.tools. Только новый rust/cli/tests/moonshot_chat_tools.rs и записи под rust/cli/tests/fixtures/moonshot-chat/.

**MW01.** Разрешены дословные копии шести *tool*.json из specs/evidence/rust-m5/6-003.moonshot-chat.tools/ для K3 required/none и четырёх продолжений с дополнительным вопросом. Прежние публичные generate/from_events, свой /v1/chat/completions, без внешнего сервиса и Bun.

**MW02.** Model ID и prompt из записи. Provider moonshotai, route.id moonshot-chat, maxTokens 4096. Tools из записанного тела. Для двух одиночных запросов toolChoice {type:"required"} и {type:"none"}. K3 providerOptions {reasoningEffort:"low"}, K2.6 {thinking:{type:"enabled",keep:"all"}}, у Code и Highspeed нет options. Сверить каждое тело целиком. Вернуть исходные SSE bytes с [DONE].

**MW03.** Required даёт ровно {id:"get_weather_0",name:"get_weather",input:{city:"Paris"}}, tool-calls/raw tool_calls. None даёт stop/raw stop без вызовов. Полное совпадение текста и reasoning, включая Unicode.

Для каждого диалога три явных generate с причинами tool-calls → stop → stop, без новых вызовов после первого. Во втором передать фактическое сообщение ассистента из from_events и результат с фактическим ID

    {"role":"tool","content":[{"type":"tool-result","id":"ACTUAL_ID","name":"get_weather","result":{"type":"json","value":{"condition":"sunny","temperature":"18C"}}}]}

В третий добавить фактический второй assistant и записанный следующий вопрос. Нет cache hints. Сверить полностью HTTP body, включая reasoning_content и compact arguments. Полные reasoning/text первых двух ответов сверить с assistant следующего запроса, последние с записью ответа. Финальные тексты K2.6 18C, Code 18°C, Highspeed 18C, K3 18C. Проверить usage и raw metadata moonshot. Output уже включает reasoning. У финального K3 cacheRead 256, nonCached 169. Всего 14 POST, без автоматических запросов.

**MW04.** Общие проверки Alibaba сохранить без изменения профилей. Messages не засчитывать. Из rust/cli с прежними сроками, очисткой и абсолютными OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST для Python без PYTHONPATH.

    cargo test --release --locked --offline --test moonshot_chat_tools --test moonshot_chat_text --test alibaba_chat_tools --test alibaba_chat_text
    python3 tests/test_moonshot_chat_product.py -v
