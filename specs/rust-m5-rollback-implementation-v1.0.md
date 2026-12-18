# Реализация 6-060 / M5.11.r04 v1.0

Ошибка transform после реальных предшествующих регистраций откатывает failed-плагин, сохраняя здорового соседа. Н 2.3.2 и положительный контроль в specs/evidence/rust-m5/6-060/. Сохранить обработку отказов при загрузке из 6-047.

**RB01. Два приложения.** Linux ARM64, два независимых cold serve. Failure без ROOT/allow и control с заранее созданным ROOT/allow. Одни неизменённые healthy.js/broken.js. Явный выбор двух Effect-плагинов в порядке healthy→broken. Без Session, модели, внешней сети и credentials.

**RB02. Откат.** В failure broken до ошибки регистрирует RPC и integration, затем command transform меняет shared, добавляет partial и бросает исключение. Терминальный inventory — healthy active, broken failed с точным безопасным error и непустым стабильным ref. Shared остаётся HEALTHY, partial command/integration отсутствуют, broken RPC недоступен. Healthy RPC действительно работает. У healthy запись registered, у broken записи registered и cleanup.

**RB03. Контроль.** В отдельном control оба active, shared REPLACEMENT, partial command и integration присутствуют, оба RPC работают. До close обе метки содержат только registered. Не пропускать загрузку broken.

**RB04. Публичные границы.** Два последовательных полных чтения/probe 0 и 1 совпадают с fixture. Стабильный failure ref, без повторной активации и cleanup. Сохранить обычные статические и встроенные команды при объединении с командами SDK. При необходимости добавить узкий application RPC routing только для публичных регистраций явно выбранных плагинов. Не открывать служебные ID, private bridge operations или публичный KV. Существующий goal RPC и M1c JSONL остаются совместимыми.

HTTP handlers не ждут activation. Клиент опрашивает inventory до нужного состояния. Ошибка одного application-плагина не должна обрушать mixed application. Direct M1c open сохраняет прежний all-or-fail INSTANCE_FAILED.

**RB05. Сохранность.** После close final_markers точны, cleanup каждого ровно один раз. До своей уборки successful M2 close, exit 0/EOF, отсутствие оставшихся ресурсов и исчезновение фактического bridge-профиля ≤10 с. Исходные fixtures/config неизменны. Workspace меняют только marker-файлы. FIXTURE_PRIVATE_ROLLBACK не попадает в публичные ответы и SSE. Диагностика не раскрывает реальные секреты. Сохранить M4, authentication/Origin checks и явный выбор источников.

Менять rust/cli/src/** и rust/bridge-host/**. Тесты принадлежат тестеру. Форматировать только свои изменения. Координатор выполняет сборку, запуск и проверку прежних M1c failure/isolation и сопутствующих source/open. Не добавлять reload, исправление failed-версии или restart persistence.

## Публичный контракт 6-060 / M5.11.r04 v1.0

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
