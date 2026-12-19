# Реализация M5.03.r.xai-responses.reasoning-continuation v1.0

6-003.xai-responses.reasoning-continuation, группа 81. Назначены пять случаев и два общих. Основание 0cb1d0f04e. XR01. Переиспользовать XT, XU и общие interleaved и authoritative end проверки со строкой First summary.Second summary. XR02. Для 1411 полная проекция через from_events. XR03. Новый HTTP из реального сообщения ассистента, с сохранением блока и его ID. XR04. Результаты HTTP и WS учитывать отдельно. XR05. Сохранить XT/XK/XU, прежние протоколы, M4, защиту ключа и лимиты. Без новых retries, persistence, compaction или запуска инструмента. Ожидается только работа тестировщика. Production write paths отсутствуют, на c9bbb2dc4e проверить соответствие статически и при несоответствии вернуть факт координатору. Новый Original не нужен.

## Публичный контракт M5.03.r.xai-responses.reasoning-continuation v1.0

6-003.xai-responses.reasoning-continuation, группа 81.

XR01. Координатор повторяет без изменений xAI text/usage-cache и общие reasoning tests. Это default/include opt-out, untyped WS error, stored/unstored WS, interleaved metadata и authoritative end.

XR02. Публичный opencode_rust::openai_responses::generate, loopback /v1/responses, Bearer test. Caller {"model":{"id":"grok-4.6","provider":"xai","route":{"id":"xai-responses"}},"prompt":"Think"}. Сервер возвращает SSE
{"type":"response.output_item.added","item":{"type":"reasoning","id":"reasoning_1"}}
{"type":"response.reasoning_summary_text.delta","item_id":"reasoning_1","summary_index":0,"delta":"Considering."}
{"type":"response.output_item.done","item":{"type":"reasoning","id":"reasoning_1","encrypted_content":"opaque"}}
{"type":"response.completed","response":{"id":"response_1"}}

Проверяемые поля openai_chat::from_events(result.events)
{"reasoning":"Considering.","text":"","message":{"role":"assistant","content":[{"type":"reasoning","text":"Considering.","providerMetadata":{"xai":{"itemId":"reasoning_1","reasoningEncryptedContent":"opaque"}}}]}}
Не ограничивать весь объект этими полями. Usage отсутствует. События reasoning-start/delta/end фрагмента reasoning_1:0, текст дельты Considering., итоговая metadata с opaque. Terminal reason {normalized:"stop"}, metadata {xai:{responseId:"response_1"}}. Поля reasoning непосредственно у generate не требуется.

XR03. Второй caller с той же моделью и messages из исходного user Think, фактического reduced.message и нового user Continue. У обоих user content массив с type text. Во втором HTTP запросе проверить input
[{"type":"message","role":"user","content":[{"type":"input_text","text":"Think"}]},{"type":"reasoning","id":"reasoning_1","summary":[{"type":"summary_text","text":"Considering."}],"encrypted_content":"opaque"},{"type":"message","role":"user","content":[{"type":"input_text","text":"Continue"}]}].
Сервер отвечает обычными text frames с "Done." и completed. Проверить успешный ответ. Не подменять фактический assistant ожидаемым литералом.

XR04–05. XU отдельно подтверждает WS continuation. Только loopback, синтетические данные, без облака и инструментальных действий. Единственный новый файл rust/cli/tests/xai_responses_reasoning_continuation.rs, разрешена публичная обвязка rust/cli/tests/, без внешних fixtures/env. Координатор запускает из rust/cli cargo test --release --locked --offline --test xai_responses_reasoning_continuation --test xai_responses_text --test xai_responses_tools --test xai_responses_usage_cache --test openai_responses_reasoning_continuation --test openai_chat_reasoning_continuation --test openai_chat_usage_cache и python3 tests/test_xai_responses_product.py -v.
