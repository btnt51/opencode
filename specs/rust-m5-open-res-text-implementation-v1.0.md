# Реализация M5.03.r.open-responses.text v1.0

6-003.open-responses.text, группа 62. Pin 0cb1d0f04e. Четыре общих назначения 1584/1585/1599/1610. Только rust/cli/src/** в rust/target/seq-refactor-worktree.

NT01. Базовый протокол open-responses, реальный маршрут openai-compatible-responses с namespace openresponses и HTTP SSE /responses. Два публичных пакета приведены ниже. Root openai-compatible остаётся Chat. Не создавать package open-responses. Особенности Mantle, DigitalOcean, Vertex, MiniMax, Moonshot, Venice, Vercel Gateway, ZAI Coding Plan вне этой группы.
NT02. Использовать прежние публичные функции, сохранить selector и namespace, без автоматического переключения на WebSocket. NT03. Повторить прежние назначенные проверки и прямой профиль. NT04. Подключить оба alias к существующей разовой генерации с trusted внешним CONFIG. NT05. Сохранить лимиты, безопасные ошибки, запрет redirects и автоучётных данных из env, M4, прежние протоколы. Без новых CLI/endpoint или облака. Новый Original не нужен. Тесты пишет отдельный исполнитель, проверяет координатор.

## Публичный контракт M5.03.r.open-responses.text v1.0

6-003.open-responses.text, группа 62.

NT01–02. Публичные opencode_rust::openai_responses::{prepare_request,generate,stream} и openai_chat::from_events. Caller {"model":{"id":"fixture-model","provider":"neutral-fixture","route":{"id":"openai-compatible-responses","providerMetadataKey":"openresponses"}},"prompt":"Hello","generation":{"maxTokens":20}}. Реальный POST /v1/responses, Bearer test. Тело точно {"model":"fixture-model","input":[{"type":"message","role":"user","content":[{"type":"input_text","text":"Hello"}]}],"stream":true,"max_output_tokens":20,"store":false,"include":["reasoning.encrypted_content"]}. Без messages, пустых tools и специфичных полей OpenAI/xAI.

SSE added message msg_1, delta Hello, done message msg_1, completed {id:"resp_1",usage:{input_tokens:5,output_tokens:2,total_tokens:7}}. События step-start, text-start, text-delta, text-end, step-finish, finish. ID msg_1, metadata namespace openresponses. Terminal metadata {openresponses:{responseId:"resp_1"}}, reason {normalized:"stop"}. Usage input/nonCached/output/total 5/5/2/7, полная исходная usage в providerMetadata.openresponses. Отсутствующие cache/reasoning не превращать в нули.

Для includeRaw:true порядок raw(added), raw(delta), step-start, text-start, text-delta, raw(done), text-end, raw(completed), step-finish, finish. Каждое data равно исходному frame. Обычный поток равен отфильтрованному, полные generate с флагом и без него равны. Полный terminal без LF успешен. EOF без terminal даёт PROVIDER_PROTOCOL, InvalidProviderOutput, incomplete-stream, "The provider response ended unexpectedly.".

NT03. Координатор повторит без изменений прежние shared raw тесты openai_responses_text и overflow_and_policy_classification_cover_public_fixtures в alibaba_chat_text (16 context-overflow и три typed policy тела).

NT04. Два внешних provider entries по одному на пакет @opencode/ai/providers/openai-compatible/responses и @opencode/ai/providers/openai-compatible-responses. settings:{baseURL:"LOOPBACK/v1",apiKey:"SYNTHETIC",provider:"neutral-fixture"}, модель alias с собственным modelID и проверяемым заголовком. POST /api/experimental/generate/text с {"prompt":"UNIQUE_TEXT","model":{"providerID":"FIXTURE_PROVIDER","id":"alias"}} даёт 200 {"data":{"text":"UNIQUE_ANSWER"}} и реальный соответствующий POST /v1/responses. Два уникальных текста, snapshots Session/messages/inbox/list, внешнего CONFIG и ROOT, полная уборка.

NT05. Повторить прежние лимиты и восстановление под baseline selector, включая oversized line без LF, 64 KiB event/text и 1 MiB body. Проверить реальные model headers и запрет передачи ключа на redirect-origin. Корневой compatible Chat и OpenAI/xAI регрессии сохраняются. Только собственный loopback.

Новые rust/cli/tests/open_responses_text.rs и rust/cli/tests/test_open_responses_product.py. Разрешены публичные драйверы rust/cli/tests/ и rust/e2e/tests/ без правок. Без новых fixtures/env сверх прежних product drivers. Координатор запускает из rust/cli cargo test --release --locked --offline --test open_responses_text --test openai_responses_text --test xai_responses_text --test alibaba_chat_text и python3 tests/test_open_responses_product.py -v, python3 tests/test_openai_responses_product.py -v, python3 tests/test_openai_chat_product.py -v.
