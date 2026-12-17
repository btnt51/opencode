# Реализация M5.16.r01 v1.1

Текущий результат ограничен 6-034. Продуктовое дерево rust/target/seq-refactor-worktree, ветка epic-six.

**MA01. Область и основания.** Зависимости M5.15 и M4 приняты. Применимое Н 2.3.2 — specs/evidence/rust-m5/6-034/reference.json. Переход из needs_auth через OAuth attempt и credential connection к защищённому MCP connected. Дополнительный Original не нужен. Исторический M0.05 не заменяет это наблюдение.

**MA02. Архитектурная граница.** Реализовать узкий native MCP OAuth authorization-code/PKCE S256 для явно настроенного remote-сервера с client ID и metadata URL. Rust владеет попыткой, callback, credential state и применением Bearer к native MCP. Не создавать фиктивную plugin integration и не передавать секреты Bun bridge, плагинам, model hooks или публичному JSONL. Использовать существующие HTTP integration interfaces, сохранить остальные plugin integrations.

Текущие зависимости достаточны для данного профиля. Использовать Tokio/Hyper, reqwest, ring, base64 и serde_json. Новая OAuth-библиотека не обязательна. Production paths — rust/cli/src/. Cargo-файлы только при отдельно обоснованной необходимости.

**MA03. Доверие и политика.** serve принимает и передаёт --mcp-policy действующему native владельцу. Источник OAuth MCP — явный внешний OPENCODE_CONFIG. Сохранить Basic-auth, Location, MCP allowlist и integration.connect. Проект не предоставляет себе разрешение. OAuth endpoints и callback ограничить разрешённым профилем. Не следовать произвольным внешним redirects.

**MA04. Успех.** Реальное состояние и HTTP-поведение соответствуют tester brief. Сохранить привязку credential к имени сервера и URL по packages/core/src/mcp/index.ts закреплённой ревизии. Настоящий токен должен успешно использоваться при initialize/list. Одного status "complete" недостаточно. Callback закрывается после завершения. Не фиксировать случайные ID, порты и timestamps.

**MA05. Проверка и границы.** Новые независимые тесты — rust/e2e/tests/mcp-auth/. Допустим неизменённый публичный serve-драйвер WL/WC. Не использовать runtime evidence как источник ответов продукта. Refresh, logout/restart persistence, сетевой reconnect и provider refusal относятся к следующим атомам. Сохранить прежние MCP/OAuth-plugin и M4 регрессии, общий Native close ≤10 с и проверку настоящего bridge-профиля.

За тесты отвечает другой исполнитель. Выполнить только cargo fmt --all из рабочего каталога /home/btnt51/ai/opencode/rust/target/seq-refactor-worktree/rust. При первой неуспешной проверке остановиться и сообщить координатору. Остальные проверки выполнит координатор.


**Коррекция MA02 по результату первой проверки.** В эталоне Н вход начинается с POST /mcp JSON-RPC initialize, на который сервер отвечает 401. GET /mcp получает 405 и не заменяет initialize. Регистрация и доступность интеграции не должны зависеть от GET metadata до начала входа. Прочитать metadata при разрешённом connect после challenge, как в reference.json и packages/core/src/mcp/oauth.ts. Сохранить проверку endpoints, корректную передачу resource и PKCE. У credential и attempt соблюдать префиксы cred_ и con_ из закреплённых schema.

## Публичный контракт M5.16.r01 v1.1

Псевдоним 6-034.

**MA01. Настройка.** Новые файлы только rust/e2e/tests/mcp-auth/. Координатор предоставляет абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST. Разрешено импортировать собственный неизменённый публичный serve-драйвер WL/WC.

Одноразовые ROOT, HOME/XDG/TMPDIR и БД. CONFIG и POLICY находятся вне ROOT, проект пустой. CONFIG

