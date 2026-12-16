# Дополнение v1.4 к заданиям 6-001 / M5.01.r01

Сохранить C01–C14 с последними уточнениями. Сравнивать именованные записи и указанные поля. Использовать обычный встроенный каталог продукта в чистом профиле, без тестовой подмены каталога и без вызовов модели. Предыдущий способ запуска, HTTP Basic, команды проверок и границы работы с тестами сохранены.

**Поправка C14.** У модели Converse непустой вычисленный body целиком заменяет settings.extraBody, включая неконфликтующие поля. Затем собственный body модели накладывается рекурсивно. Пример для modelID=anthropic.claude-fixture. При settings={"extraBody":{"extra":1},"additionalModelRequestFields":{"computed":1}} и body={"own":1,"additionalModelRequestFields":{"own":2}} модель получает {"own":1,"additionalModelRequestFields":{"computed":1,"own":2}} без extra. При удалении settings.additionalModelRequestFields и отсутствии прочих вычисляемых полей результат {"extra":1,"own":1,"additionalModelRequestFields":{"own":2}}. Вычисленный body есть при непустых дополнительных полях либо заданном допустимом serviceTier.

**C15.** Для {"providers":{"cohere":{"name":"Configured Cohere"}}} в ответе /api/provider есть провайдер cohere с заданным именем. В /api/model сохраняется встроенная модель с полями {"id":"north-mini-code-1-0","modelID":"north-mini-code-1-0","providerID":"cohere","name":"North Mini Code","package":"@opencode/ai/providers/cohere/chat","settings":{"baseURL":"https://api.cohere.ai/compatibility/v1"},"limit":{"context":256000,"output":64000}}. Разрешены дополнительные поля.

**C16.** Отдельно задать {"providers":{"cohere":{"settings":{"baseURL":"http://127.0.0.1:19001/v1"}}}}. У той же модели адрес заменяется адресом провайдера, остальные поля C15 сохраняются. Затем в новом профиле дополнить cohere полем "models":{"north-mini-code-1-0":{"settings":{"baseURL":"http://127.0.0.1:19002/v1"},"limit":{"output":1234}}}. Адрес модели теперь 19002, у провайдера остаётся 19001. limit={context:256000,output:1234}, имя прежнее.

**C17.** Для {"providers":{"fixture-cohere-alias":{"canonical":"cohere","name":"Alias","models":{"north-alias":{"modelID":"north-mini-code-1-0","limit":{"output":1234}}}}}} модель fixture-cohere-alias/north-alias имеет id=north-alias, providerID=fixture-cohere-alias, modelID=north-mini-code-1-0, имя North Mini Code, package и baseURL из C15, limit={context:256000,output:1234}. Сохраняется исходная модель. Не требовать копирования остальных моделей. Повторные GET стабильны, файлы не изменяются, документы /api/config не получают значения каталога.
# Публичное приложение v1.3 к 6-001, M5.01.r01

Сохранить C01–C09 v1.2 и все примеры. Использовать прежние GET с Basic, без выполнения моделей, сети за пределами loopback и установки пакетов. Проверять отдельно собственные документы /api/config и итоговые package, settings, headers и body провайдера и модели. Указывать явные модели. Наличие записи в этом списке не доказывает фактическую загрузку.

В этом приложении N(x) означает @opencode/ai/providers/x. Имена встроенных пакетов перечислены в specs/rust-m5-config-public-packages-v1.3.json.

**C10.** Для собственного провайдера с обычным ID обе формы SDK-имени, с префиксом aisdk: и без, отображаются в N(x). У @ai-sdk/amazon-bedrock, anthropic, cerebras, cohere, deepinfra, google, google-vertex, groq, mistral, openai, openai-compatible, togetherai, xai значение x совпадает с именем после @ai-sdk/. Для @ai-sdk/alibaba, @ai-sdk/azure, @ai-sdk/google-vertex/anthropic и @ai-sdk/gateway использовать alibaba/chat, azure/responses, google-vertex/messages и vercel-ai-gateway. Для @openrouter/ai-sdk-provider, ai-gateway-provider и venice-ai-sdk-provider использовать openrouter, cloudflare-ai-gateway и venice.

