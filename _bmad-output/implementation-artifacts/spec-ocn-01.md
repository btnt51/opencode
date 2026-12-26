---
title: 'OCN-01 v1.0 · Завершение и повторное открытие сессии opencode-native'
type: 'bugfix'
created: '2026-12-26'
status: 'done'
route: 'dispatch'
baseline_commit: 'ca5290a98ef254681a94db5d8b6a902bfd639ea5'
review_loop_iteration: 1
context: []
---

<frozen-after-approval reason="Согласованный сценарий работы официального клиента">

## Intent

Официальный неизменённый opencode-native preview.9 через --server должен завершить текстовый запрос, прерваться по Esc, запросить разрешение на read и показать сохранённый результат после повторного открытия. Сейчас run получает ложный 501, запрос разрешения невидим, после чтения история возвращает 503.

## Boundaries & Constraints

Работать только в /home/btnt51/ai/opencode/rust/target/seq-refactor-worktree/rust, проверить ветку epic-six. Только production в cli/src/. Тесты пишет другой агент. Сохранить его работу. Не менять настройки, бриф, тесты, TS-эталон, клиент, политику, sandbox и доступные профили. Без коммитов. Координатор ведёт бюджет и выполняет проверки, не запускать сборки или тесты самостоятельно. Отформатировать только изменённый код. Для job descendants сохранён прежний 501, если блокирует приёмку, сообщить координатору.

## I/O & Edge-Case Matrix

| ID | Вход | Результат |
|---|---|---|
| OCN01-WAIT | POST /api/experimental/session/{S}/wait | Пустой 204 после idle данной сессии, сразу для idle, в том числе admit-only. Не запускать работу. Ошибка модели и interrupt тоже освобождают ожидание. Удерживать при работе и permission. Неизвестная сессия 404 SessionNotFoundError как interrupt, неверные credentials 401, сбой сервиса не маскировать успехом. |
| OCN01-HISTORY | GET /api/session/{S}/message?order=asc&limit=200 | 200 {data,cursor} для текста и read → результат → финал. Согласованные завершённые блоки, без потерь и дублей. |
| OCN01-PERMISSION | GET /api/event до запроса и POST /api/session/{S}/permission/{P}/reply | Живое permission.asked с data Request, согласованное с GET /api/session/{S}/permission. Решение once → 204, permission.replied с sessionID, requestID, reply и продолжение. Отклонение и interrupt исключают успешное чтение. |
| OCN01-NATIVE | run plain/JSON, PTY | Корректный выход и финал. Esc снимает занятость, read разрешается без переподключения, история открывается снова. |

</frozen-after-approval>

## Code Map

Эталон 2.3.2 в управляющем дереве. См. packages/protocol/src/groups/session.ts, packages/core/src/session/session.ts (execution.awaitIdle), packages/schema/src/permission.ts. Повторный запуск Original не требуется.

- cli/src/tui_api.rs — маршруты, native_event, tool_assistant, сверка истории. Сохранить проверку повреждённых записей и прежнюю текстовую историю.
- cli/src/agent/execution.rs — существующий session.awaitIdle. Проверить гонку wake и ожидания, освобождение при disconnect, ограничения параллельности.
- cli/src/serve.rs — различать нативный поток и V2. cli/src/agent/permission.rs уже отправляет события.
- cli/src/agent/logical.rs — проверить запись реальных времён read без отдельного read_policy.

## Tasks & Acceptance

- [x] cli/src/tui_api.rs и связанные модули — WAIT, PERMISSION, HISTORY и JOBS по v1.1.
- [x] rust/e2e/tests/native-client-session/ — независимые публичные проверки матрицы.
- [x] Официальный клиент, прежний клиент и плагины — проверки координатора.

Если два клиента ждут одну занятую сессию, то отключение одного не прерывает выполнение и не мешает другому. Ожидание другой idle-сессии независимо. Если модель запрашивает read второй раз, то once не даёт разрешения повторно.

## Implementation Notes

В продукте изменены cli/src/tui_api.rs, cli/src/agent/logical.rs и cli/src/agent/execution.rs. Ожидание отпускает блокировку приёма до ожидания idle. Для read сохраняются отметки времени, включая отказ и прерывание. События permission.* передаются без durable. В профиле TUI список задач с sessionID и descendants=true читает реальное хранилище, учитывает parentID и сохраняет ограничение прежнего API с дополнительными фильтрами.

## Spec Change Log

По наблюдению preview.9 после успешного wait запрос задач оставался обязательным для run. Расширение v1.1 относится к тому же результату и бюджету.

## Review Triage Log

- Высокий риск. WAIT мог скрыть ошибку хранилища. Обработаны ошибки чтения сессии и признак отказа после завершения работы. Повторное ревью пройдено.
- Проверки ожидания теперь используют отдельные HTTP-соединения и отслеживают готовность сокетов. Проверка перегрузки учитывает запоздалый 503. Повторная проверка замечания завершена.


## Verification

Принято 26 декабря на попытке 7/14. Ветка `epic-six`, коммит `090533cee3`. [Акт проверки](../../specs/evidence/rust-native/OCN-01/attempt-07.json) содержит результаты Linux ARM64, версии и выдержки из трасс. Форматирование Rust, сборка release и `bun run check` прошли. Пройдены 11 новых проверок, 18 тестов Rust и 26 прежних проверок через публичные интерфейсы.

Неизменённый preview.9 завершает обе формы run с кодом 0. В терминале подтверждены продолжение после перезапуска, двойной Esc с последующим вводом и разовое разрешение read. После открытия виден итог ответа, а /message содержит завершённый read. Отдельная карточка чтения в видимой области терминала не подтверждена. Проверки проводились с локальной моделью-имитатором. Список задач с фильтром и подготовка отката остаются в [очереди OCN](../specs/opencode-native/SPEC.md).

### Уточнение v1.1

После HTTP 204 на wait и 200 на message клиент получил два 501 на запросе задач и завершился с ошибкой. Для приёмки обязательно [OCN01-JOBS](../../specs/rust-ocn-01-implementation-v1.1.md) и [публичная проверка v1.1](../../specs/rust-ocn-01-tester-v1.1.md). Сохраняется тот же бюджет.
