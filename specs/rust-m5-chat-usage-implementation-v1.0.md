# Реализация M5.03.r.openai-chat.usage-cache v1.0

Псевдоним 6-003.openai-chat.usage-cache. Рабочее дерево rust/target/seq-refactor-worktree на 66ca8ee185.

**UC01. Основание.** Группа 69 из specs/evidence/rust-m5/6-003/manifest.json.gz. Исторический M0.33.r04 не имеет выбранных свидетельств cache и usage. Не подменять их TX01/TC01. Восемь сценариев провайдера и два общих на ec718a9f через controlled HttpClient совпадают по исходникам с 0cb1d0f04e. См. packages/ai/test/provider/openai-chat.test.ts, test/response.test.ts и src/protocols/openai-chat.ts, protocols/shared.ts, providers/xai.ts, schema/events.ts на этих ревизиях. В protocol-original3.json позиции passingTitles 970,972,973,974,1007,1008,1009,1011,1586,1591. Новый Original не нужен.

**UC02. Восемь сценариев.** Расширить generate по приложенному публичному контракту. Сохранить сигнатуру и точные TX01/TC01. Для метаданных выбирать model.route.providerMetadataKey, иначе model.provider, иначе openai. Не определять провайдера по адресу loopback или названию теста.

**UC03. Обработка событий и replay.** Использовать общий публичный from_events также в generate для сборки ответа, сохранив прежнюю проекцию generate. Для from_events(generate_result.events) реализовать message.content. В caller.messages поддержать нормализованный assistant content-array с преобразованием DeepSeek по метаданным обратно в wire без providerMetadata.

**UC04. Учёт.** Сохранить исходные данные в metadata. Отсутствующие счётчики не дополнять нулями. Приоритеты, fallback и расчёты по закреплённым исходникам.

**UC05. Поставка.** Только rust/cli/src/**. Сохранить лимиты, безопасные ошибки, headers/redirect policy, M4 и учёт Session. Тесты пишет отдельный исполнитель, проверки выполнит координатор.

## Публичный контракт M5.03.r.openai-chat.usage-cache v1.0

Псевдоним 6-003.openai-chat.usage-cache. Запись только rust/cli/tests/openai_chat_usage_cache.rs и собственные JSON в rust/cli/tests/fixtures/openai-chat/.

**UC01. API модуля opencode_rust::openai_chat.**

```rust
pub async fn generate(base_url: &str, api_key: Option<&str>, caller: &serde_json::Value, timeout: std::time::Duration) -> Result<serde_json::Value, Error>
pub fn from_events(events: &[serde_json::Value]) -> Result<serde_json::Value, Error>
```

Error.code/message — публичные String. Generate сохраняет прежний формат. from_events возвращает {message:{role:"assistant",content:[...]},text,events,finishReason,usage?}.

Базовый caller {"model":{"id":"fixture"},"prompt":"Hello"}. Собственный loopback HTTP/SSE, POST /v1/chat/completions. Content delta, finish_reason stop, отдельный usage frame, [DONE]. Без внешней сети.

**UC02. Восемь сценариев.**

1. model.capabilities.promptCacheKey=true, promptCacheKey="session_123" → body prompt_cache_key="session_123".
2. Без capability при том же key поле отсутствует.
3. Capability=true, cache="none" → поле отсутствует.
4. model.provider="xai", model.route.id="xai-chat", тот же key → HTTP header x-grok-conv-id со значением session_123, поле body отсутствует.
5. Raw usage {prompt_tokens:7,completion_tokens:2,total_tokens:62,reasoning_tokens:53} → output55/reasoning53/total62. Независимый вариант 96/50/146/reasoning35 → output50/reasoning35/total146.
6. Raw usage5/2 и соседний в том же frame copilot_usage:{total_nano_aiu:4473525000,token_details:[]} → cost 0.04473525.
7. Raw usage {prompt_tokens:5,completion_tokens:2,cost:-1,opencode:{allowance:"lots"}} → успешный Hello, input5/output2, нормализованного cost нет.
8. model.provider="deepseek", без route.providerMetadataKey. SSE reasoning_content "thinking", текст "Hello", usage5/2/7 → usage.providerMetadata {deepseek:RAW_USAGE}. Через from_events(result.events) получить reasoning part с providerMetadata {deepseek:{reasoningField:"reasoning_content"}}. Передать полученный assistant message в caller.messages. Следующий wire message точно {role:"assistant",content:"Hello",reasoning_content:"thinking"}.

**UC03. Два общих сценария.** Первый вход from_events в порядке

```text
reasoning-start r1
reasoning-delta r1 "I should "
text-start t1
reasoning-delta r1 "compare..."
reasoning-end r1 providerMetadata={anthropic:{signature:"sig"}}
text-delta t1 "Answer"
text-end t1
finish reason={normalized:"stop"} usage={outputTokens:5}
```

Ожидать неизменные events, один finish, finishReason {normalized:"stop"}, usage {outputTokens:5}, text Answer и content

```json
[{"type":"reasoning","text":"I should compare...","providerMetadata":{"anthropic":{"signature":"sig"}}},{"type":"text","text":"Answer"}]
```

Второй вход step-finish index0 с reason stop и usage {inputTokens:3}, затем finish stop с usage {outputTokens:2} → итоговый usage {outputTokens:2}. При отсутствии usage у finish сохраняется {inputTokens:3}.

**UC04. Счётчики.** Raw usage prompt100/completion9/total109, prompt_tokens_details.cached_tokens=20, cache_write_tokens=10 и completion_tokens_details.reasoning_tokens=2 → input100/output9/total109/nonCached70/cacheRead20/cacheWrite10/reasoning2. Отдельно проверить эквивалентные верхнеуровневые поля prompt_cache_hit_tokens, cached_tokens, cache_read_input_tokens и запись cache_created_input_tokens. Raw metadata сохраняется. Отсутствующие counters не становятся нулями.

**UC05. Регрессии.** Из rust/cli выполнить cargo test --test openai_chat_usage_cache, прежние openai_chat_text, openai_chat_tools и python3 tests/test_openai_chat_product.py -v. Не менять прежние ожидания. Компонентные проверки контролируемых данных без утверждения о реальном облачном кеше или стоимости Session.

**Уточнение UC02.U2/U3.** Нормализованная стоимость находится в результате generate по пути /usage/cost. В U2 значение равно 0.04473525, в U3 ключ cost в /usage отсутствует. Исходный объект сохраняется по /usage/providerMetadata/openai. В U3 исходные cost=-1 и opencode.allowance="lots" остаются в нём. В U2 соседний copilot_usage не добавляется в исходный usage. При ином выбранном пространстве метаданных вместо openai используется его имя.

**Уточнение UC02/UC04.** Для raw usage {"prompt_tokens":5,"completion_tokens":2,"total_tokens":7} ожидается /usage/nonCachedInputTokens = 5. Поля cacheReadInputTokens, cacheWriteInputTokens и reasoningTokens отсутствуют. В UC02.U1 reasoning_tokens расположен на верхнем уровне raw usage, nonCachedInputTokens соответственно 7 и 96. Для UC02.U4 требуется полное JSON-равенство /usage/providerMetadata объекту {"deepseek":{"prompt_tokens":5,"completion_tokens":2,"total_tokens":7}}. Для reasoning part отдельно требуется полное равенство его providerMetadata объекту {"deepseek":{"reasoningField":"reasoning_content"}}.
