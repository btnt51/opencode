# Исполнителю 6-009 v1.2

Сейчас выполнить только этот атом в общем продуктовом дереве rust/target/seq-refactor-worktree на ветке epic-six. Менять только необходимые файлы rust/bridge-host/ и rust/cli/src/agent.rs. Сохранить чужие правки. Не редактировать тесты, эталоны, задания, журналы и дерево зависимостей. Проверки и сборки выполняет координатор.

К. В ревизии 0cb1d0f04eade50562487292f53f5146cb07734d (2.3.2) packages/core/src/plugin/module.ts и packages/plugin/src/host.ts различают каталог и прямой файл. Учесть выбор имени пакета при наличии exports, включая отличие установленной версии Host.resolve. Сейчас абсолютный путь непосредственно импортируется, agent допускает только файл. Сохранить текущие прямые файлы, npm и активацию. Наблюдение изменений, reload, ошибки зависимостей и расширение жизненного цикла относятся к другим атомам.

Н. Исходный свидетель M0.26 из sentinel в opaque-inputs.tar и историческое разрешение Host.resolve M0.53 относятся к прежней версии. Дополнительные каталоги проверяют правила 2.3.2. Новый запуск Original не нужен.

## Публичный контракт 6-009 / M5.08.r02 v1.2

Linux ARM64. Абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST и OPENCODE_TEST_LOCAL_FIXTURE_ROOT предоставляет окружение. Последний указывает на каталог /sandbox/fixtures с тремя подкаталогами только для чтения. Каталог /sandbox/markers изолирован. Workspace, TMPDIR и новую БД создавать во временном профиле. Внешний реестр, личные настройки, учётные данные, LLM и запросы к моделям исключены.

**L01.** Основной локальный вход — /sandbox/fixtures/j. В package.json имя fixture-javascript, версия 1.0.0, type module и экспорт ./server в ./server.js. Сверить SHA-256 обычных файлов.

```text
j/package.json 7174768a48e264f36b4843ebf4821d69394b5ca3fe3fe2438d1d3ebaa762425f
j/server.js    67d5956a2bcf29a081e2f75e1c9f4565f71db33f93396d5d885ad3607b03f18e
```

**L02.** Четыре входа запускать отдельно, с отсутствующими до запуска метками j.json и registry.json.

1. Каталог j.
2. Прямой файл j/server.js.
3. Каталог exports. В манифесте заданы exports `{".":"./index.js","./server":"./selected.js"}`. Файл selected.js идентичен j/server.js, файлы server.js и index.js содержат другой плагин из проверенного пакета 1.0.0.
4. Каталог fallback. В манифесте нет exports. Файл server.js идентичен j/server.js, в index.js тот же другой плагин.

В обоих дополнительных манифестах сохраняются имя, версия и type. SHA-256 другого плагина — 867d75d38eb39fa870486cd45961193dbd652c1d55e9a32a16df10c2cf43fbd5. Во всех четырёх случаях через bridge появляется только /sandbox/markers/j.json с семантическим JSON `{"id":"fixture.javascript","revision":"a","options":{}}`. Файл /sandbox/markers/registry.json отсутствует. Проверить неизменность входных файлов. Отдельно координатор запускает существующую проверку npm 6-008 с прежними ожиданиями.

**L03.** Запустить bridge и обменяться строками JSONL, подставляя абсолютный существующий рабочий каталог и каждый из четырёх входов.

```text
$OPENCODE_RUST_BIN bridge --bun "$OPENCODE_BUN" --host "$OPENCODE_BRIDGE_HOST"
```

```jsonl
{"id":1,"op":"open","mode":"promise","directory":"ABS_WORKSPACE","plugins":["ABS_TARGET"]}
{"id":1,"ok":true,"result":{"mode":"promise"}}
{"id":2,"op":"close"}
{"id":2,"ok":true,"result":null}
```

Открытие и метка за 60 секунд. После проверки регистрации отправить close. В течение отдельных 5 секунд проверить ответ, exit 0, завершение дочерних процессов и удаление обнаруженных корней opencode-rust-bridge-* в приватном TMPDIR. Сам TMPDIR может содержать другие каталоги. Собственное временное окружение и собственные метки очищать в finally.

**L04.** В отдельном пустом профиле для каждого входа запустить

```text
$OPENCODE_RUST_BIN agent --db "$ABS_DB_FILE" --directory "$ABS_WORKSPACE" --base-url http://127.0.0.1:49376 --model fixture-unused --bun "$OPENCODE_BUN" --host "$OPENCODE_BRIDGE_HOST" --plugin-mode promise --plugin "$ABS_TARGET"
```

В течение 70 секунд ожидать `{"event":"ready","protocol":"m2a/2"}`. Передать `{"id":1,"op":"close"}`, ожидать `{"id":1,"ok":true,"result":null}` и exit 0. Не создавать сессию, не отправлять prompt. Проверяется приём аргумента, активацию и метку здесь не требовать.
