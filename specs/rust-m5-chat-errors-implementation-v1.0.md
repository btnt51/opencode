# Реализация M5.03.r.openai-chat.errors v1.0

Псевдоним 6-003.openai-chat.errors. Продукт rust/target/seq-refactor-worktree на 58577f8631.

**ER01. Основание.** Группа 65, четыре сценария провайдера и два общих. Наблюдения на ec718a9f, соответствующий контракт 0cb1d0f04e. См. packages/ai/test/provider/openai-chat.test.ts и packages/ai/test/provider-error.test.ts. SC01.CANCEL на 3c50f3a2, попытка исполнения 3, cancel-expectation.json и cancel-observation.json. Новый Original не нужен.

**ER02. Ошибка.** Сохранить code/message, Display и категории Rust. Добавить поля и используемую адаптером pure-классификацию по публичному контракту. provider_code означает исходный код провайдера или транспорта. Не раскрывать сырые ответы и секреты, safe_body ограничить нужными полями.

**ER03. Шесть случаев.** HTTP ошибки классифицировать до SSE. Malformed content и tool без имени → InvalidProviderOutput. Проекция terminal frame только по приложению. audio/mpeg до сети. Без автоматических повторов. Сохранить безопасное Bad request.

**ER04. Поток.** Реальный общий stream и generate на одном HTTP-транспорте и декодере. Break успешно завершает потребителя и сразу освобождает тело без ожидания EOF или второго события. Continue передаёт все события по порядку. Поддержать точное тело SC01.CANCEL с store:false при supportsStore и max_completion_tokens. Никаких диагностических endpoint.

**ER05. Поставка.** Только rust/cli/src/**. Сохранить TX01/TC01, reasoning/usage, лимиты, заголовки, M4 и шаги Session. Тесты пишет отдельный исполнитель, проверяет координатор. Дополнительно повторить неизменённый native-provider-cancel test_interrupt_closes_open_provider_stream_and_allows_next_item.

## Публичный контракт M5.03.r.openai-chat.errors v1.0

Псевдоним 6-003.openai-chat.errors. Запись только rust/cli/tests/openai_chat_errors.rs и собственные JSON в rust/cli/tests/fixtures/openai-chat/.

**ER01. Профиль.** Прежние opencode_rust::openai_chat::generate и from_events. Базовый caller {"model":{"id":"fixture"},"prompt":"Hello"}. Настоящий loopback HTTP/SSE без внешней сети. Обычный Cargo test без Bun и внешней конфигурации.

**ER02. Публичный API модуля openai_chat.** Error сохраняет code/message типа String. Дополнительные поля и функции

```rust
pub reason: String,
pub provider_code: Option<String>,
pub status: Option<u16>,
pub is_retryable: bool,
pub retry_after_ms: Option<u64>,
pub safe_body: Option<serde_json::Value>,

pub fn classify_failure(status: Option<u16>, body: &str, retry_after_ms: Option<u64>, transport_code: Option<&str>) -> Error
pub async fn stream<F>(base_url: &str, api_key: Option<&str>, caller: &serde_json::Value, timeout: std::time::Duration, on_event: F) -> Result<(), Error>
where F: FnMut(&serde_json::Value) -> std::ops::ControlFlow<()> + Send
```

При HTTP status задан, для transport отсутствует. В отдельной ошибке с собственным синтетическим секретом в Bearer/OAuth-поле проверить отсутствие секрета во всех полях Error, Display, Debug и safe_body. Допустимо безопасное непустое сообщение без сырого тела.

Отдельный полный stream с Continue(()) получает Hello, terminal stop, [DONE]. Ожидать Ok(()) и по порядку step-start, text-start, text-delta Hello, text-end, step-finish, finish. Причина {normalized:"stop",raw:"stop"}, usage отсутствует.

**ER03. Шесть обязательных случаев.**

1. HTTP400 application/json {"error":{"message":"Bad request","type":"invalid_request_error"}} → PROVIDER_FAILED, InvalidRequest, status400, message "Bad request".
2. HTTP200 SSE choices:[{delta:{content:123}}] → PROVIDER_PROTOCOL, InvalidProviderOutput, сообщение содержит "Invalid openai/openai-chat stream event".
3. SSE tool delta {index:0,id:"call_1",function:{arguments:"{}"}}, затем finish_reason tool_calls. caller.tools объявляет lookup. PROVIDER_PROTOCOL, InvalidProviderOutput, сообщение содержит "OpenAI Chat tool call delta is missing id or name". safe_body точно {"choices":[{"finish_reason":"tool_calls"}]}. Успешного tool call нет.
4. Caller.messages [{"role":"user","content":[{"type":"media","media":{"source":{"type":"base64","data":"AAECAw==","mediaType":"audio/mpeg"}}}]}] → INVALID_REQUEST, сообщение содержит "OpenAI Chat does not support media type audio/mpeg", ноль соединений.
5. classify_failure для 429 без code → provider_code=None, 404 с error.code=model_not_found → Some("model_not_found"), transport без code → None, с ECONNRESET → Some("ECONNRESET").
6. HTTP429 Retry-After 4 отдельно для каждого тела

```jsonl
{"message":"Tokens per minute limit exceeded - too many tokens processed.","type":"too_many_tokens_error","param":"quota","code":"token_quota_exceeded"}
{"message":"Token limit reached: too many tokens per minute for this model."}
{"error":{"message":"User 10s request rate limit exhausted (3 of 3).","type":"rate_limit_exceeded","code":null}}
```

reason RateLimit, is_retryable=true, retry_after_ms=4000. Один запрос без retry. После отказов следующий корректный вызов успешен.

**ER04. SC01.CANCEL.** Дословная копия specs/evidence/rust-m0r3-openai-stream/cancel-expectation.json SHA-256 582efedd07f7d6dd4504f7a1eb4b8c675fafdfe97f70c274de5664a1c0c7b9f2 разрешена. Проверять весь POST. Caller

```json
{"model":{"id":"gpt-4o-mini","compatibility":{"supportsStore":true,"maxTokensField":"max_completion_tokens"}},"system":"You are concise.","prompt":"Say hello.","generation":{"maxTokens":20,"temperature":0,"store":false}}
```

Самостоятельный дочерний тест. Один POST. Приёмник отправляет SSE data с {"choices":[{"index":0,"delta":{"role":"assistant","content":"Hello"},"finish_reason":null}]} и удерживает тело открытым. Ровно одно событие {"type":"step-start","index":0}. Callback немедленно возвращает Break(()), stream успешно возвращает Ok(()) без ожидания второго события. TCP закрывается в пределах 3000 мс после завершения потребителя. Освобождение области 10000 мс, после остановки listener ECONNREFUSED за 3000 мс, всего 40000 мс. Child exit0, parent собирает child и удаляет собственный временный корень, проверить до внешней уборки.

**ER05. Регрессии.** Из rust/cli новый cargo test --test openai_chat_errors, четыре прежних набора адаптера и python3 tests/test_openai_chat_product.py -v. Не менять прежние тесты. Координатор повторит продуктовую provider-cancel регрессию.

**Уточнение ER02/ER04.** Уборка распространяется только на успешно созданный собственный временный каталог. При отказе создания существующий каталог и его содержимое сохраняются. В дополнение к отдельной проверке Bearer/OAuth передать собственный синтетический api_key=SECRET, вернуть HTTP400 с {"error":{"message":"SECRET","type":"invalid_request_error"}} без маркеров секретов. Приёмник подтверждает получение ровно одного ожидаемого Authorization. Ключ отсутствует во всех публичных полях Error, Display, Debug и safe_body. Сообщение остаётся безопасным и непустым.
