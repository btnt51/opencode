# OCN-01 v1.1 · Дополнение к публичным проверкам v1.0

Сохраняются все требования [первого задания](rust-ocn-01-tester-v1.0.md) и разрешённые пути. Дополнительная проверка OCN01-JOBS.

В --tui-compat on GET /api/experimental/job?sessionID=S&descendants=true без kind/status возвращает 200 {"data":[JobInfo...]}. Проверить пустую известную S, настоящий running, completed до acknowledgment, исчезновение после, отсутствие задачи в чужой сессии. Потомство определяется parentID, fork самостоятельный. Не расширять объём до создания подагентов.

Неизвестная S →404, отсутствие/неверная авторизация →401. С kind=shell, status=running, без sessionID либо в профиле без TUI при descendants=true →501. Повторный или неизвестный ключ →400. Без descendants и с false сохраняется обычное перечисление. Проверить завершение plain/JSON run самим клиентом.

Для непустой выдачи публичная fixture из OPENCODE_M3_JOB_OWNER с аргументами --ignored --exact background_job_remains_visible_until_explicit_acknowledgment --nocapture. Передать OPENCODE_M3_PROFILE (абсолютный путь БД сервера), OPENCODE_M3_SESSION_ID, OPENCODE_M3_JOB_ID, OPENCODE_M3_SHELL_ID и OPENCODE_M3_GATE_DIR (созданный пустой каталог). Дождаться before-background.ready, записать allow-background, дождаться owner.ready (running), записать release-work, дождаться owner.completed, записать acknowledge и дождаться owner.acknowledged и exit 0. Не читать код или хранилище.

## Уточнения запуска

Для профиля без TUI опустить флаг --tui-compat и передать Authorization Bearer с тем же тестовым токеном. При включённом TUI использовать Basic. У read аргумент path. Модель возвращает поток chat.completion.chunk, индексированный tool_calls, отдельный finish_reason и [DONE]. Сначала дождаться server.connected в JSON-поле type записи data. Эфемерные события разрешений не содержат верхнего поля durable. При прерывании активной сессии POST /api/session/{S}/interrupt?resume=false возвращает 200 и interrupted=true. При перегрузке wait — 503, при обычном завершении — пустой 204. При проверке перегрузки классифицировать все ответы, в том числе задержанные.
