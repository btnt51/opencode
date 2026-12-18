# Реализация M5.03.r.openai-chat.tools v1.0

Псевдоним 6-003.openai-chat.tools, группа /groups/68. Зависимости openai-chat.text, M2 и M4 приняты. Рабочее дерево rust/target/seq-refactor-worktree на 7aacfca9d5.

**TC01. Основание.** Только tools.call и tools.result по историческому TC01 в приложенном контракте. Два взаимодействия и результаты по исходникам, без наблюдения 2.3.2. Закреплённый packages/ai/src/protocols/openai-chat.ts подтверждает преобразования tools, assistant/tool history и потоковых вызовов. Новый Original не требуется.

**TC02. Вызов.** Сохранить публичную сигнатуру generate. Добавить tools и messages по приложенному контракту. Это формат Rust API. При отсутствии messages сохранить построение из system/prompt. Один HTTP-запрос на вызов. Результат инструмента передаёт вызывающий код.

**TC03. Преобразования.** Полные запросы и результаты обоих взаимодействий TC01, включая usage, порядок событий, finishReason, ID, имя, собранный JSON input и строковый результат инструмента. Только заявленная event_projection. Без самостоятельного выполнения инструмента и внутреннего цикла.

**TC04. Границы.** Независимые tool index, связи по ID, фрагментация и лимиты согласно приложению. Не вводить неподтверждённый лимит arguments и новую таксономию ошибок Original.

**TC05. Интеграция.** Использовать тот же адаптер, уже подключённый к native stateless product path. Сохранить configured headers, запрет redirects и прежние CT01–05. Не менять M4, разрешения и учёт Session. Область изменений только rust/cli/src/**. Тесты пишет отдельный исполнитель. Проверки запускает координатор.

## Публичный контракт M5.03.r.openai-chat.tools v1.0

Псевдоним 6-003.openai-chat.tools. Писать только rust/cli/tests/openai_chat_tools.rs и собственные JSON в rust/cli/tests/fixtures/openai-chat/.

**TC01. Эталон.** Разрешено дословно скопировать публичный specs/evidence/rust-m0r3-openai-chat-tools/candidate.json SHA-256 e353c7a01bc4e9374fe6eb059bff50d2a9d43ac110e6c559f555075b4d58af2d. TC01 описывает две HTTP/SSE операции и преобразование предоставленного результата инструмента. Сам инструмент не выполняется.

**TC02. API.**

```rust
opencode_rust::openai_chat::generate(
    base_url: &str,
    api_key: Option<&str>,
    caller: &serde_json::Value,
    timeout: std::time::Duration,
) -> Result<serde_json::Value, opencode_rust::openai_chat::Error>
```

Error имеет публичные String-поля code и message. Сохраняются model/generation/system/prompt/headers. Необязательный messages задаёт полный массив OpenAI messages вместо system/prompt. Необязательный tools задаёт массив function declarations.

Использовать свой HTTP listener, base URL http://127.0.0.1:PORT/v1, api_key None. Для каждого i=0,1 объединить /caller эталона с messages и tools из /interactions/i/request/body.

**TC03. Точное сравнение.** Каждый вызов создаёт один POST /v1/chat/completions. Сравнить полный JSON body с соответствующим эталоном. Сервер возвращает записанные status/content_type/frames как SSE, [DONE] передаётся буквально. Сравнить полный результат с /interactions/i/result, сохраняя типы и порядок массивов. Исключить только промежуточное поле input у tool-input-delta согласно event_projection.

Первый результат содержит call_tyZNHs2AudCbG4XJUEmX5Waw, get_weather, {"city":"Paris"}, reason tool-calls, usage 64/14/78. Второй запрос содержит тот же ID в assistant и tool message, content {"temperature":22,"condition":"sunny"}. Ответ The weather in Paris is sunny with a temperature of 22°C., reason stop, usage 96/15/111. Второго HTTP-запроса без отдельного вызова API быть не должно.

**TC04. Независимые границы.** Проверить фрагментацию UTF-8/JSON по сетевым чанкам и CRLF, два чередующихся tool index с разными ID, Unicode и экранированные строки в arguments. Каждый итоговый input и ID относится к своему вызову.

На tool-потоке проверить превышение event 65536 байт, включая строку без LF, и body 1048576 байт при допустимых отдельных events. Ожидать Err с code LIMIT_EXCEEDED и безопасным сообщением без сырого payload. Следующий корректный вызов успешен.

**TC05. Проверки из rust/cli.** cargo test --test openai_chat_tools, cargo test --test openai_chat_text, python3 tests/test_openai_chat_product.py -v. Обычный Cargo test не зависит от env, Bun или внешней сети. Прежние тесты не изменять. Координатор повторит M2A test_echo_tool_transforms_text_and_persists_pair, сохраняющий два шага и привязку результата в истории.
