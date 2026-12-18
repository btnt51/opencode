# Реализация M5.03.r.mistral-chat.tools v1.0
База 340c8b7b4b, /groups/53. Восемь named и два shared. Использовать стандартный MI01–05 API. Изменения только при выявленном расхождении в rust/cli/src/**. MK01–04 сверить с 0cb1d0f04e packages/ai/test/provider/mistral-chat.test.ts:39–159,256–325,515–617 и shared response.test.ts:113–132, tool-stream.test.ts:76–100. В частности проверить фактический wire для file uri cGRm в structured tool result против ожидания MK03, сравнить с toolFileMedia. MK05 сохранить M4, ограничения и redaction. Вне области Vertex, Session tools, ошибки, usage, новые API. Тесты и запуск у других ролей.

## Публичный контракт M5.03.r.mistral-chat.tools v1.0
Только публичные opencode_rust::mistral_chat::generate(base_url, api_key, caller, timeout) с &str, Option<&str>, &serde_json::Value, Duration и opencode_rust::openai_chat::from_events(result["events"].as_array().unwrap()). Полное сообщение в from_events(...).message. Формы ввода MI01–05. Разрешены specs/evidence/rust-m5/6-003.mistral-chat.tools/{cases.json,drives-a-tool-loop.json}. Копировать побайтно. Дополнительно прежняя MI cases.json, без изменений.

MK01. Loopback HTTP/SSE с четырьмя cases. Indexed null c объектом arguments, пара null и "null", indexed пара и пара без ID/index. Проверить имена, порядок, inputs, отсутствие смешения. Сгенерированные ID [A-Za-z0-9]{9} различны и согласованы во всех событиях одного вызова. Сохранить валидные ID.

MK02. Пустые id/name у продолжения сохраняют прежние значения. По reducer через from_events сверить pending + finish без completed call — пустой content. После pending + append + finish единственный tool-call. Промежуточные поля не требуются.

MK03. Проверить requests valid и media, URL без изменения, PDF cGRm → data:application/pdf;base64,cGRm. Повторить MI 1-lowering и 4-concat. Сохранить tool name, compact JSON result {"ok":true} в виде строки, строгие типы и порядок массивов, strict:false, required→"any" и named choice. Невалидные ID различны, результат связан с первым call.

MK04. Проиграть оба ответа drives-a-tool-loop.json дословно. Первый call EwgHkPRLW, lookup_weather, {city:"Paris"}, finish tool-calls. Продолжение из исходных сообщений, фактического целого assistant от from_events и tool-result {condition:"sunny",temperature:"18C"}, toolChoice:{type:"none"}. Оба полных тела запроса равны записи. Итоговый текст ровно «The weather in Paris is currently sunny with a temperature of 18°C.», finish stop.

MK05. Только loopback, синтетические credentials, без исполнения инструмента. Новые rust/cli/tests/mistral_chat_tools.rs и fixtures/mistral-chat/ (новое имя для cases.json, не затереть MI). Cargo test без внешнего env. Из rust/cli cargo test --release --locked --offline --test mistral_chat_tools --test mistral_chat_text --test openai_chat_tools --test alibaba_chat_tools и python3 tests/test_mistral_chat_product.py -v.
