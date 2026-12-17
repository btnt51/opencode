# Реализация M5.16.r05 v1.0 для 6-051

Контролируемый отказ нового MCP OAuth-входа безопасно отображается, не создавая credential и не повреждая действующий доступ. Зависимости M4, принятые 6-034 и MCP call. Сохранить 6-048–050.

**MF01. Профиль.** Linux ARM64. Переиспользовать доверенные внешние CONFIG/POLICY MA/MR. Один разрешённый legacy remote echo, codemode:false, статический OAuth-клиент, только собственные loopback endpoints. Два независимых профиля empty и active. Для рабочего echo использовать RC01 v1.3 с --model-route openai-chat --tool-policy read --max-steps 4 --step-accounting logical --instructions v2 --instruction-config EMPTY_DIR, TUI compatibility и явным разрешением echo_echo через --permission-config.

**MF02. Публичная попытка.** Настоящий OAuth connect возвращает новый attempt ID, instructions, mode:"auto", paste:true и time {created,expires} с разницей 600000 мс. Это время действия попытки. До redirect статус pending. Controlled authorize возвращает исходный state, error=access_denied, error_description=MCPAUTH_REFUSED, без code. Callback даёт HTTP 400. HTML содержит безопасное описание. Listener закрывается. Терминальный и повторный status содержат failed, message MCPAUTH_REFUSED, исходный time.

**MF03. Состояние и обмен.** В обоих профилях начало OAuth выполняет отдельный анонимный initialize→401, metadata→200, authorize→302. Даже при действующей S1 challenge не получает её session ID или Bearer. Нет token exchange вследствие отказа. В empty connections пусты, MCP needs_auth/Unauthorized. В active прежние credential ID/label/method, integration/method IDs и connected сохраняются. Предыдущая попытка остаётся complete с прежним time.

**MF04. Действительный доступ.** После отказа в active без disconnect/connect/login выполнить единственный retained из публичного эталона через новую Session и синтетическую модель. Настоящий echo использует прежние credential и S1. Модель получает точный результат, история и финальный assistant подтверждают успешное завершение. Отказ не вызывает повторную регистрацию или действие.

**MF05. Защита и завершение.** Проверять HTTP, callback HTML, SSE и диагностику на отсутствие реальных синтетических секретов. В отдельном защитном профиле после успешного входа вернуть error_description="Bearer "+ACCESS_TOKEN, используя действительно выданный случайный токен. Во всех публичных ошибках и HTML вместо опасной строки показывать безопасное Authorization failed. Секрет не выводится, прежнее состояние и доступ сохраняются. Это защитный контроль Native. Не хардкодить fixture-ошибку.

Rust сохраняет владение credentials. Не вводить secret-read API и не передавать секреты bridge/plugin. Сохранить M4, защиту DB, чужие integrations и прежние успешные сценарии. Входы неизменны. Штатный close ≤10 с, exit 0/EOF, callback и действующая MCP session закрыты, фактический bridge-профиль исчезает до внешней уборки.

Изменять только rust/cli/src/** и необходимые сопряжения rust/bridge-host/**. Источники — pinned 2.3.2 и specs/evidence/rust-m5/6-051/. Вне области остаются refresh, logout/restart, transport reconnect и общий фильтр произвольного текста. Проверки отдельно выполняют тестер и координатор.

## Публичный контракт M5.16.r05 v1.0 для 6-051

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