**C11.** Сначала учитывать точный provider ID. Для входов @ai-sdk/openai-compatible, @ai-sdk/anthropic и @ai-sdk/openai тройки результатов равны N(T/chat), N(T/messages) и N(T/responses).

- T=alibaba для alibaba, alibaba-cn, alibaba-coding-plan, alibaba-coding-plan-cn, alibaba-token-plan, alibaba-token-plan-cn.
- T=moonshot для kimi-for-coding, moonshotai, moonshotai-cn.
- T=meta для meta. T=minimax для minimax, minimax-cn, minimax-coding-plan, minimax-cn-coding-plan.
- T=zai-coding-plan для zai-coding-plan, zhipuai-coding-plan.

Для @ai-sdk/openai-compatible остальные замены по ID внутри N(x) следующие. baseten → baseten, cohere → cohere/chat, cloudflare-workers-ai → cloudflare-workers-ai, deepseek → deepseek, digitalocean → digitalocean, fireworks-ai → fireworks, google-vertex → google-vertex/chat, zai и zhipuai → zai/chat. У google-vertex для @ai-sdk/mistral использовать google-vertex/mistral. У cloudflare-ai-gateway все три входа и ai-gateway-provider дают cloudflare-ai-gateway.

Для Azure SDK, N(azure) и N(azure/responses) при settings.useCompletionUrls=true выбрать N(azure/chat). Для aisdk:@ai-sdk/amazon-bedrock/mantle, N(amazon-bedrock/mantle) и N(amazon-bedrock-mantle) провайдер получает N(amazon-bedrock/mantle). У модели добавить /messages для modelID с anthropic., иначе /chat при gpt-oss, иначе /responses. Прежние имена N(google-vertex-S) заменяются на N(google-vertex/S) для chat, responses, interactions, mistral. Сохранять текущие встроенные пути с учётом специальных правил. Предыдущий npm scope @opencode-ai/ai/ переводить для распознанных путей.

**C12.** При отсутствии отображения сохранять исходную строку и опции. Проверить @fixture/unknown, aisdk:@fixture/unknown, N(not-a-builtin), @opencode-ai/ai/providers/not-a-builtin, aisdk:@opencode/ai/providers/openai/chat. Поля headers и extraBody остаются внутри settings.

**C13.** На распознанных пакетах применять C09, снимать из settings useCompletionUrls, appName, appUrl, api_keys, compatibility. У OpenRouter appName даёт X-OpenRouter-Title, appUrl даёт HTTP-Referer, непустой api_keys даёт JSON-строку X-Provider-API-Keys. Заголовки из settings и затем явные перекрывают эти значения. При переводе в N(openai-compatible) с невстроенного имени и заданных settings добавить settings.provider с canonical либо ID. Отсутствие settings не превращать в null или объект.

У fixture-openrouter с package=@openrouter/ai-sdk-provider задать appName=Provider и appUrl=https://provider.fixture.invalid. Модель mapped задаёт appName=Model, appUrl=https://model.fixture.invalid, api_keys={"fixture":"synthetic"}. Результат — title Model, referer модели и X-Provider-API-Keys со строкой {"fixture":"synthetic"}. У модели explicit задать appName=Model, settings.headers.X-OpenRouter-Title=Settings, headers.x-openrouter-title=Explicit. Сохраняется только явное написание с Explicit и referer провайдера. Провайдер сохраняет Provider.

