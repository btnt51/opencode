# Реализация M5.03.r.open-responses.tools v1.0

Работать только с rust/cli/src/** в rust/target/seq-refactor-worktree на базе e7f273c839. Группа 63, pin 0cb1d0f04e. tools.call имеет только общие 1593/1648, tools.result определён исходным кодом без отдельного наблюдения.
NK01–03. Сохранить настоящий HTTP/SSE function stream, фрагменты, schema, reducer и replay из фактического assistant с синтетическим result. Общие проверки повторяет координатор.
NK04. У pin OpenResponses.protocol.stream нет обёртки ResponsesHostedTools.stream. Узко ограничить обработку hosted items в общем parser, чтобы baseline не синтезировал вызовы и результаты. Сохранить положительные OpenAI computer и xAI search.
NK05. Сохранить NT01–05, namespace, M4, auth/redaction и bounds. Никаких новых package/API/CLI, Session tool loop, облака или исполнения инструментов. Остальной код менять только при подтверждённом расхождении. Тесты пишет отдельный tester. Проверки проводит координатор.

## Публичный контракт M5.03.r.open-responses.tools v1.0

NK01. Публичные opencode_rust::openai_responses::{prepare_request,generate}, openai_chat::from_events. Caller
```json
{"model":{"id":"fixture-model","provider":"neutral-fixture","route":{"id":"openai-compatible-responses","providerMetadataKey":"openresponses"}},"prompt":"Hello","tools":[{"name":"lookup","description":"Lookup data","inputSchema":{"type":"object"},"strict":false}]}
```
Настоящий POST /v1/responses, Bearer test. Wire tools равен [{"type":"function","name":"lookup","description":"Lookup data","parameters":{"type":"object"},"strict":false}].
SSE added function {type:"function_call",id:"fc_item_1",call_id:"call_1",name:"lookup",arguments:""}, arguments deltas `{"query"` и `:"weather"}`, done с полными arguments, completed с usage {input_tokens:5,output_tokens:1}.
Восемь событий
```
step-start(0)
tool-input-start(call_1,lookup,metadata)
tool-input-delta(call_1,lookup,text:'{"query"',input:{})
tool-input-delta(call_1,lookup,text:':"weather"}',input:{query:weather})
tool-input-end(call_1,lookup,metadata)
tool-call(call_1,lookup,input:{query:weather},metadata)
step-finish(0,reason:{normalized:tool-calls},usage)
finish(reason:{normalized:tool-calls},usage)
```
Metadata providerMetadata:{openresponses:{itemId:"fc_item_1"}}. Usage input/nonCached/output/total 5/5/1/6, raw целиком в providerMetadata.openresponses, cache/reasoning counters отсутствуют.

NK02. Повторить прежние общие проверки 1593/1648. Только завершённый tool-call попадает в content. Последующие пустые строки ID/name сохраняют накопленную identity. Можно переиспользовать публичные тестовые проверки RK/XK без изменения.

NK03. Второй caller содержит исходный user "Hello", фактический reducer assistant и {"role":"tool","content":[{"type":"tool-result","id":"call_1","name":"lookup","result":{"type":"json","value":{"answer":"sunny"}}}]}.
Ожидаемое input
```json
[{"type":"message","role":"user","content":[{"type":"input_text","text":"Hello"}]},{"type":"function_call","id":"fc_item_1","call_id":"call_1","name":"lookup","arguments":"{\"query\":\"weather\"}"},{"type":"function_call_output","call_id":"call_1","output":"{\"answer\":\"sunny\"}"}]
```
Второй настоящий HTTP получает штатный ответ Done. Отдельно prepare_request с error-result value 503 или "Error: boom" даёт output строки "503" и "Error: boom" без дополнительных JSON-кавычек.

NK04. Два независимых baseline HTTP ответа, done одного ITEM, затем completed {response:{}}.
```json
{"type":"computer_call","id":"computer_1","call_id":"call_1","status":"completed","action":{"type":"click","x":100,"y":200}}
{"type":"x_search_call","id":"x_search_1","status":"completed","action":{"query":"news"}}
```
Ни tool-call, ни tool-result, ни executable content не появляются. Нормальные события step-start, step-finish, finish, reason stop, без usage. Сохранить отдельные положительные OpenAI computer/xAI search проверки.

NK05. Писать только rust/cli/tests/open_responses_tools.rs. Публичную тестовую обвязку переиспользовать допустимо. Только loopback и синтетические данные. Из product rust/cli координатор запустит
```sh
cargo test --release --locked --offline --test open_responses_tools --test open_responses_text --test openai_responses_tools --test xai_responses_tools --test openai_chat_tools
python3 tests/test_open_responses_product.py -v
```
