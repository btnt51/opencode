# 4-049 / M3.19.r03 — публичное задание, v1.0

Сначала вернуть план. Зависимость — 4-038. Unchanged client.experimental.session.log({sessionID,after?,follow?}) — AsyncIterable<SessionLogItem>. Wire GET /api/experimental/session/:sessionID/log. SSE JSON data — Session event или {type:"log.synced",aggregateID,seq?}. Продолжение через after, volatile /api/event доставляет только live events.

1. RL-R01–02. Через admission/cancel/delivery создать факты. Finite read отдаёт строго упорядоченные durable events и один marker, после чего завершается. Отсутствие after выбирает весь доступный prefix.
2. RL-R02–03. Запомнить наблюдённый seq N. after:N возвращает ровно suffix seq>N; cold reopen сохраняет identity/data/order. В пустом профиле marker без seq, cursor у/за концом даёт только marker фактического watermark. Пробелы seq допустимы.
3. RL-R04. Получить replay и marker с follow:true, затем новые committed facts. Вызвать admission при параллельном чтении; сверить весь результат с отдельным finite read. Закрыть stream, записать ещё факты, переподключиться с последним обработанным seq и увидеть пропущенный suffix без дубликатов, затем новые live events.
4. RL-R05. Unknown Session — 404; negative/fractional cursor — 400. Чтение/закрытие/повторное подключение не вызывает модель и не добавляет durable events. Сохранить volatile SSE checks.

Пути rust/e2e/tests/m3-session-log/, запуск unittest из worktree rust/. Временные профили, controlled loopback provider, bounded stream cancellation/cleanup. Не требуется автоматический reconnect SDK, непрерывные seq или весь Original event inventory.

Операционное уточнение. Проверить и raw HTTP, и настоящий unchanged client.experimental.session.log(input, requestOptions?) через OPENCODE_M3_CLIENT_ENTRY. Для отдельной User delivery подтвердить actual Delivered.data {sessionID,inboxID}, после idle проверить exclusive suffix cold read. Для concurrent проверки приостановить потребление после первого replay frame, до чтения marker выполнить отдельную admission и затем сравнить полную полученную последовательность с finite log. Этот barrier относится к чтению клиентом, не к внутреннему планированию сервера.
