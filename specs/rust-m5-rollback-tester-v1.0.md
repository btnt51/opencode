# Публичный контракт 6-060 / M5.11.r04 v1.0

Новые файлы только rust/e2e/tests/plugin-rollback/. OPENCODE_TEST_ROLLBACK_ROOT — абсолютная папка. Разрешено читать только public.json, healthy.js, broken.js. SHA-256 public.json fd5727cfbe21b03d9954365ef8d079dfc99801e519756cf2cf9ec40c8db1e9ce. Проверить JS по fixtures. Копировать байты неизменёнными в отдельные пакеты healthy и broken, в каждом server.js и package.json с name fixture-healthy либо fixture-broken, version 1.0.0, type module. SDK dependency roots OPENCODE_TEST_PLUGIN_ROOT и OPENCODE_TEST_EFFECT_ROOT для ссылок node_modules/@opencode/plugin и node_modules/effect. BIN/BUN/HOST из OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST. Допустимы неизменённые публичные драйверы plugin-source-failure и plugin-options.

**RB01. Запуск.** Два отдельных ROOT/DB/HOME/XDG/TMPDIR. В control до запуска создать ROOT/allow с текстом yes, в failure он отсутствует.

```text
BIN serve --port 0 --db DB --directory ROOT --base-url LOOPBACK_UNUSED_V1 --model fixture-unused --bun BUN --host HOST --tui-compat on --tool-policy none --max-steps 1 --plugin-mode effect --plugin ABS_HEALTHY --plugin ABS_BROKEN
```

Порядок плагинов сохраняется. Ready 70 с, HTTP 10 с, клиентский опрос terminal inventory 35 с. Без Session/model requests. Для /api/* использовать Basic opencode:TOKEN, без Origin, с URL-кодированным location[directory]=ROOT. TOKEN задан в OPENCODE_RUST_HTTP_TOKEN.

**RB02. Запросы.**

```text
GET /api/plugin
GET /api/command
GET /api/integration
POST /api/rpc/fixture.healthy/check
POST /api/rpc/fixture.broken/leaked
```

Оба POST с {"input":{"probe":0}}. Повторить весь набор с probe 1. Каталоги имеют envelope {location:{directory:ROOT},data:...}. Сопоставлять fixture plugin IDs/source paths и commands по именам, посторонние штатные записи допустимы. RPC success — прямой {"output":{"owner":"healthy","input":{"probe":0}}} либо owner broken. Ошибка failure HTTP 400 {"_tag":"RpcError","type":"rpc.unavailable","message":"RPC is unavailable: fixture.broken"}. Все статусы и ожидаемые поля по соответствующим failure/control.cases.

**RB03. Результаты.** Failure — shared HEALTHY, partial command/integration отсутствуют, healthy active, broken failed с точным error и непустым стабильным ref вместо <ref>. Healthy RPC 200 и broken 400. Строки healthy.log и broken.log точно соответствуют cases. Control — оба active, shared REPLACEMENT, partial присутствуют, оба RPC 200. Проверять действительные ответы с переданными probe.

**RB04. Совместимость и доступ.** Во внешнем OPENCODE_CONFIG добавить {"commands":{"ordinary-check":{"template":"ORDINARY","description":"ORDINARY"}}}. Команда остаётся единственной с этим именем и неизменной во всех списках команд. Не вызывать её. POST /api/rpc/opencode.bridge.state/get с {"input":{"key":"owned"}} возвращает HTTP 400 rpc.unavailable без значения. Не читать внутренние registry/DB и не подменять fixture.

**RB05. Завершение.** Подписаться на /api/event до наблюдений, проверить отсутствие FIXTURE_PRIVATE_ROLLBACK в публичных ответах и SSE. После штатного M2 close с Bearer сравнить final_markers, по одному cleanup каждого. Успешный null, exit 0/EOF и исчезновение реального bridge-профиля ≤10 с до уборки. Входные файлы неизменны, внешних запросов нет.

Из продуктового rust/e2e выполнить

```bash
python3 -m unittest discover -s tests/plugin-rollback -p 'test_*.py' -v
```
