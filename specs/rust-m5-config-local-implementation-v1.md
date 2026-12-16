# Задание исполнителю v1.0, 6-001 / M5.01.r01.local-overlays

Единственный текущий результат M5.01.r01 — локальные источники, объединение настроек и значения по умолчанию. Выполнить только этот результат, вернуть его координатору для проверки перед следующим. Он даёт частичное покрытие 6-001.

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
