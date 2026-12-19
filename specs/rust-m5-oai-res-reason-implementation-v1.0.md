# Реализация M5.03.r.openai-responses.reasoning-continuation v1.0

6-003.openai-responses.reasoning-continuation, группа 71 после групп 72–74. Только rust/cli/src/** в rust/target/seq-refactor-worktree. Pin 0cb1d0f04e, packages/ai/test/provider/openai-responses.test.ts:2725–2756,3213–3295, open-responses-continuation.ts, specs/evidence/rust-m0r3-openai-continuation/{expected,wire}.json. Исторический EC01 это K на 3c50f3a2, current:null. Не переносить результаты между ревизиями.

OR01. Сохранить четыре унаследованные проверки. OR02. Пустой ID допустим, учесть задержанное завершение и неявное начало summary. OR03. Сохранить opaque content, ID и metadata даже без видимого summary. OR04. Добавить optional поля ErrorDetails transport, operation, phase, delivery, recovery для явного отказа продолжения WS. Переиспользовать http.body для старых instructions/text, сохранить каноническое актуальное кодирование. OR05. Проверить обе записи раздельно, сохранить закрытие после каждого вызова. Без глобального состояния, автоматического retry, нового endpoint или изменения прежних Chat/Messages, M4, auth/redaction, лимитов, Session lifecycle. Тесты пишет отдельный исполнитель, проверяет координатор.

## Публичный контракт M5.03.r.openai-responses.reasoning-continuation v1.0

6-003.openai-responses.reasoning-continuation, группа 71. Публичные opencode_rust::openai_responses::{prepare_request,prepare_continuation,generate,stream} и opencode_rust::openai_chat::from_events. Существующие сигнатуры, caller.transport:"websocket", caller.continuation:{previous_create,previous_frames}. Только локальный loopback, Bearer test. HTTP caller gpt-4.1-mini, OpenAI Responses, prompt "Say hello.".

OR01. Координатор повторит без изменений Responses text/tools/usage-cache и общие reasoning tests. Нужны принятые include, function replay, incremental/full, interleaved metadata и authoritative end с полной строкой First summary.Second summary.

OR02. Два реальных HTTP/SSE и проверка событий и from_events(result.events). В первом отправить
```json
[{"type":"response.output_item.added","output_index":1,"item":{"type":"reasoning","id":""}},{"type":"response.reasoning_text.delta","output_index":1,"item_id":"","delta":"Raw"},{"type":"response.output_item.done","output_index":1,"item":{"type":"reasoning","id":"","encrypted_content":"state"}},{"type":"response.completed","response":{"id":"resp_1"}}]
```
Ожидается reasoning "Raw" и message.content точно [{"type":"reasoning","text":"Raw","providerMetadata":{"openai":{"itemId":"","reasoningEncryptedContent":"state"}}}].

Во втором added reasoning rs_1 с encrypted_content:null, response.reasoning_summary_part.added(0), response.reasoning_summary_text.delta(0,"First"), part.added(1), part.done(0), text.delta(1,"Second"), part.done(1), text.delta(2,"Third"), output_item.done(rs_1,encrypted_content:"encrypted-state"), response.completed(id:resp_1). Summary frames используют item_id:"rs_1", summary_index и delta. Ровно девять reasoning событий start/delta/end для rs_1:0, затем :1, затем :2, с текстами First, Second, Third. Все starts имеют providerMetadata.openai:{itemId:"rs_1",reasoningEncryptedContent:null}. Первые два ends имеют {itemId:"rs_1"}, последний {itemId:"rs_1",reasoningEncryptedContent:"encrypted-state"}. У delta нет metadata. Отложенный done индекса 0 не создаёт повторный end. Полная reasoning "FirstSecondThird".

Разрешены дословные копии из specs/evidence/rust-m5/6-003.openai-responses.reasoning-continuation/ в rust/cli/tests/fixtures/openai-responses/
- openai-responses-gpt-5-5-reasoning.json SHA256 9601eb1138a55392f222c2b655bb4dc983b352f701b9cfbd43865f8f8f6c5b32
- ec01.json SHA256 a083fc753b44fa80934e64409af8db6577583e142fce726bc974d75efa1fc806
- current.json SHA256 674c020ec028ebe993d1893e7b6777d0eff04d758a51020eb12988c09a049ae1

OR03. Первый HTTP caller из GPT-5.5 записи, system/user, maxTokens 120, reasoning {effort:"low",summary:"auto"}. Сравнить полное первое тело. Результат Hello!, input/output/total 31/20/51, reasoningTokens 12, cacheRead/cacheWrite явные нули, полный raw usage в openai. Второй HTTP caller содержит прежнего user, фактическое from_events(first.events).message, нового user "Now reply exactly with: Done.", без system, maxTokens 40, прежние reasoning options. Ожидается reasoning с summary:[], точными ID/encrypted content, затем assistant с type message, status completed и прежними metadata, затем новый user. Ответ Done.

OR04–05. Для каждой из ec01.json и current.json три отдельных реальных WS вызова initial, rejected incremental и явно инициированный тестом full retry. Сравнить каждую JSON-проекцию, ID, фрагменты, usage и непрозрачные байты со своей записью. Исторический EC01 использует caller.http.body для instructions и text.verbosity, текущий system передаётся как developer input без этих полей и без reasoning item. Initial Ready и точка, incremental только новый user с previous_response_id. При error из записи публичная ошибка reason Transport, provider_code previous_response_not_found, status 400, transport websocket, operation read, phase receive, delivery rejected, recovery retry-full. Сообщение сохраняет безопасный текст провайдера, для EC01 префикс "previous_response_not_found: " и точный текст записи. До явного retry нет дополнительного response.create. Retry передаёт полную историю с фактическим assistant и новым user без previous_response_id. Текст Recovered и точка. EC01 input/output/total/reasoning 22/20/42/12 и 40/17/57/9. Актуальная запись 22/6/28/0 и 40/6/46/0. Сохранить явные нули и raw metadata.

Писать только rust/cli/tests/openai_responses_reasoning_continuation.rs и три указанные копии. Допустима публичная тестовая обвязка rust/cli/tests/. Без внешнего env. Координатор запускает из rust/cli cargo test --release --locked --offline --test openai_responses_reasoning_continuation --test openai_responses_text --test openai_responses_tools --test openai_responses_usage_cache --test openai_chat_reasoning_continuation --test openai_chat_usage_cache и python3 tests/test_openai_responses_product.py -v.

OR04–05. Для обеих записей префикс previous_response_not_found: с пробелом добавляется один раз к сообщению провайдера с соответствующим ID. В caller оба user представлены через content с type text, на проводе type input_text. Для incremental и явного retry в caller передаётся полная история из исходного user, фактического assistant и нового user. Поле continuation есть только у incremental.

OR02. По контракту группы 72 полные reasoning и message.content сверяются у результата openai_chat::from_events по фактическим событиям generate. У компактного результата generate эти поля не обязательны. Сохранить точное сравнение последовательности событий.

OR02.B. В from_events(result.events).message.content три отдельных части типа reasoning с текстами First, Second, Third. У первых двух providerMetadata.openai равен {"itemId":"rs_1"}, у третьей {"itemId":"rs_1","reasoningEncryptedContent":"encrypted-state"}. Метаданные end заменяют первоначальные целиком. В общем поле reasoning строка FirstSecondThird.
