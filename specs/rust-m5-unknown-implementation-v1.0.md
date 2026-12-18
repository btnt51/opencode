# Реализация 6-056 / M5.01.r04 v1.0

Неизвестные provider/model дают соответствующие публичные ошибки без непредусмотренных изменений, dispatch или fallback. Зависимости 6-001/024/043 и M4. Эталон 2.3.2 и specs/evidence/rust-m5/6-056/.

**UM01. Профиль.** Переиспользовать model-selection на Linux ARM64. Два loopback provider A/B, третий CLI-decoy. Конфигурация только во внешнем OPENCODE_CONFIG. ROOT не переопределяет providers. Logical serve, OpenAI Chat, tool-policy none, max-steps 4, instructions v2/EMPTY_DIR, TUI on.

**UM02. Stateless API.** Реализовать существующие публичные операции, исключить таблицы ответов. GET /api/provider/{ID} возвращает Location envelope и полные данные либо точный 404 ProviderNotFoundError. POST /api/experimental/generate/text и /api/experimental/generate для неизвестного provider и неизвестной модели известного provider дают точные 404 ModelNotFoundError без TCP. Положительная text generation действительно вызывает выбранную A и возвращает её текст. Оба пути используют одинаковый реальный механизм выбора и генерации, общую базовую конфигурацию, M4 и обработку ошибок.

Stateless операции не создают и не изменяют публичные Session, messages, inbox, model selection или goal. Не использовать проектную конфигурацию для подмены базового маршрута.

**UM03. Сохранённый неизвестный выбор.** Четыре случая create/switch × missing provider/missing model. Синтаксически корректный неизвестный ref принимается при создании и выборе. Session сохраняет заданный ref, switch создаёт предусмотренное событие истории. Проверка доступности происходит при исполнении.

Принятый prompt 200 завершается provider.no-route с точным Model unavailable: P/M. SSE failed и V2 idle.failed соответствуют fixture. Нового assistant и провайдерского запроса нет, не выбирать fallback. User и ошибка ожидаемы, прежняя история сохраняется.

**UM04. Восстановление.** Штатный switch обратно на A, затем успешный prompt с прежним контекстом. Точные selected/failure/recovered Session и сообщения по всем полям публичной проекции, включая различие отсутствующего variant и default. Семь запросов A, ноль B/decoy. Conversations и wire model совпадают с fixture. Независимая stateless генерация с новым prompt/ответом также не меняет контрольную Session.

**UM05. Сохранность.** Сохранить config/files, каталог/default, контрольную Session и чужие записи. Ошибки не раскрывают секреты. Сохранить M4, MS04 и технический профиль без configured providers. Не переносить поведение неизвестного configured ref на CLI rust-fallback. Штатный close ≤10 с, exit 0/EOF, реальный bridge-профиль исчезает до уборки.

Менять rust/cli/src/** и необходимые сопряжения rust/bridge-host/**. Без runtime-зависимости от evidence, новых diagnostic API или постоянной Session для stateless генерации. Malformed input, variants, deprecated IDs и другие generation media исключены. Тесты принадлежат тестеру. Форматировать только свои изменения. Сборку и проверки выполняет координатор.

## Публичный контракт 6-056 / M5.01.r04 v1.0

Новые файлы только rust/e2e/tests/model-unknown/. Можно импортировать неизменённый публичный драйвер tests/model-selection.

**UM01. Входы.** Абсолютный OPENCODE_TEST_UNKNOWN, SHA-256 a4073dbad023a5326614f22c867ddfbebaecf8cfd732e02773764deb4c8a47ee.

Собственные ROOT/DB/HOME/XDG/TMPDIR. Внешний OPENCODE_CONFIG содержит fixture.config с заменой URL_A и URL_B на адреса своих локальных приёмников с /v1. ROOT/opencode.json содержит {}. Третий приёмник обслуживает CLI.

```text
BIN serve --port 0 --db DB --directory ROOT --base-url DECOY_V1_URL --model cli-decoy --bun BUN --host HOST --tui-compat on --model-route openai-chat --tool-policy none --max-steps 4 --step-accounting logical --instructions v2 --instruction-config EMPTY_DIR
```

BIN, BUN, HOST из OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST. Пути абсолютные, EMPTY_DIR существует. Ready 70 с, HTTP 10 с, исполнение 35 с. /api/* с Basic opencode:TOKEN без Origin. TOKEN задан в OPENCODE_RUST_HTTP_TOKEN. Location-scoped чтения используют query location[directory]=ROOT. Подписаться на /api/event до операций. Ответы модели как в model-selection, текстовый SSE, stop, [DONE].

**UM02. Прямые обращения.** Создать контрольную Session A и сохранить её полные Session/messages/inbox. Выполнить direct последовательно, сравнивая status и все поля response. GET известного provider имеет envelope {location:{directory:ROOT},data:EXPECTED}. Ошибки возвращают прямые JSON-объекты fixture. Generate принимает точный input без Location query и использует внешний базовый config.

Четыре неизвестных stateless запроса не вызывают TCP. Положительный POST /api/experimental/generate/text вызывает A с wire-a, HTTP 200 возвращает {"data":{"text":"RESULT_A_1"}}. Контрольная Session и её сообщения/inbox неизменны после всех direct операций.

**UM03. Четыре Session.** Для каждого case POST /api/session с {"id":"SID","title":"CASE.name","agent":"fixture-default","location":{"directory":"ROOT"},"model":REF_OBJECT}. Подставить объект CASE.model для create, A-ref для switch. HTTP 200, data.id равен SID.

Для switch сначала выполнить initial, затем POST /api/session/SID/model с {"model":CASE.model} даёт 204 с пустым телом. Для исполнения POST /api/session/SID/prompt с {"id":"UNIQUE_ITEM","text":"PHASE.text","resume":true} даёт 200 и data.id равен заданному id.

Сравнить selected/failure с fixture. Failed prompt не вызывает ни одного приёмника. SSE terminal и V2 idle.error точны, assistant не добавляется. После завершения GET V2 messages возвращает 200. Прежние сообщения не меняются.

**UM04. Возврат.** POST model с {"model":{"providerID":"fixture-a","id":"alias-a"}} даёт 204. Выполнить recovered prompt. Сравнить Session, полную проекцию messages и настоящий provider conversation. Всего семь запросов A по fixture.requests, ноль B/decoy. Сравнивать сообщения модели без system, историю по полям type, text, model, previous, agent, content, finish, error, outcome, включая отсутствие полей. Строго различать JSON-типы. Динамические служебные ID/time не сравнивать с примером.

После основного сценария дополнительно вызвать stateless text generation с уникальным prompt и другим ответом собственной модели. Response содержит именно новый ответ, контрольная Session остаётся неизменной. Этот дополнительный запрос учитывать отдельно от семи основных.

**UM05. Завершение.** Читать SSE до EOF. Сохранить config/files, каталог/default и контрольную Session. Прежний M2 close с Bearer ≤10 с, exit 0/EOF. Профиль bridge исчезает до уборки. Приёмники останавливать после продукта. M4/MS-регрессии повторяет координатор.

Из продуктового rust/e2e выполнить

```bash
PYTHONPATH=tests/model-selection python3 -m unittest discover -s tests/model-unknown -p 'test_*.py' -v
```
