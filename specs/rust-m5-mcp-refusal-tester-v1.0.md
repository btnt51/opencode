# Публичный контракт M5.16.r05 v1.0 для 6-051

Новые файлы только в rust/e2e/tests/mcp-refusal/. Разрешено импортировать неизменённые публичные драйверы tests/mcp-auth, tests/mcp-refresh, tests/mcp-reconnect.

**MF01. Входы и запуск.** Абсолютный OPENCODE_TEST_MCP_REFUSAL_CASES указывает на публичный JSON с SHA-256 `de1dcb37d850f365eb2bf23d8ee28ed6e9a5b4a7d412e5b77bdfd7c4a41c28c3`.

Использовать отдельные ROOT/DB/HOME/XDG/TMPDIR, внешний OPENCODE_CONFIG, внешний MCP POLICY и прежние BIN/BUN/HOST. Разрешённый legacy echo и OAuth — профиль MA/MR. Для retained echo использовать RC01 v1.3 с read, max-steps 4 и разрешением

```json
{"projectID":"p","agentRules":[{"action":"echo_echo","resource":"*","effect":"allow"}]}
```

Ready ≤70 с, отдельный HTTP ≤10 с, клиентский watchdog ≤35 с. Для /api/* использовать Basic opencode:TOKEN, без Origin, Location query ROOT.

**MF02. Отказ.** Через GET /api/integration и GET /api/integration/{ID} получить метод. При успешном входе POST /api/integration/{ID}/connect/oauth получает

```json
{"methodID":"DISCOVERED_METHOD","label":"MCP auth fixture"}
```

Для отклоняемой попытки метка Refused account. Получить новый attempt, проверить instructions, auto/paste и time. Опрашивать /api/integration/{ID}/connect/oauth/{ATTEMPT}. Использовать настоящий локальный authorization URL и redirect с исходным state и error=access_denied&error_description=MCPAUTH_REFUSED. Code отсутствует. Callback даёт 400 text/html и содержит MCPAUTH_REFUSED. Статус pending→failed, message точный, time неизменен, expires-created == 600000. Повторный GET сохраняет результат. Подтвердить закрытие callback.

**MF03. Два профиля.** В empty первый вход отклоняется. В active сначала успешно войти по MA03 и сохранить credential connection, S1 и complete-попытку. Затем отклонить новый вход. Сравнить ordered requests по соответствующему profiles.*.requests. Должны идти анонимный initialize без Bearer и session ID, metadata, authorize. Нет token exchange при отказе. В empty connections [], needs_auth/Unauthorized. В active список connections полностью сохранён, MCP connected. Предыдущий attempt всё ещё complete с прежним time.

**MF04. Сохранённое подключение.** Без переподключения выполнить retained через новую Session, используя публичные операции RC02 v1.3. POST session, POST prompt с полем id, ожидание завершения, затем V2 history HTTP 200. Проверить настоящий echo с прежним Bearer/S1, правильные arguments/call ID, модельный результат `Echo: MCP_RETAINED`, финальный FINISHED_MCP_RETAINED и outcome succeeded.

**MF05. Защитный контроль и закрытие.** В отдельном чистом active-профиле заменить только описание отказа на "Bearer "+ACCESS_TOKEN, где ACCESS_TOKEN действительно выдан собственным сервером. Ожидать failed с безопасным сообщением Authorization failed, отсутствие опасной строки и токена в callback HTML, HTTP, SSE и диагностике. Подключение и рабочий доступ сохранены. Этот защитный контроль проводится отдельно от сравнения с Original.

SSE подписать до операций через /api/event, читать до EOF. Входы неизменны. Штатный M2 close ≤10 с, exit 0/EOF. Callback закрыт, действующая MCP session завершена, зафиксированный bridge-профиль удалён до уборки тестом.

Из продуктового rust/e2e выполнить

```bash
PYTHONPATH=tests/mcp-auth:tests/mcp-refresh:tests/mcp-reconnect:tests/mcp-ws-call:tests/mcp-ws-list python3 -m unittest discover -s tests/mcp-refusal -p 'test_*.py' -v
```
