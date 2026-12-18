# Реализация M5.03.r.openrouter-chat.text v1.0
База d2f7d64dc0, группа 77. Использовать общий Chat HTTP/SSE и reducer. По pin 0cb1d0f04e packages/ai/src/providers/openrouter.ts:149–214,241–248,301–306 и test/provider/openai-chat.test.ts.
OT01. Selector model.route.id openrouter, protocol openrouter-chat, namespace openrouter. Точный package @opencode/ai/providers/openrouter только stateless. Не определять по hostname. Без responses и прочих продуктов.
OT02. Сохранить владельца исходных десяти named и четырёх shared assertions. Общие replay проверяются на OpenAI Chat.
OT03. Параметры models/provider/plugins/debug/user/web_search_options/reasoning, usage и фильтрация по pin. Не пропускать promptCacheKey в расширения. Сохранить native assistant и cache controls для записи.
OT04. Запись openrouter-reasoning.json SHA256 7eb01965d86d5f7366217070ca15ed2fe32f20fd2b2aa48e918ace70bf856fcf. Дополнительные cases.json готовит координатор.
OT05. Сохранить M2, M4, лимиты и защиту ключа. Не читать env ключи автоматически. Только rust/cli/src/**. Координатор запускает проверки, независимый тестер пишет тесты.

## Публичный контракт M5.03.r.openrouter-chat.text v1.0
Прежние opencode_rust::openai_chat::{generate,stream,from_events,classify_failure}. Generate(base_url:&str,api_key:Option<&str>,caller:&Value,timeout:Duration) → Result<Value,Error>. Callback stream FnMut(&Value)->ControlFlow<()> + Send.

OT01. Native caller {"model":{"id":"openai/gpt-4o-mini","provider":"openrouter","route":{"id":"openrouter"}},"prompt":"Hello"}. Base http://127.0.0.1:PORT/api/v1, POST /api/v1/chat/completions. По умолчанию stream:true, stream_options:{include_usage:true}, usage:{include:true}. Общие messages/system/generation/providerOptions/headers/http. Для replay передавать целиком from_events(result.events).message.

OT02. Разрешено дословно копировать specs/evidence/rust-m5/6-003.openrouter-chat.text/{openrouter-reasoning.json,cases.json}. Выполнить все десять shared-openai-chat cases предоставленного JSON с его профилем. Сравнить wire messages, события, partial input, metadata и replay. Обязательны multipart при system update, агрегирование tool images, bridge Done., late signature с одним reasoning start/delta/end и metadata в момент callback, Kimi Plan tools, отсутствие чужих replay details при override, отсутствие отрицательного normalized cost, фильтрация без исполнимого tool-call. Общие policy/overflow и raw stream/generate повторить прежними проверками, разрешён прежний публичный AT cases.json.

OT03. Native providerOptions.usage отсутствует/true→{include:true}, false→{include:false}, объект сохраняется. Проверить параметры native-openrouter по fixture. В native replay отсутствуют reasoning_content и reasoning_text. Scalar reasoning без details не передаётся. Проверить namespace openrouter.

OT04. Дословная запись openrouter-reasoning.json через настоящий HTTP/SSE, полный request и ожидаемые response-поля. Повторить без единственного [DONE] с нормальным EOF, результаты равны. Полные reasoning/message доступны через from_events. Прежняя форма generate сохраняется.

OT05. Профиль authenticated serve logical --model-route openai-chat --tool-policy none --max-steps 4 --instructions v2 --instruction-config EMPTY_DIR --tui-compat on. POST /api/experimental/generate/text с {"model":{"providerID":"fixture-openrouter","id":"alias"},"prompt":"UNIQUE"}. Два независимых ответа. Внешний trusted CONFIG с @opencode/ai/providers/openrouter, loopback baseURL, synthetic key и model headers. ROOT без providers. Сверить реальные запросы, неизменность Session/history/inbox. Другой origin ничего не получает. Реальные SSE превышения event64KiB включая строку без LF, body1MiB и text64KiB, безопасный отказ и recovery. Ready70с HTTP10с close10с, exit0/EOF и исчезновение профиля до уборки.

Только rust/cli/tests/openrouter_chat_text.rs, test_openrouter_chat_product.py, fixtures/openrouter-chat/. Без внешних env. Из rust/cli cargo test --release --locked --offline --test openrouter_chat_text --test openai_chat_text --test openai_chat_tools --test openai_chat_usage_cache --test openai_chat_reasoning_continuation --test openai_chat_errors --test alibaba_chat_text и python3 tests/test_openrouter_chat_product.py -v.
