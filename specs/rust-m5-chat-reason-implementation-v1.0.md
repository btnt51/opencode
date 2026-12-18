# Реализация M5.03.r.openai-chat.reasoning-continuation v1.0

Псевдоним 6-003.openai-chat.reasoning-continuation. Продукт rust/target/seq-refactor-worktree на b907ce02bb.

**RN01. Основание.** Группа 66. Четыре сценария reasoning и два общих сценария обработки событий на ec718a9f через controlled HttpClient. На 0cb1d0f04e см. packages/ai/test/provider/openai-chat.test.ts строки 1252,1575,1656,1877 и packages/ai/test/response.test.ts строки 9,160. В protocol-original3.json позиции passingTitles 1003,1015,1017,1024,1586,1596. Исторические ячейки условны, без выбранных примеров. Текущая continuation имеет условное основание в исходниках без отдельного наблюдения. Новый Original не нужен.

**RN02. Четыре сценария.** Реализовать merge, фильтрацию и replay структурированных деталей по приложенному публичному контракту. Использовать пространство метаданных по UC. Не переносить детали между пространствами.

**RN03. Общая сборка.** В from_events добавлять reasoning при наличии частей reasoning, соединять окончательные тексты по порядку content без разделителя. End заменяет текст только собственного ID. Прежняя проекция generate и точные TX01/TC01 сохраняются.

**RN04. Цепочка.** Сохранить сигнатуры generate и from_events. Реальный следующий POST с явно переданным сообщением, без нового CLI, диагностических маршрутов, отдельного потокового API или оркестрации Session.

**RN05. Поставка.** Только rust/cli/src/**. Сохранить text/tools/usage-cache, заголовки, запрет redirects, лимиты SSE и тела, M4. Отдельный норматив размера reasoning не вводить. Тесты пишет независимый исполнитель. Проверки запускает координатор.

## Публичный контракт M5.03.r.openai-chat.reasoning-continuation v1.0

Псевдоним 6-003.openai-chat.reasoning-continuation. Запись только rust/cli/tests/openai_chat_reasoning_continuation.rs и собственные JSON в rust/cli/tests/fixtures/openai-chat/.

**RN01. API.** Прежние функции opencode_rust::openai_chat

```rust
pub async fn generate(base_url: &str, api_key: Option<&str>, caller: &serde_json::Value, timeout: std::time::Duration) -> Result<serde_json::Value, Error>
pub fn from_events(events: &[serde_json::Value]) -> Result<serde_json::Value, Error>
```

Базовый caller {"model":{"id":"fixture"},"prompt":"Hello"}. Собственный loopback /v1/chat/completions. SSE frame {"choices":[{"delta":DELTA}]}. Завершение пустым delta с finish_reason stop и [DONE]. Получать message через from_events(result.events). Replay отдельным generate с caller.messages:[message], без ручного преобразования.

**RN02. Четыре независимых случая.**

1. Delta с reasoning="thinking" и reasoning_details=[D1], затем content="Hello", затем reasoning_details=[D2].

```text
D1={"type":"reasoning.text","text":"thinking","format":"anthropic-claude-v1","index":0}
D2={"type":"reasoning.text","signature":"signed","format":"anthropic-claude-v1","index":0}
D={"type":"reasoning.text","text":"thinking","signature":"signed","format":"anthropic-claude-v1","index":0}
```

Один reasoning part с text thinking, providerMetadata {openai:{reasoningField:"reasoning",reasoningDetails:[D]}}. По одному reasoning-start/delta/end. Start раньше text-start, end позже text-start. End metadata равны указанным. Replay точно {role:"assistant",content:"Hello",reasoning:"thinking",reasoning_details:[D]}.

2. Delta reasoning_details последовательно [{index:0,type:"summary",summary:"Plan"}], [{index:0,type:"summary",summary:" tools"}], [{index:1,type:"encrypted",encrypted:"opaque"}], затем content Hello. Reasoning text "Plan tools". Replay точно

```json
{"role":"assistant","content":"Hello","reasoning_content":"Plan tools","reasoning_details":[{"type":"summary","summary":"Plan tools"},{"type":"encrypted","encrypted":"opaque"}]}
```

3. Подать нормализованный assistant content с reasoning text thinking, providerMetadata {openai:{reasoningField:"reasoning",reasoningDetails:[D]}}, text Hello. При model.compatibility.reasoningField="reasoning_content" wire message точно {role:"assistant",content:"Hello",reasoning_content:"thinking"}.

4. Delta {reasoning:"thinking",reasoning_details:[{type:"reasoning.future",format:"provider-v2",state:{opaque:true}}]}, затем content Hello. Reasoning metadata точно {openai:{reasoningField:"reasoning",reasoningDetails:[]}}. Replay точно {role:"assistant",content:"Hello",reasoning:"thinking",reasoning_details:[]}.

Проверить также полное поле from_events(result.events).reasoning. В случаях 1 и 4 оно равно "thinking", в случае 2 равно "Plan tools". Для нормализованного сообщения случая 3 сборка даёт "thinking".

**RN03. Общие случаи.** Повторить неизменённый from_events_preserves_reasoning_order_and_finish_usage_precedence. Проверить также reasoning="I should compare..." для его чередующихся событий. Новый вход start/delta/end для r1:0 с delta "First summ" и end.text "First summary.", затем start/delta/end r1:1 с delta "Second summary.", end без text, finish stop. Content содержит две отдельные части reasoning с полными строками, события и порядок сохранены, reasoning="First summary.Second summary.". Без частей reasoning поле отсутствует.

**RN04. Продолжение.** Один запрос на generate. История передаётся явно. Без автоматического запроса, continuation token или сохранения истории сервером.

**RN05. Проверки.** Из rust/cli запустить cargo test --test openai_chat_reasoning_continuation, три прежних тестовых набора адаптера и продуктовый text e2e. Превышение события 64 КиБ или тела 1 МиБ на details-потоке → безопасный LIMIT_EXCEEDED, следующий корректный вызов успешен. Прежние тесты не менять.
