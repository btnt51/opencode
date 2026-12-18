# Реализация M5.03.r.alibaba-chat.tools v1.0

Псевдоним 6-003.alibaba-chat.tools, группа 3. Продукт rust/target/seq-refactor-worktree на c093efd06b.

**AK01. Основание.** Две ячейки, семь уникальных сценариев базового протокола и два общих. В раннем перечне обе условны без выбранных примеров. Текущие наблюдения ec718a9f относятся к компонентам. Сверить релиз 0cb1d0f04e по packages/ai/src/protocols/openai-chat.ts и test/provider/alibaba.recorded.test.ts, alibaba-capabilities.recorded.test.ts, openai-chat.test.ts. Две записи Qwen 3.8 Max позволяют проверить профиль отдельно без нового Original.

**AK02. Общий адаптер.** Сохранить публичные generate, stream, from_events и уже принятый selector. Добавить caller.toolChoice:{type:"tool",name:String} → wire tool_choice:{type:"function",function:{name}}. Сохранить disableParallelToolUse. Завершённый вызов при raw stop нормализуется в tool-calls. Сохранять накопленную identity при пустых и null полях.

**AK03. Диалог.** Три явных generate без внутреннего цикла. Передавать реальные assistant сообщения, сохранить reasoning_content, compact arguments и связь по ID. Нормализованный tool-result с cache:{} на самой части преобразуется в text с cache_control ephemeral. Без hint обычная строка. Условия в приложении.

**AK04. Общие проверки.** Неизменённые тесты AT закрывают четыре сценария. Проверить буферизацию до имени, пустую identity, image-result, ID правила. Сокращение до 40 символов у провайдеров openai/azure или модели с префиксом openai/. Не распространять на Alibaba. Корень toolInputs промежуточного состояния не публичен. Проверить delta.text/input и отсутствие исполняемой части до tool-call через публичные события. Не добавлять API ради снимка.

**AK05. Поставка.** Только rust/cli/src/**. Сохранить M4, ограничения, защиту ошибок, запрет перенаправлений и сессии. Новый продуктовый endpoint не требуется. Тесты пишет отдельный исполнитель, проверяет координатор.

## Публичный контракт M5.03.r.alibaba-chat.tools v1.0

Псевдоним 6-003.alibaba-chat.tools. Запись только rust/cli/tests/alibaba_chat_tools.rs и собственные fixtures под rust/cli/tests/fixtures/alibaba-chat/.

**AK01. Записи.** Разрешены дословные копии из specs/evidence/rust-m5/6-003.alibaba-chat.tools/

- qwen-named.json SHA-256 bbb623b8d54771167d4e3ac947969b1dcbad2d758e02431e189bf7676103e1f4
- qwen-loop.json SHA-256 998da2c7b00d799fcaa1bfe8880b9fd04650f1752b33019ecdce38eefe39a5b8

Собственные loopback HTTP listeners, без внешнего env, Bun и сети.

**AK02. Прежние opencode_rust::openai_chat::{generate,stream,from_events}.** Alibaba caller model.id=qwen3.8-max, provider=alibaba, route.id=alibaba-chat, generation.maxTokens=4096. Tools брать из записанного request.body.

Named использует providerOptions.reasoningEffort="none", toolChoice:{type:"tool",name:"get_weather"}, нормализованный user text из записи с cache:{}. Полный wire body равен записи. Вернуть оригинальные байты SSE. Один вызов

```json
{"id":"call_3b220e76d7d946f498d026c0","name":"get_weather","input":{"city":"Paris"}}
```

Text пустой, finishReason {normalized:"tool-calls",raw:"stop"}, usage 288/19/307, raw usage под alibaba. Пустые или null последующие ID не меняют ID вызова.

**AK03. Диалог.** providerOptions {reasoningEffort:"medium",preserveThinking:true,toolStream:true}. Три явных generate, каждый ровно один POST на /compatible-mode/v1/chat/completions.

1. Записанный initial user с cache hint. Call ID call_1a3fc0a71cd14b3793237d77, get_weather, {city:"Paris"}, reason tool-calls/raw tool_calls.
2. Передать фактическое from_events(result.events).message первого ответа и результат с полученным ID. Прежний user без hint.

```json
{"role":"tool","content":[{"type":"tool-result","id":"ACTUAL_ID","name":"get_weather","result":{"type":"json","value":{"condition":"sunny","temperature":"18C"}},"cache":{}}]}
```

3. Добавить фактический второй assistant и записанный follow-up user с hint. Прежний tool-result без hint.

Сравнить полные request bodies с записью. Ответы — записанные байты SSE. Полные первые два text/reasoning равны строкам assistant messages следующего записанного запроса. Третий text="18°C", reasoning="The tool reported 18°C.". Usage 350/104/454, 482/80/562, 587/14/601, reasoningTokens 42/61/8. Второй и третий reason stop/raw stop без новых calls. Не подставлять эталонные assistant messages вместо фактических.

**AK04. Общие случаи.** Неизменённые Alibaba text tests повторяют streamed assembly, content-filter и history transformations. Дополнительно проверить

- ID call_1 и arguments `{`, затем имя lookup и `"query":`, затем `"weather"}` → один вызов с {query:"weather"}.
- Assistant read {path:"pixel.png"} с ID call_image. Tool result content содержит text "Image read successfully" и file data:image/png;base64,AAECAw==. Wire assistant call, tool с указанным текстом, user image_url. Base64 не становится текстом.
- ID "call_"+48*"a" для provider openai и azure сокращается у обеих ссылок до первых 40 символов. Alibaba сохраняет полный ID. Tool part {type:"tool-result",id:LONG_ID,name:"lookup",result:{type:"text",value:"Sunny"}}. Wire content ровно Sunny.
- Первый delta call_1/lookup/`{"query"`, второй id/name="" и arguments=`:"weather"}` → tool-input-end и completed call сохраняют call_1/lookup. Проверить delta.text и промежуточный input.
- From_events с tool-input-start/delta плюс finish не создаёт tool-call content. Полная последовательность delta/end/tool-call/finish создаёт ровно один part {type:"tool-call",id:"call_1",name:"lookup",input:{query:"weather"}}.

**AK05. Запуск.** Из rust/cli cargo test --test alibaba_chat_tools, прежние тесты адаптеров и python3 tests/test_alibaba_chat_product.py -v. Не менять прежние файлы. Инструмент не выполняется.

**Уточнение AK03.** Во втором и третьем запросах прежний user.content передаётся строкой с полным исходным текстом. Начальный user и новый follow-up используют массив с cache:{} у text part. Прежний tool-result в третьем запросе остаётся нормализованным с result.type=json и прежним значением, без cache. Семантика сырых массивов сохраняется.

**Уточнение AK04.** Для пустых последующих id и name два события tool-input-delta сохраняют call_1/lookup. Текст `{"query"` даёт input {}, текст `:"weather"}` даёт input {"query":"weather"}. При отложенном имени проверяется один итоговый вызов с полным input, разбиение выходных фрагментов не закреплено. По RN03 полный reasoning извлекается через from_events(result.events). По UC04 отсутствующие счётчики не дополняются нулями.
