# Реализация 6-024 v1.1

Общее дополнение имеет приоритет над прежним требованием неизменности C04 в v1.0. Производственные пути и все прочие условия прежние. Исполнителю не изменять тесты. Наблюдение specs/evidence/rust-m5/6-024/variants.json.gz с SHA-256 e350b63015932f41582d4bbde633a485bf04d816dbf9ae66bcda9d973c243036 подтверждает один ранний документ Responses и итоговый Chat двух документов. Распространение на остальные префиксы следует из закреплённых config/plugin/provider и variant. Собственные variants и reasoning у этих моделей не заданы.

### MC05 и прежнее ожидание C04

Все входы и утверждения сохранены за одним исключением. Вместо пустого alias.variants сравнить точный массив объектов. Для @opencode/ai/providers/openai/responses ожидаются none, minimal, low, medium, high, xhigh именно в таком порядке. Каждому E соответствует ровно

```json
{"id":"E","settings":{"reasoningEffort":"E","reasoningSummary":"auto","include":["reasoning.encrypted_content"]}}
```

Для @opencode/ai/providers/openai/chat ожидаются low, medium, high. Каждому E соответствует ровно

```json
{"id":"E","settings":{"reasoningEffort":"E"}}
```

Подставить значение E в обе строки. Последний источник 0, 2, 4, 6 или 8 даёт шесть Responses-вариантов, 1, 3, 5 или 7 — три Chat-варианта. Отсутствие type и releaseDate этого не меняет. Технический профиль MC05 без providers по-прежнему ожидает пустые variants.

### Уточнение MC02 и MC04

При входе "cost":[{"input":0.125,"output":0.375}] ожидать "cost":[{"input":0.125,"output":0.375,"cache":{"read":0,"write":0}}]. Поле tier отсутствует. В MC02 true отлично от 1, false от 0, значения 1 и 1.0 численно равны. При расхождении указать путь запроса, identity записи, JSON Pointer, ожидаемые и фактические тип и значение, для массивов длины и первый отличающийся индекс, для объектов отсутствующие и лишние ключи. Полные ответы и внутренние трассировки не выводить.

## Сохранённое задание v1.0

# Реализация 6-024 v1.0

Изменять только rust/target/seq-refactor-worktree/rust/cli/src. Не править тесты, брифы и настройки. Сохранить чужие изменения. Выполнить rustfmt затронутых файлов. Проверки проводит координатор. При первом сбое остановиться и сообщить.

Реализовать MC01–MC05. Нельзя встраивать HTTP-ответы, их количества, ID профиля или тестовые признаки в продукт. Источник 2.3.2 — 0cb1d0f04eade50562487292f53f5146cb07734d. См. packages/core/src/{models-dev,provider,model,variant}.ts, config/plugin/provider.ts, plugin/models-dev.ts, plugin/provider/opencode.ts, protocol/handlers provider/model и схемы. Обработчики возвращают доступные записи. Учитывать integrationID/activation, автоматически доступный без ключей opencode, тип и режимы, наследование полей, compatibility, стоимость, варианты по маршруту и порядок по выпуску. Обрабатывать произвольные допустимые ID. Не показывать все определения на свежем профиле. Запросы к моделям, аутентификация, M5.01.r03/r04 за рамками.

Разрешена таблица всего ModelsDev.decodeSnapshot от закреплённого снимка в cli/src рядом с Rust-модулем, с полными определениями и environment. Координатор обеспечивает воспроизводимое получение, фиксацию исходников и хешей. В runtime не обращаться к evidence и TypeScript Core. На Rust применить конфигурацию, доступность, signed-out opencode, фильтры и вычисление вариантов новых моделей. Проверки охватывают новый публичный suite, неизменённые 14 provider-config, отдельный контроль MC05 и обязательные регрессии.

## Публичный контракт 6-024 / M5.01.r02 v1.0

**MC01.** Безопасная эталонная fixture specs/evidence/rust-m5/6-024/public.json.gz, SHA-256 78ccff673ecdcb2477e29a4afcfba7884f20a5e34afdc64de2c2deada55a1eca, имеет вид {version,config,responses:[{path,status,body:{location:{directory:"$ROOT"},data}}]}. Свежие HOME/XDG/TMPDIR/DB и проект ROOT. Записать ROOT/opencode.json из config. Оставить штатные плагины и политики, не задавать OPENCODE_DISABLE_FREE_MODELS. Исключить реальные provider/login env и credentials.