**C14.** У распознанных Bedrock package сохранить выбранный region, преобразовать endpoint в baseURL, подставить ${AWS_REGION}. Приоритет baseURL над endpoint, region над credentials.region, apiKey над bearerToken. Из settings убрать bearerToken, endpoint, credentials, credentialProvider, accessKeyId, secretAccessKey, sessionToken. При наличии пары accessKeyId и secretAccessKey во вложенных credentials либо непосредственно в settings собрать credentials с выбранным region и доступным sessionToken. Не переносить неполную пару. Только для модели N(amazon-bedrock), исключая Mantle, убрать из settings additionalModelRequestFields, reasoningConfig, anthropicBeta, serviceTier. Сохранить соответствующие значения в запросе согласно примерам. Вычисленный body заменяет extraBody целиком по уточнению v1.4, затем применяются собственные поля body. Параметры модели обрабатываются до наследования. Явный package модели приоритетнее package провайдера.

Провайдер fixture-bedrock имеет package=@ai-sdk/amazon-bedrock, settings={"region":"eu-west-1","endpoint":"https://provider.${AWS_REGION}.fixture.invalid"}. Итоговый package для него и моделей N(amazon-bedrock). Адрес https://provider.eu-west-1.fixture.invalid наследуется, даже если у модели только region=us-east-1. Модель own-endpoint с region=us-east-1 и endpoint=https://model.${AWS_REGION}.fixture.invalid получает https://model.us-east-1.fixture.invalid. Модель credentials задаёт region=ap-south-1, credentials={"accessKeyId":"fixture-access","secretAccessKey":"fixture-secret","sessionToken":"fixture-session","region":"us-west-2"} и bearerToken=fixture-bearer. Ожидаются credentials с region=ap-south-1, теми же тремя синтетическими полями и apiKey=fixture-bearer в settings.

Примеры моделей. В каждой reasoningConfig.maxReasoningEffort=high. Результаты ниже относятся к body.additionalModelRequestFields, если не указано другое.
- anthropic-enabled, modelID=anthropic.claude-fixture. В reasoningConfig type=enabled и budgetTokens=128. Задать additionalModelRequestFields={"keep":1,"anthropic_beta":["base"],"output_config":{"keep":1}}, anthropicBeta=["extra"] и serviceTier=priority. Получить {"keep":1,"anthropic_beta":["base","extra"],"output_config":{"keep":1,"effort":"high"}}, settings.thinking={"type":"enabled","budgetTokens":128} и body.serviceTier={"type":"priority"}.
- anthropic-adaptive с тем же modelID и reasoningConfig.type=adaptive, display=summarized получает {"thinking":{"type":"adaptive","display":"summarized"},"output_config":{"effort":"high"}}.
- openai-harmony с modelID=openai.gpt-oss-fixture получает {"reasoning_effort":"high"}. openai-responses с modelID=openai.gpt-5.6-fixture получает {"reasoning":{"effort":"high"}}.
- other-reasoning с modelID=fixture.other, type=enabled, budgetTokens=256 получает {"reasoningConfig":{"type":"enabled","budgetTokens":256,"maxReasoningEffort":"high"}}.

Разрешено объединять независимые ID и модели в одном запуске. Разделять конфликтующие значения одного ID. Искать записи по паре providerID и id, проверять собственные значения документов и неизменность файлов. Для synthetic apiKey, api_keys и credentials использовать только указанные тестовые значения в отдельном профиле.
## Уточнение v1.3.1

C11. Запись @ai-sdk/amazon-bedrock/mantle без префикса aisdk: в providers.fixture сохраняет исходную строку в провайдере и модели. При settings={"bearerToken":"synthetic","region":"us-east-1"} она сохраняет оба поля. Вариант aisdk:@ai-sdk/amazon-bedrock/mantle и две указанные выше native-формы дают корневой пакет Mantle у провайдера и суффикс по modelID у модели. У них bearerToken переносится в apiKey. В собственном документе значения неизменны.

