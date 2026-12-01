# 4-049 / M3.19.r03 — журнал Session, v1.0

Зависимость 4-038. Закреплённая 2.3.2 задаёт GET /api/experimental/session/:sessionID/log. Исторический M0E C10 в rust/target/qualification/m0e-all-baseline-r2.json наблюдал enqueue/order/synced/exclusive/reopen с events.persist на 3c50f3a2c; follow/reconnect требует собственного свидетельства.

- RL-R01. GET принимает необязательные after (неотрицательное целое, exclusive seq) и follow (по умолчанию false).
- RL-R02. Выдавать реальные поддержанные факты Session из 4-021/038, включая старые поколения, с неизменными ID/data/created/durable.seq в возрастающем порядке. Пропуски seq допустимы.
- RL-R03. Один логический {type:"log.synced",aggregateID,seq?} соответствует захваченному watermark, без seq на пустом логе. У marker нет event ID, не сохранять его.
- RL-R04. Finite stream заканчивается после marker. Follow продолжает выдавать committed events, включая поступившие на границе replay/live. Клиент возобновляет чтение явным after равным последнему обработанному seq. Ограничить размер порции; закрытие освобождает ресурсы.
- RL-R05. Unknown Session 404; невалидный query/cursor 400. Чтение не изменяет факты, проекции и execution claims, не будит модель. /api/event сохраняет volatile контракт.

Production paths — native authoritative event reader и HTTP/SSE adapter. Pinned Core tests для отсутствующих runtime эффектов: log with follow emits the synced marker at the replay-to-live boundary; log with follow emits events committed during replay after the synced marker. Сохранить unchanged client, новому replay importer здесь места нет.

Архив M0.39: specs/rust-m0r2-sse-live-qualification.json подтверждает реальный authenticated follow с persisted events и двумя live events после marker; specs/rust-m0r4-sse-reconnect-qualification.json подтверждает suffix после disconnect и следующий live event. Source 3c50f3a2c; переносим ровно эти наблюдения при совпадающем ingress. Их определённые ограничения не закрывают commit именно во время replay; если он остаётся отдельной недоказанной границей, достаточно одного targeted test «log with follow emits events committed during replay after the synced marker».

Операционное уточнение. Проверить и raw HTTP, и настоящий unchanged client.experimental.session.log(input, requestOptions?) через OPENCODE_M3_CLIENT_ENTRY. Для отдельной User delivery подтвердить actual Delivered.data {sessionID,inboxID}, после idle проверить exclusive suffix cold read. Для concurrent проверки приостановить потребление после первого replay frame, до чтения marker выполнить отдельную admission и затем сравнить полную полученную последовательность с finite log. Этот barrier относится к чтению клиентом, не к внутреннему планированию сервера.
