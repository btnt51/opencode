# Исполнителю 6-013 v1.1

Выполнить только этот атом в общем продуктовом дереве rust/target/seq-refactor-worktree ветки epic-six. Сохранять чужие изменения. Разрешены необходимые файлы rust/cli/src/agent*, Rust storage и bridge в rust/cli/src/ и rust/bridge-host/. Тесты, входы, рабочее дерево зависимостей, задания и журнал не редактировать. Проверки за координатором.

К. Ревизия 0cb1d0f04eade50562487292f53f5146cb07734d (2.3.2), packages/plugin/src/{promise,effect}/storage.ts, packages/core/src/plugin/host.ts и kv.ts. Реальный ctx.storage передать Rust через обратный RPC, глобальный в рамках продуктовой БД KV с namespace по pluginID. M3 владеет БД. Сохранить публичные M1c, M3, отдельное временное хранилище M1c и режимы bridge. Не наследовать M1c-обёртки ревизий, лимит 64 ключей или привязку к instance. Не добавлять CLI/API для тестирования.

Н. M0.53 runtime26 проверяет операции на созданных контекстах. Выполнение загруженных плагинов и отсутствие открытий продуктовой БД хостом проверяем на Rust. Новый Original не нужен.

## Публичный контракт 6-013 / M5.12.r01 v1.1

**S01.** Linux ARM64, чистый HOME, XDG и TMPDIR. Предоставлены абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST, OPENCODE_TEST_PLUGIN_ROOT и OPENCODE_TEST_EFFECT_ROOT. Последние два можно подключить символическими ссылками в node_modules/@opencode/plugin и node_modules/effect рядом с копиями плагинов. Координатор предоставляет изолированный /sandbox/markers. В новом временном каталоге создать workspace. Уникальный файл БД m5-storage-SESSION.sqlite выделить на весь запуск. Его абсолютный путь координатор получает из аргументов запуска.

```text
$OPENCODE_RUST_BIN agent --db "$ABS_DB_FILE" --directory "$ABS_WORKSPACE" --base-url "$LOOPBACK_URL" --model fixture-unused --bun "$OPENCODE_BUN" --host "$OPENCODE_BRIDGE_HOST"
```

Ожидать `{"event":"ready","protocol":"m2a/2"}` до 70 секунд. Для каждого выбора подставить отдельные ID и путь. Запросы JSONL

```jsonl
{"id":1,"op":"session.create","sessionID":"s1","plugins":{"mode":"promise","paths":["ABS_FIXTURE"]}}
{"id":2,"op":"session.prompt","sessionID":"s1","itemID":"i1","text":"storage"}
```

Успешные ответы с исходным id, ok true и result соответственно `{"sessionID":"s1"}` и `{"sessionID":"s1","itemID":"i1"}`. Дождаться execution.completed для этой сессии и запроса. В тесте HTTP-сервер только на loopback, /chat/completions, 200 text/event-stream

```text
data: {"choices":[{"index":0,"delta":{"content":"ok"},"finish_reason":null}]}

data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}

data: [DONE]

```

**S02.** Публичный Promise Plugin.define из @opencode/plugin использует async setup(ctx) и await ctx.storage. Effect Plugin из @opencode/plugin/effect и Effect из effect используют effect(ctx) и yield* ctx.storage. get возвращает JSON либо undefined, set и remove возвращают void. Для JSONL-метки через appendFile из node:fs/promises явно различить {present:false} и {present:true,value:...}.

**S03.** До запуска закрепить SHA-256 файлов, затем использовать их без изменений. В одном процессе последовательно активировать четыре выбора в отдельных сессиях.

1. Promise с общим ID плагина.
2. Побайтовая копия того же Promise по другому пути.
3. Effect с тем же общим ID.
4. Effect с другим ID.

При каждом запуске плагина прочитать shared, затем проверить отсутствующий ключ. Записать в probe объект `{"text":"ключ","items":[1,true,null],"nested":{"ok":false}}`, прочитать, перезаписать null, прочитать, удалить и прочитать снова. Наконец записать объект в shared. Публичная метка сохраняет прочитанные значения и признак void каждого set/remove. Проверить четыре результата и неизменность файлов. Для 1 и 4 shared сначала отсутствует, для 2 и 3 равен точному объекту. Удалённый probe отсутствует.

**S04.** Координатор отдельно наблюдает все открытия БД, -wal, -shm, -journal процессами в течение всего прогона. Rust открывает основной файл. У JS host ноль попыток открытия, включая неуспешные. Чтение таблиц, прямая попытка доступа плагина и анализ внутреннего состояния в тестах исключены.

**S05.** Передать `{"id":"close","op":"close"}`, ожидать успешный null и exit 0. Закрыть сервер и очистить свои ресурсы в finally. Без внешних сервисов и реальных учётных данных. Scan, ревизии, перезапуск и активная проверка запрета прямого доступа выполняются отдельно.

### Уточнение S01–S03

Режимы plugins.mode по порядку — promise, promise, effect, effect. Активации выполнять последовательно. После создания сессии, prompt и соответствующего завершения проверить очередную строку результатов. Событие `{"event":"execution.completed","sessionID":"s1","itemID":"i1","steps":1}` сопоставляется по верхнеуровневым sessionID и itemID. Ответы сопоставляются по id. Из буфера JSONL читать полные строки по порядку, сохранять остаток и ещё не использованные события и ответы.

Фикстуры через appendFile пишут в /sandbox/markers/storage.jsonl. Пользовательские переменные окружения для этого не нужны. Закрепить SHA-256 до первого выполнения. После фиксации байты не менять. Сверить с оригиналами реально загружаемые файлы всех четырёх вариантов до и после запуска. Для каждой активации требуется полная строка JSONL, общее число строк четыре. Проверки начального shared и результатов всех операций сохраняются.