```json
{
  "mcp":{"servers":{"echo":{
    "type":"remote","url":"http://127.0.0.1:PORT/mcp",
    "protocol":"legacy","codemode":false,
    "oauth":{"client_id":"MCPAUTH_CLIENT",
      "auth_server_metadata_url":"http://127.0.0.1:PORT/metadata"}
  }}},
  "sandbox":{"enabled":true,"network":{"tools":"none","mcp":{"allow":["echo"]}}}
}
```

POLICY — {"enabled":true,"allow":["echo"]}. Передать OPENCODE_CONFIG=ABS_CONFIG. Запуск

```text
BIN serve --port 0 --db ABS_DB --directory ABS_ROOT --base-url LOOPBACK_V1_URL --model fixture-model --bun BUN --host HOST --tui-compat on --model-route openai-chat --tool-policy read --max-steps 2 --step-accounting logical --instructions v2 --instruction-config ABS_EMPTY_DIRECTORY --mcp-policy ABS_POLICY
```

Использовать прежний синтетический HTTP token и Basic-auth opencode:TOKEN. Все /api/* запросы привязаны к location[directory]=ROOT. Никаких внешних сервисов, браузера или реальных credentials.

**MA02. Контролируемый провайдер.** Собственный loopback HTTP-сервер предоставляет metadata, authorize, token и защищённый MCP. Проверяет client ID, response_type code, state, loopback /callback, resource URL и PKCE S256. Выдаёт случайный синтетический access token без refresh/expiry. /mcp без Bearer отвечает 401. С правильным Bearer выполняет initialize/initialized/tools-list. В журнале сохранять результаты сравнений, исключить секреты. GET /mcp может быть необязательной транспортной пробой. Точное число discovery-запросов не фиксировать.

**MA03. Публичный вход.** Дождаться discovery в GET /api/integration. Единственная соответствующая запись имеет name echo, metadata.source mcp, OAuth-метод и пустые connections. GET /api/mcp показывает echo с status.status "needs_auth", error "Unauthorized" и соответствующим integrationID.

Basic POST /api/integration/{ID}/connect/oauth

```json
{"methodID":"DISCOVERED_METHOD_ID","label":"MCP auth fixture"}
```

Ожидается 200, data с непустыми attemptID/url, mode "auto", paste true и инструкцией

```text
Authorize echo in your browser. This window will close automatically.
```

time.created < time.expires. GET /api/integration/{ID}/connect/oauth/{attemptID} сначала даёт pending.

Посетить только проверенный локальный authorization URL HTTP-клиентом, пройти redirect на loopback callback. Landing — 200 HTML, без access token. Опросить attempt до complete. Поле time остаётся прежним.

**MA04. Реальный результат.** GET integration list/get показывает одну connection

```json
{"type":"credential","id":"NONEMPTY_ID","label":"MCP auth fixture","method":"oauth"}
```

GET /api/mcp становится connected. Провайдер подтверждает правильный Bearer при настоящих initialize и tools/list. Callback listener закрыт. В публичных API, stdout/stderr и безопасных журналах отсутствуют access token и authorization code. /api/credential и БД не читать.

**MA05. M4 и cleanup.** В свежем профиле POLICY allow:[] проектный self-grant не вызывает MCP/OAuth-сетевых обращений. Отдельно integration.connect deny для обнаруженного ID блокирует начало входа с HTTP 400, kind integration_policy, без authorize/token/callback. Учитывать допустимое предшествующее discovery.

При штатном close проверить успешный ответ, exit 0, завершение callback/MCP ресурсов и исчезновение заранее зафиксированного TMPDIR/opencode-rust-bridge-* до собственной уборки. Общий срок ≤10 с. Провайдер подтверждает Bearer при штатном DELETE, если установлена MCP-сессия.

Из rust/e2e выполнить

```text
python3 -m unittest discover -s tests/mcp-auth -p 'test_*.py' -v
```

Watchdog polling ограничивает тест и не задаёт нового срока OAuth. Refresh, restart/logout и отказ провайдера не добавлять.

### Уточнение MA05 v1.1

**Самостоятельное разрешение проекта.** В свежем профиле внешний OPENCODE_CONFIG содержит рабочий remote echo из MA01. Внешний файл --mcp-policy содержит {"enabled":true,"allow":[]}. В ROOT/opencode.json записать

```json
{"sandbox":{"enabled":true,"network":{"mcp":{"allow":["echo"]}}}}
```

После ready выполнить с Basic-auth и Location query GET /api/mcp и GET /api/integration. Проект не преодолевает запрет. Нет connected echo или доступной MCP OAuth-интеграции echo. Контролируемый провайдер не получает MCP, metadata, authorize или token запросов. Точную форму запрещённой записи MCP сверх этого не фиксировать.

**Запрет integration.connect.** Использовать другой свежий профиль с разрешающей внешней MCP POLICY {"enabled":true,"allow":["echo"]}. Сохранить имя echo и URL провайдера из положительного профиля, поэтому ранее обнаруженные integrationID/methodID применимы. Внешний CONFIG остаётся рабочим. В ROOT/opencode.json записать {}. Значение переменной OPENCODE_CONFIG_CONTENT перед запуском — буквальная JSON-строка

```json
{"policies":[{"action":"integration.connect","resource":"DISCOVERED_ID","effect":"deny"}]}
```

Basic GET /api/integration/{DISCOVERED_ID} с Location query позволяет проверить существующий метод напрямую. Список интеграций может скрывать запрещённую запись. Затем выполнить тот же POST /api/integration/{ID}/connect/oauth с обнаруженным methodID и label.

Ожидается HTTP 400, kind "integration_policy". Credential connection не создаётся. После этой операции нет обращений /authorize и /token, не создаётся callback listener. Предшествующие анонимные MCP/discovery-запросы разрешающего MCP-профиля учитывать отдельно.

### Уточнение сессионного профиля MA02 и MA05 v1.1

Контролируемый MCP в этом профиле stateful. После правильного Bearer успешный POST initialize возвращает JSON-RPC result и заголовок

```text
Mcp-Session-Id: owned-echo-session
```

Клиент использует этот ID в последующих сессионных запросах. OAuth challenge 401 задаётся для POST initialize без правильного токена.

GET /mcp всегда отвечает 405, включая запросы без Authorization. Он не возвращает OAuth challenge и не требует отдельного входа. GET остаётся необязательной транспортной пробой. Её отсутствие допустимо. Если она произошла, провайдер фиксирует 405. Не требовать точного количества GET и не считать 405 провалом успешного MCP-подключения.

При штатном закрытии установленной сессии обязательна реальная операция DELETE /mcp. Провайдер проверяет одновременно, что Mcp-Session-Id равен выданному ID и Authorization содержит правильный синтетический Bearer. После этого он отвечает 200 и фиксирует успешные сравнения без записи токена. Провайдер обязан выдать идентификатор сессии при успешном initialize. В профиле запрета до подключения DELETE не требуется.

### Поля ответов и завершение наблюдения MA03–MA05 v1.1

- В ответе OAuth attempt проверять точный текст MA03 в data.instructions вместе с attemptID, url, mode "auto", paste true и time. У status-ответов сохраняется то же time.
- integrationID записи echo в /api/mcp совпадает с id MCP-интеграции в GET /api/integration и GET /api/integration/{ID}. OAuth method.id для этого MCP совпадает с этим ID. Связь сохраняется до и после входа.
- После успеха connection в обоих ответах имеет одинаковые id, label "MCP auth fixture", type "credential", method "oauth". Повторный GET не создаёт новую connection. Читать /api/credential или секретное значение для этого не требуется.
- Для MCP POLICY deny требование нулевых обращений действует до завершения продукта, включая отложенные анонимные initialize/discovery. Listener сохранять работающим до штатного close и exit. Только затем фиксировать окончательный журнал.
- Для integration.connect deny предшествующие анонимные initialize/discovery допустимы. Запрещены authorize/token, создание callback и credential вследствие отклонённого connect.
- В успешном профиле сначала подтвердить закрытие callback после complete. При завершении продукта провайдер остаётся доступным для обязательного DELETE с выданными токеном и ID. Его listener останавливается после ответа close/exit и фиксации журнала.