```text
BIN serve --db ABS_DB --directory ROOT --base-url http://127.0.0.1:PORT/v1 --model fixture-default --bun BUN --host HOST --port 0 --tool-policy none --timeout-ms 15000 --max-steps 1 --tui-compat on
```

Контролируемый loopback адрес не должен получить модельных запросов. OPENCODE_RUST_HTTP_TOKEN — синтетический TOKEN. Готовность {event:"ready",url:URL} за 70 с. Для /api/* использовать Basic base64(opencode:TOKEN).

Семь GET из fixture дают HTTP 200.

| Путь | Число записей |
|---|---:|
| /api/provider | 3 |
| /api/model | 28 |
| /api/model?types=chat | 28 |
| /api/model?types=image | 1 |
| /api/model?types=decision | 2 |
| /api/model?types=chat&types=image&types=decision | 31 |
| /api/model?types=chat&types=chat | 28 |

Допустим клиентский опрос до согласованного снимка в общем окне до 10 с после ready. Каждый итоговый ответ содержит полный массив. Объединять частичные ответы нельзя.

**MC02.** Заменить только body.location.directory со значением "$ROOT" на ROOT. Сравнить полные JSON bodies, включая все поля, JSON-типы, отсутствие необязательных полей и порядок вложенных массивов. Порядок ключей объектов не значим. Числа сравниваются как JSON numbers, отсутствие отличается от null. Проверить точное множество записей без дублей по id провайдера и паре (providerID,id) модели. В Provider.Info нет models, сохранить integrationID, canonical, activation, package, compatibility/settings/headers/body. Единственный apiKey в fixture — публичное значение "public". Model.Info проверяется целиком, включая id и modelID, type/family/name, package/canonical, compatibility, поля запросов, capabilities/freeform, variants, released, costs/cache/tier, status/enabled и limits.

**MC03.** Без types возвращается enabled chat. chat-disabled отсутствует. Комбинация типов группируется по первому появлению, повтор типа не дублирует записи. Внутри типа сохраняется эталонный порядок. У chat-new варианты low/medium/high, у chat-old — precise.

**MC04.** Во втором свежем профиле из fixture переименовать fixture-catalog и его chat-new в собственные уникальные ID. У переименованной модели явно задать modelID, новое имя, releaseDate "2030-01-01" и свою стоимость. Проверить соответствующие identity/name/time/cost, сохранение остальных metadata и вариантов. Новая модель становится первой в chat. Остальные штатные записи сохраняются. Старые переименованные identity отсутствуют, численности не меняются. Ожидания изменений задаёт вход.

**MC05.** Отдельно повторить профиль 6-001 без config providers, с явным техническим --model. Прежняя техническая Rust-модель сохраняется. Оставить C01–C17 неизменными. Файлы конфигурации сохраняются побайтно. Закрыть через POST /experimental/m2/command с Bearer TOKEN и {"id":"close","op":"close"}. Ожидать {"id":"close","ok":true,"result":null} и завершение за 10 с до удаления своего sandbox.

### Уточнение прежнего входа MC05

В отдельном свежем профиле единственный ROOT/opencode.json содержит {}. Использовать аргументы MC01 с --model fixture. Оба GET с прежней Basic-авторизацией дают HTTP 200 и {location:{…},data:[…]} с location.directory равным ROOT. Ожидаемые массивы data для /api/model и /api/provider соответственно

```json
[{"id":"fixture","modelID":"fixture","providerID":"rust","name":"fixture (experimental text-only)","capabilities":{"tools":false,"input":["text"],"output":["text"]},"variants":[],"time":{"released":0},"cost":[],"status":"alpha","enabled":true,"limit":{"context":65536,"output":256}}]
```

```json
[{"id":"rust","name":"Experimental native text-only","activation":"enabled","package":"rust"}]
```

Loopback-провайдер не получает запросов. Закрытие по MC05. Этот технический режим отдельный от проверки штатного каталога Original.