C14. Для Converse, modelID=anthropic.claude-fixture и settings={"additionalModelRequestFields":{"keep":1,"output_config":"invalid"},"reasoningConfig":{"maxReasoningEffort":"high"}} результат body={"additionalModelRequestFields":{"keep":1,"output_config":{"effort":"high"}}}. Недопустимый output_config (строка, null, число, логическое значение, массив) удаляется до преобразования. Без effort такой ключ отсутствует, keep сохраняется. Объект {"format":"text"} сохраняет format и получает effort. Похожие ограничения на неверные поля не должны приводить к срыву запуска.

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

## Границы v1.3

В продолжение C01–C09 выполнить C10–C14 внутри продуктового rust/cli/src в tui_config.rs и связанном модуле конфигурации при необходимости. Опираться на PACKAGES, HOSTS, native, resolve, rewrite, options и преобразования Bedrock/OpenRouter в packages/core/src/aisdk-native.ts, а также обновление записей в packages/core/src/provider.ts закреплённой версии 2.3.2. К. Импорт, авторизация, сеть, реальное исполнение конкретных фабрик и провайдеров здесь не проверяются. Не добавлять диагностические API. Использовать редакцию v1.3 для расширения области v1.2. Сохранить отсутствие settings при наследовании. Список package names берётся из встроенного набора, не связывать продукт с путями или файлами приёмки.

Уточнение C10/C11. Префикс aisdk: применим ко всем 20 входам C10. Если модель задаёт собственный Azure package, для выбора /chat по этому параметру необходимо собственное model.settings.useCompletionUrls=true. Настройка одного провайдера не изменяет явно указанный пакет модели.

## Область реализации v1.4

К. Порядок преобразований C14 задан в packages/core/src/aisdk-native.ts, функция options. В 2.3.2 для C15–C17 использовать packages/core/src/config/plugin/provider.ts (привязка исходной модели, замена адреса и переопределение полей), packages/core/src/{model,models-dev}.ts (наследование и декодирование). Н. У сведений встроенного каталога в принятом provider-probe3.json.gz пути /normalized/153/info и /normalized/153/models/9. Активы приёмки не используются продуктом.

Разрешены прежние файлы Rust CLI, связанные модули каталога и продуктовый снимок в rust/cli/assets с происхождением из git show 0cb1d0f04eade50562487292f53f5146cb07734d:packages/core/src/models-dev/snapshot.txt (blob a3f790d8a5ab25e8af831afba69940c2f98ed602). Продуктовый TypeScript-снимок более ранней версии оставлять неизменным. Обрабатывать встроенные записи по обычным идентификаторам и конфигурации, не подставлять конкретные ответы теста. Сохранить историю произвольных новых провайдеров, явные параметры, режим без настроек и существующий выбор модели. Полная выдача каталога, фактическое создание модели селектором и её выполнение остаются у M5.01.r02–04 и протокольных задач. Проверять той же командой через действующий HTTP.

## Сочетание C08 и C11

Нормализация применяется к каждому документу по порядку. Входы от низшего приоритета к высшему
```json
{"providers":{"cohere":{"package":"@ai-sdk/openai-compatible","settings":{"custom":"early","baseURL":"http://127.0.0.1:19001/v1"}}}}
{"providers":{"fixture-layer-alias":{"canonical":"cohere","name":"Alias","models":{"own":{}}}}}
{"providers":{"cohere":{"package":"@ai-sdk/openai","settings":{"custom":"late","baseURL":"http://127.0.0.1:19002/v1"}}}}
```

У cohere итоговый package=@opencode/ai/providers/openai, custom=late и адрес 19002. У fixture-layer-alias и его модели own package=@opencode/ai/providers/cohere/chat, custom=early и адрес 19001. У провайдера сохраняются canonical и name, у модели id=modelID=own, providerID=fixture-layer-alias. При отсутствии package в последнем документе источник сохраняет @opencode/ai/providers/cohere/chat, остальные поля те же. Документы возвращают собственные имена пакетов.
