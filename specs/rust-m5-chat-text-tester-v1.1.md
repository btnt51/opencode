# Публичный контракт M5.03.r.openai-chat.text v1.1

Псевдоним 6-003.openai-chat.text. Писать только rust/cli/tests/openai_chat_text.rs, rust/cli/tests/test_openai_chat_product.py и rust/cli/tests/fixtures/openai-chat/.

**CT01. API.** Модуль opencode_rust::openai_chat

```rust
pub async fn generate(
    base_url: &str,
    api_key: Option<&str>,
    caller: &serde_json::Value,
    timeout: std::time::Duration,
) -> Result<serde_json::Value, Error>
```

Error имеет публичные String-поля code и message, реализует Display и std::error::Error. Настоящий собственный HTTP listener, никакой внешней сети. Обычный cargo test не зависит от env/Bun. Можно дословно копировать только два публичных JSON

- specs/evidence/rust-m0r3-openai-chat-text/candidate.json SHA-256 a332b8a37eb63bded208c72004c91c014915b66e8fa6089c8cd7f984b8557935
- specs/evidence/rust-m0r3-openai-stream/eof-contract.json SHA-256 5192c4fd274195d5aa309692850129727e9f0521cd38ee4678e7f3071e8cc27e

Ожидания по историческим исходникам, без свидетельства исполнения 2.3.2.

**CT02. TX01.** Передать TX01.caller, loopback base /v1, api_key None. Сервер фиксирует POST /v1/chat/completions, JSON content-type и полный body, равный TX01.request.body. Вернуть response.status/content_type и frames в SSE data с пустой строкой между событиями. Передать [DONE] буквально. Сравнить весь результат с TX01.result, исключив только документальный classification. Типы JSON и порядок массивов и событий строгие.

**CT03. EOF.** Второй независимый HTTP ответ содержит только SC01.input.frames как SSE и normal EOF без sentinel. Вызов с тем же корректным caller успешен, результат точно равен SC01.expected. Не добавлять usage и события. Не менять прежние проверки M2.

**CT04. Продукт.** Отдельный Python e2e. Свои ROOT/DB/HOME/XDG/TMPDIR, пустой EMPTY_DIR и внешний OPENCODE_CONFIG. ROOT без providers.

```json
{"providers":{"fixture-native":{"package":"@opencode/ai/providers/openai/chat","settings":{"apiKey":"public","baseURL":"LOOPBACK/v1","transport":"http"},"models":{"alias":{"modelID":"wire-native","capabilities":{"tools":false,"input":["text"],"output":["text"]},"limit":{"context":65536,"output":256}}}}}}
```

Абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST. Прежний serve

```text
BIN serve --port 0 --db DB --directory ROOT --base-url DECOY_V1_URL --model cli-decoy --bun BUN --host HOST --tui-compat on --model-route openai-chat --tool-policy none --max-steps 4 --step-accounting logical --instructions v2 --instruction-config EMPTY_DIR
```

Дождаться модели в каталоге. Basic opencode:TOKEN, без Origin, TOKEN из OPENCODE_RUST_HTTP_TOKEN. POST /api/experimental/generate/text с {"prompt":"OWN_UNIQUE_TEXT","model":{"providerID":"fixture-native","id":"alias"}}. Собственный /v1/chat/completions получает wire-native, stream true и этот user text. Ответить уникальным текстом SSE. HTTP 200 {"data":{"text":"OWN_MODEL_ANSWER"}}. Повторить с другим prompt и ответом. Контрольная Session, её history/inbox и список Session неизменны. Разрешено повторно использовать публичные операции тестов model-unknown и model-selection без правок.

**CT05. Проверки.** Из продуктового rust/cli выполнить cargo test --test openai_chat_text и python3 tests/test_openai_chat_product.py -v. Ready 70 с, HTTP 10 с, M2 close с Bearer 10 с, exit 0/EOF и удаление реального профиля bridge. Координатор повторит прежний M2A request/history, fragmented UTF-8/usage и protocol errors.

## Уточнение CT04–05

Добавить независимые HTTP/SSE ответы с превышением

- одного event 65536 байт, включая отдельный случай строки без LF
- response body 1048576 байт при допустимых отдельных events
- text 65536 UTF-8 байт при допустимых отдельных events.

Проверять соответствующий лимит без срабатывания более раннего другого ограничения. API возвращает Err с code LIMIT_EXCEEDED без успешного частичного результата. Сообщение не содержит сырой provider payload. После каждого отказа новый корректный вызов успешен.

На продуктовом stateless пути проверить превышение, HTTP 400, безопасный JSON и следующий успешный запрос того же живого процесса. Контрольная Session не меняется. Не увеличивать сроки.

В модели задать headers {"x-native-check":"OWN_CANARY"}. Правильный loopback-приёмник должен получить его вместе с ожидаемым Bearer. В отдельной пробе приёмник возвращает redirect на второй собственный origin. Генерация завершается безопасной ошибкой. Второй приёмник не получает запросов и headers до штатного close и EOF. В library caller допускается аналогичный необязательный объект headers.

Дополнительный PYTHONPATH не требуется. Импорты из прежних публичных драйверов разрешать относительно собственного файла. Обычный cargo test не требует внешних env и Bun. Защитные проверки не расширяют перечень квалифицируемых M0 cases.
