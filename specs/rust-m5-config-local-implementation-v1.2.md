## Публичный контракт v1.2 для 6-001, M5.01.r01

Сохранить C01–C05 и примеры v1.0. Для GET /api/* при serve --tui-compat on используется Authorization: Basic BASE64, где BASE64 кодирует UTF-8 строку opencode:TOKEN, TOKEN берётся из OPENCODE_RUST_HTTP_TOKEN. Не использовать Bearer на этих маршрутах. Разрешены дополнительные записи каталога. Сопоставлять по идентификаторам, включая providerID для модели. Не обращаться к моделям или внешним сервисам.

- **C06.** В provider settings задать {"timeout":100,"headerTimeout":false,"chunkTimeout":200,"transport":"http","tls":{"cert":"fixture-cert","key":"fixture-key","passphrase":"fixture-pass"},"compaction":{"type":"summary"},"cache":{"ttl":"5m"},"encoding":"gzip","custom":{"a":1}}. В model settings задать {"timeout":200,"headerTimeout":100,"chunkTimeout":false,"transport":"websocket","tls":{"cert":"model-cert","key":"model-key"},"encoding":"none","custom":{"b":2}}. Провайдер сохраняет свои значения. В модели нет timeout, headerTimeout, chunkTimeout, transport и tls. Результат {"compaction":{"type":"summary"},"cache":{"ttl":"5m"},"encoding":"none","custom":{"a":1,"b":2}}. Использовать только вымышленные значения TLS.
- **C07.** У провайдера settings.baseURL="http://127.0.0.1:19001/v1", модели inherited={} и explicit с собственным settings.baseURL="http://127.0.0.1:19002/v1". У первой модели и провайдера адрес 19001, у второй 19002.
- **C08.** Ранний документ содержит провайдера source с package="@opencode/ai/providers/openai/chat", settings.custom="early", models.base={}. Далее alias с canonical="source", name="Alias". Затем у source меняется custom на "late". Alias сохраняет canonical, имя, раннее значение и унаследованный package. Без models у alias нет моделей в каталоге. В отдельном запуске задать alias.models.base={}. Тогда у alias появляется модель base с providerID="alias" и custom="early".
- **C09.** Для собственного провайдера fixture проверить четыре варианта package. @opencode/ai/providers/openai/chat сохраняется. @opencode-ai/ai/providers/openai/chat становится @opencode/ai/providers/openai/chat. @ai-sdk/openai и aisdk:@ai-sdk/openai становятся @opencode/ai/providers/openai. В каждом случае задать {"settings":{"custom":7,"headers":{"X-Legacy":"yes","X-Shared":"legacy"},"extraBody":{"nested":{"a":1,"b":1}}},"headers":{"x-shared":"explicit"},"body":{"nested":{"b":2}}}. Провайдер и модель содержат settings.custom=7, поля settings.headers и settings.extraBody отсутствуют. Итоговые headers={"X-Legacy":"yes","x-shared":"explicit"}, body={"nested":{"a":1,"b":2}}. Сравнить ответы с исходными документами. Повторные запросы стабильны, файлы не меняются.

Указывать ровно один заголовок Authorization, опускать Origin и location query. В /api/config нормализованные документы для согласованных входов providers.fixture сохраняют исходные package, settings.headers и settings.extraBody. Побайтовое сравнение относится к файлам на диске.

## Сохранённая область v1.0

# Задание исполнителю v1.0, 6-001 / M5.01.r01.local-overlays

Результат C01–C05 внутри M5.01.r01 — локальные источники, объединение настроек и значения по умолчанию. Выполнить только этот результат, вернуть его координатору для проверки перед следующим. Он даёт частичное покрытие 6-001.

- **C01.** В режиме `serve --tui-compat on` загрузить локальную конфигурацию по возрастанию приоритета. Сначала глобальный каталог OPENCODE_CONFIG_DIR, явный файл OPENCODE_CONFIG, прямые файлы предков и рабочего каталога, существующие каталоги .opencode предков и проекта, затем OPENCODE_CONFIG_CONTENT. Предки раньше потомков, opencode.json раньше opencode.jsonc. Поддержать комментарии и завершающие запятые в JSONC. Пропускать синтаксически неверные документы.
- **C02.** GET /api/config, HTTP 200, массив отдельных документов с type=document, абсолютным path и собственным info (providers, model). У inline нет path. Запись type=directory с абсолютным path следует за документами глобального и каждого существующего каталога .opencode.
- **C03.** GET /api/provider и /api/provider/:providerID показывают последовательно применённые настройки собственного провайдера без canonical. Позднее непустое name, поздний package. Settings и body объединяются рекурсивно, массивы, скаляры и null заменяются. Имена headers регистронезависимы, сохраняются последние написание и значение. activation=enabled.
- **C04.** GET /api/model показывает пользовательские модели. Наследовать настройки, body и headers провайдера, затем применить собственные параметры модели. Проверяются свободные ключи settings. По умолчанию id=modelID, providerID, name=id, enabled=true, status=active, variants=[], time.released=0, cost=[], limit={context:200000,output:32000}, capabilities={tools:true,input:["text","image"],output:["text"]}. Явные name, modelID, limit заменяют defaults.
- **C05.** Использовать текущую location по --directory. API провайдеров и моделей возвращает {location,data}, списки в data, один провайдер объектом. Не менять файлы, не запускать запросы к моделям. Сохранить существующий режим без конфигурации.

## Карточка анализа

К. Вопрос о локальном приоритете и полях при совпадении имён разрешён закреплёнными исходниками 2.3.2 в ревизии 0cb1d0f04eade50562487292f53f5146cb07734d. Использовать git show для packages/core/src/config.ts, config/discovery.ts, config/plugin/provider.ts, model.ts, provider.ts, aisdk-native.ts, packages/schema/src/model.ts, packages/protocol/src/groups/{config,provider,model}.ts и packages/cli/src/server-process.ts. Последовательность источников и правила объединения детерминированы, новый Original не нужен. Результат Rust требует HTTP-проверки.

Писать только в rust/target/seq-refactor-worktree/rust/cli/src/ (main.rs, serve.rs, tui_api.rs и новый конфигурационный модуль), cli/Cargo.toml и rust/Cargo.lock при необходимости парсера. Рабочее дерево общее, сохранять чужие изменения. Не изменять тесты, задания и журнал. Сборку и проверки запускает координатор. Можно форматировать только свои изменения. Сообщить о готовности до запуска проверок.

За пределами результата остаются другие location, managed, system, MDM, remote и интеграции, обновление, подстановки, legacy, canonical, учётные данные, каталог и выбор модели, отправка запроса. Для исторических 43 фабрик и обёрток требуется отдельная сверка применимости и специфичных defaults в том же бюджете.

## Уточнение v1.0 к C01–C05

Аргумент --db задаёт абсолютный путь к файлу SQLite в существующем временном каталоге. В профиле serve указывать --tool-policy none --timeout-ms 15000 --max-steps 1.

Ранний документ
```json
{"providers":{"fixture":{"name":"Fixture","package":"@opencode/ai/providers/openai/responses","settings":{"nested":{"a":1,"b":1},"items":[1]},"headers":{"X-Mode":"early"},"body":{"nested":{"a":1,"b":1}},"models":{"alias":{"modelID":"wire-model","limit":{"context":4096}}}}}}
```

Поздний документ
```json
{"providers":{"fixture":{"settings":{"nested":{"b":2},"items":[2]},"headers":{"x-mode":"late"},"body":{"nested":{"b":2}},"models":{"alias":{"settings":{"nested":{"b":3}},"body":{"nested":{"b":3}}}}}}}
```

Пример порядка при одном документе каждого источника. Глобальный document → глобальный directory → explicit document → прямые документы предка и проекта → document предка в .opencode → его directory → document проекта в .opencode → его directory → inline document без path. Для каждого файла проверить собственные path и info. Неверный документ должен иметь обнаруживаемое имя, например opencode.jsonc.

В ответах поля package, settings, body, headers лежат непосредственно на провайдере и модели. У fixture в settings и body nested={a:1,b:2}, у модели nested={a:1,b:3}. Оба наследуют items=[2], headers={"x-mode":"late"} и package. В модели id="alias", modelID="wire-model", name="alias", limit={context:4096,output:32000} без input. Переопределения модели не меняют провайдера. Дополнительные записи каталога разрешены. Повторные GET стабильны. Сохранить байты всех файлов конфигурации до запуска и сравнить после запросов и завершения. Временная база может измениться.

## Пример приоритета C01–C05

При рекурсивном объединении {"old":true} и {} остаётся {"old":true}. Поздний пустой массив полностью заменяет ранний массив.

Вместо произвольного ключа marker у каждого документа использовать валидные providers.fixture.name="Source-N", package и models.alias.headers={"X-Source":"N","X-Only-N":"N"}. Чередовать package @opencode/ai/providers/openai/chat и @opencode/ai/providers/openai/responses. Остальные поля исходного примера сохраняются. У каждого документа свои name, package и headers. В итоговом провайдере и модели побеждает последний применимый источник, все независимые X-Only-N сохраняются. Проверить порядок по префиксам цепочки от глобального до inline, задавая документы до запуска. В ответах provider и model location.directory совпадает с абсолютным --directory.

## Сверка C06–C09

К. В той же версии использовать packages/core/src/config/plugin/provider.ts (overlayProvider, явный обход item.models), provider.ts (пустая начальная карта моделей, settings и package), aisdk-native.ts (packageName, PACKAGES, rewrite, options), схемы provider и model. Не вводить диагностические маршруты. В этой итерации исполнить C01–C09 в прежних продуктивных путях. Хранить снимок source на момент применения canonical. Сверка всех применимых правил отдельных фабрик и замена предыдущего URL встроенной модели остаются в M5.01.r01. Заголовки авторизации существующего сервера не менять.

## Дополнительные примеры C01, C04 и C09

В providers.fixture.settings.custom допустимы [1,] и {"key":1,}, результаты [1] и {"key":1}. Са́ми по себе пустые позиции [,] и {,} недопустимы. Весь неверный документ пропускается, в /api/config его нет, поля из него не влияют на провайдера.

Для @opencode/ai/providers/openai/chat проверить приоритет provider.headers/body → model.settings.headers/extraBody → собственные model.headers/body на примере
```json
{"providers":{"fixture":{"package":"@opencode/ai/providers/openai/chat","headers":{"X-Shared":"provider","X-Provider":"yes"},"body":{"nested":{"provider":1,"shared":"provider"}},"models":{"alias":{"settings":{"headers":{"X-Shared":"mapped","X-Mapped":"yes"},"extraBody":{"nested":{"mapped":1,"shared":"mapped"}}},"headers":{"x-shared":"explicit"},"body":{"nested":{"explicit":1,"shared":"explicit"}}}}}}}
```
Модель получает headers={"X-Provider":"yes","X-Mapped":"yes","x-shared":"explicit"} и body={"nested":{"provider":1,"mapped":1,"explicit":1,"shared":"explicit"}}. Без собственных model.headers/body получаются X-Shared="mapped" и nested.shared="mapped" с сохранением полей провайдера. В модели нет settings.headers и settings.extraBody. Провайдер сохраняет исходные значения. В /api/config видны собственные поля документа.
