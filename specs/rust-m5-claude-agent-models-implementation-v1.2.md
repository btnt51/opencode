# M5.04.r.claude-agent.models · дополнение v1.2

Действует вместе с [заданием v1.1](rust-m5-claude-agent-models-implementation-v1.1.md). Все прежние требования и границы сохранены.

## Публичные критерии CM03–04

В отдельном профиле провайдер providers.claude-agent получает следующие параметры.

```json
{"settings":{"baseURL":"http://127.0.0.1:19099/provider","authToken":"fixture-token","headerTimeout":60000,"chunkTimeout":600000},"headers":{"X-Team":"core"},"body":{"metadata":{"user_id":"fixture"}},"models":{"haiku":{"settings":{"baseURL":"http://127.0.0.1:19099/model"},"headers":{"X-Model":"haiku"}},"sonnet":{"disabled":true}}}
```

**CM03.** После подключения haiku сохраняет исходные имя, контекст, возможности, варианты усилий и объединённые настройки. Sonnet отсутствует в GET /api/model. Для известной sonnet с явным выбором запрос generate/text по-прежнему успешен, программа возвращает собственный текст. Не вводить запрета генерации по одному disabled.

**CM04.** На входе собственной программы проверить только заданные синтетические параметры. При обнаружении моделей ANTHROPIC_BASE_URL заканчивается на /provider, ANTHROPIC_AUTH_TOKEN равен fixture-token, API_TIMEOUT_MS равен 60000, CLAUDE_STREAM_IDLE_TIMEOUT_MS равен 600000, ANTHROPIC_CUSTOM_HEADERS равен X-Team: core, CLAUDE_CODE_EXTRA_BODY соответствует JSON body. При генерации haiku адрес заканчивается на /model, сохраняются token, timeouts, body и оба заголовка в порядке X-Team: core, X-Model: haiku через LF. Не выполнять реальные HTTP-запросы к этим адресам.

Отдельные профили без пользовательского baseURL и без цен в конфигурации. У sonnet с resolvedModel=claude-sonnet-5-5 для account {"apiProvider":"firstParty","apiKeySource":"ANTHROPIC_API_KEY"} и для {"apiProvider":"vertex"} точная стоимость [{"input":2,"output":10,"cache":{"read":0.1,"write":2.5}}]. Для подписки и отдельно с пользовательским baseURL цена [].

После завершения обнаружения POST /api/experimental/generate/text с {"prompt":"UNKNOWN_SELECTION","model":{"providerID":"claude-agent","id":"fixture-missing-model"}} даёт 404 и точный ответ {"_tag":"ModelNotFoundError","providerID":"claude-agent","modelID":"fixture-missing-model","message":"Model not found: claude-agent/fixture-missing-model"}. Модель не задана в config, нет дополнительных запусков.

При OPENCODE_CONFIG_CONTENT с {"policies":[{"action":"integration.connect","resource":"claude-agent","effect":"deny"}]} прямой GET показывает метод, GET /api/integration скрывает интеграцию. POST external возвращает 400 {"kind":"integration_policy","message":"Blocked by configuration policy: connecting claude-agent is not allowed"}. Не возникает подключения или запуска Claude.

## Применение в продукте

Накладывать конфигурацию на полученный каталог до отбора доступных моделей. При выборе использовать совмещённую запись. В эталоне provider.ts применяет цены поставщика до преобразований конфигурации моделей, Vertex ищет суффикс @default. Model.get и ModelResolver.resolve при явном выборе не отбрасывают известные отключённые записи, Model.available скрывает их. Неизвестная модель соответствует акту 6-056. Учитывать политику подключения по прежним правилам M4.

## Уточнение O2

В GET /api/model поля settings, headers и body входят непосредственно в объект модели внутри data. Имена HTTP-заголовков сравнивать без учёта регистра. Запись настроенной haiku может появиться раньше результата обнаружения. Дождаться одного снимка с лимитом 1000000, вариантами, возможностями и настройками. Для подписки account.apiProvider=firstParty без apiKeySource. При проверке политики сначала дождаться готовности интеграции.
