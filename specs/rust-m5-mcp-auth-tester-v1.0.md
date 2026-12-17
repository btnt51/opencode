# Публичный контракт M5.16.r01 v1.0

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
