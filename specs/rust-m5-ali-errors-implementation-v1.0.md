# Реализация M5.03.r.alibaba-chat.errors v1.0

Псевдоним 6-003.alibaba-chat.errors. Кандидат 2b84252070 в rust/target/seq-refactor-worktree.

**AE01. Основание.** Ошибки наследуются от группы 65. Назначены четыре сценария провайдера и два общих. Дополнительный случай отмены проверяет потребление префикса общего потока. Исторический SC01.CANCEL не выбран отдельным наблюдением Alibaba. Нового Original не требуется.

**AE02. Проверка ошибок.** Повторить openai_chat_errors, отдельный HTTP400 и восстановление для Alibaba. Сохранить исходные профили и безопасные диагностики.

**AE03. Прекращение чтения.** Публичный stream с реальным Alibaba selector и TCP. Удержать ответ без terminal, [DONE], EOF и сигнала release. Подтвердить закрытие соединения после единственного step-start.

**AE04. Уборка.** Дочерний процесс и сроки по приложению. Проверка закрытия TCP проводится до выхода процесса. Приёмник и его остановка принадлежат тесту. Это границы проверки Rust, не новые измерения Original.

**AE05. Поставка.** Production не меняется. Единственный новый тестовый файл принадлежит тестировщику. Координатор выполняет проверки по приложению и повторяет native-provider-cancel. Сохранить M4, ограничения и учёт Session.

## Публичный контракт M5.03.r.alibaba-chat.errors v1.0

Псевдоним 6-003.alibaba-chat.errors. Запись только rust/cli/tests/alibaba_chat_errors.rs.

**AE01. API.** Прежние opencode_rust::openai_chat::{generate,stream,classify_failure}. Callback FnMut(&serde_json::Value) -> std::ops::ControlFlow<()> + Send. Stream возвращает Result<(), Error>. Break(()) означает успех потребителя.

**AE02. Ошибки.** Повторить неизменённый openai_chat_errors. Для Alibaba caller из AE03 вернуть HTTP400 application/json {"error":{"message":"Bad request","type":"invalid_request_error"}}. Ожидать Err с code PROVIDER_FAILED, reason InvalidRequest, status400, message "Bad request". Один запрос без retry. Следующий корректный Alibaba запрос успешно возвращает собственный текст сервера. Только собственные loopback listeners.

**AE03. Прекращение чтения.** Caller

```json
{"model":{"id":"qwen3.7-plus","provider":"alibaba","route":{"id":"alibaba-chat"}},"system":"You are concise.","prompt":"Say hello.","generation":{"maxTokens":20,"temperature":0},"providerOptions":{"enableThinking":false}}
```

Base URL http://127.0.0.1:PORT/compatible-mode/v1, api_key=None. Сравнить POST /compatible-mode/v1/chat/completions и полный body

```json
{"model":"qwen3.7-plus","messages":[{"role":"system","content":"You are concise."},{"role":"user","content":"Say hello."}],"stream":true,"stream_options":{"include_usage":true},"max_completion_tokens":20,"temperature":0,"enable_thinking":false}
```

Без tools, store и Authorization. Сервер отправляет HTTP200 text/event-stream с одним SSE data {"choices":[{"index":0,"delta":{"role":"assistant","content":"Hello"},"finish_reason":null}]} и оставляет тело открытым. Callback получает только {"type":"step-start","index":0}, возвращает Break(()). Stream даёт Ok(()) без ожидания второго события и освобождения со стороны сервера.

**AE04. Жизненный цикл.** Дочерний тестовый процесс. Приёмник подтверждает реальный TCP EOF либо reset до выхода ребёнка, не позднее 3000 мс после успешного завершения потребителя. Тайм-аут не считается закрытием. Ровно один запрос. Завершение области и exit0 в пределах 10000 мс, родитель собирает ребёнка. После остановки собственного listener новое подключение даёт ECONNREFUSED в пределах 3000 мс. Общий watchdog 40000 мс. Родитель удаляет только успешно созданный собственный временный корень, чужой путь сохраняется. Проверить до внешней уборки.

**AE05. Команды из rust/cli.** Cargo без внешнего env или Bun. Для Python прежние абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST и изолированный профиль.

```text
cargo test --release --locked --offline --test alibaba_chat_errors --test openai_chat_errors --test alibaba_chat_text --test alibaba_chat_tools
python3 tests/test_alibaba_chat_product.py -v
```
