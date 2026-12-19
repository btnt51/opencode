# Реализация M5.03.r.xai-responses.tools v1.0

6-003.xai-responses.tools. Группа 83 после 82, pin 0cb1d0f04e, xai-responses.test.ts:173–227,301–327, open-responses.ts и xAI adapter. Только rust/cli/src/** в rust/target/seq-refactor-worktree. Тесты пишет отдельный исполнитель, проверяет координатор.

XK01. Разбирать x_search_call с namespace xai без выполнения поиска. XK02. Сохранить два общих назначения 1593/1648 с проверкой пустых строк из прежних тестов. XK03. Поддержать восстановление уже выполненного провайдером результата через фактический reducer без дублирования. Учесть обычные web_search, image_generation и portable fallback для computer_call. XK04. Обычный function_call_output с ID и результатом в следующем запросе. XK05. Сохранить XT01–05, прежний OpenAI Responses и границы M4. Не добавлять image/PDF/search operations, MCP или Session tool execution. Политика replay для computer не запрещает разбор потоковых событий этого вида. Для tools.result нет назначенного исторического наблюдения. Контракт установлен по исходнику и синтетическим данным, новый Original не требуется.

## Публичный контракт M5.03.r.xai-responses.tools v1.0

6-003.xai-responses.tools, группа 83. Публичные opencode_rust::openai_responses::{prepare_request,generate}, openai_chat::{generate,from_events}. Selector {"model":{"id":"grok-4.6","provider":"xai","route":{"id":"xai-responses"}},"prompt":"Search X"}. Только собственный loopback /v1/responses и /v1/chat/completions, Bearer test.

XK01. SSE response.output_item.done с ITEM {"type":"x_search_call","id":"x_search_1","status":"completed","action":{"query":"news"}}, затем response.completed с {id:"response_1"}. Точные события без usage (вместо ITEM подставить объект выше)
[
 {"type":"step-start","index":0},
 {"type":"tool-call","id":"x_search_1","name":"x_search","input":{"query":"news"},"providerExecuted":true,"providerMetadata":{"xai":{"itemId":"x_search_1"}}},
 {"type":"tool-result","id":"x_search_1","name":"x_search","result":{"type":"json","value":ITEM},"providerExecuted":true,"providerMetadata":{"xai":{"itemId":"x_search_1"}}},
 {"type":"step-finish","index":0,"reason":{"normalized":"stop"},"providerMetadata":{"xai":{"responseId":"response_1"}}},
 {"type":"finish","reason":{"normalized":"stop"},"providerMetadata":{"xai":{"responseId":"response_1"}}}
]

XK02. Повторить прежний reducer test. Input start/delta/end до tool-call не добавляют part. После завершения ровно {type:"tool-call",id:"call_1",name:"lookup",input:{query:"weather"}}. Для второго контроля Chat receiver выдаёт tool delta index 0, ID/name call_1/lookup, arguments '{"query"', затем тот же index с ID/name пустыми строками и arguments ':"weather"}', finish_reason tool_calls и [DONE]. Сохранить исходные ID/name и полный input. Обе проверки можно переиспользовать из openai_responses_tools без изменений.

XK03. Второй HTTP caller содержит фактический from_events(first.events).message. Ожидается input [ITEM] ровно один раз и ответ Done. Дополнительно prepare_request с тремя assistant messages с одним normalized tool-result, providerExecuted:true, result:{type:"json",value:ITEM}, providerMetadata.xai.itemId равен ITEM.id. По порядку
{"type":"web_search_call","id":"ws_1","status":"completed"}
{"type":"image_generation_call","id":"ig_1","status":"completed","result":"AQID"}
{"type":"computer_call","id":"computer_1","status":"completed"}
В input первые два объекта дословно. Третий {"type":"message","role":"user","content":[{"type":"input_text","text":"{\"type\":\"computer_call\",\"id\":\"computer_1\",\"status\":\"completed\"}"}]}.

XK04. Точные fragmented frames lookup группы 72 под xAI selector. Передать фактический assistant и {"role":"tool","content":[{"type":"tool-result","id":"call_1","name":"lookup","result":{"type":"json","value":{"answer":"sunny"}}}]}. Во втором фактическом POST прежний function_call с ID/args и {type:"function_call_output",call_id:"call_1",output:"{\"answer\":\"sunny\"}"}. Итоговый ответ "Done.".

XK05. Только новый rust/cli/tests/xai_responses_tools.rs. Допустима публичная обвязка из rust/cli/tests/. Без новых внешних fixtures/env и реальных поисковых или других действий. Координатор запускает из rust/cli cargo test --release --locked --offline --test xai_responses_tools --test xai_responses_text --test openai_responses_tools --test openai_responses_text --test openai_chat_tools и python3 tests/test_xai_responses_product.py -v.

XK03. Для HTTP replay получить assistant из событий XK01 и передать его единственным сообщением. Для отдельной проверки prepare_request нужны три сообщения {"role":"assistant","content":[{"type":"tool-result","id":ITEM.id,"name":ITEM.type,"providerExecuted":true,"providerMetadata":{"xai":{"itemId":ITEM.id}},"result":{"type":"json","value":ITEM}}]}. Для каждого из трёх указанных объектов name совпадает с type, включая окончание _call.
