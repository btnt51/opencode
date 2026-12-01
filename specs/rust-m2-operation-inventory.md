# Инвентарь операций Rust-кандидата M2

Задание **M2.01.r01**, схема JSON inventory v1. Все 32 команды, поля запросов,
ответы, ошибки, transport status и критерии активации приведены в
[`rust-m2-operation-inventory.json`](rust-m2-operation-inventory.json).

## Квалификационная версия

Текущий forwarding candidate: **Linux ARM64**, revision
`08a7d2a6f9ec54c768b4af60fd7c02c3b2e060a7`. Release бинарник по стабильному пути
`rust/target/epic3-frozen/08a7d2a6f9ec54c768b4af60fd7c02c3b2e060a7/opencode-rust`,
SHA-256 `d8ad6e526ad2497f31fcfd00dab6090abe4993d9e7081f69563628d3d3226c18`.
Bridge entrypoint и поддерживающие tracked inputs сохранены по путям того же
frozen-каталога и перечислены с SHA-256 в JSON. Build provenance:
[`forwarding-build.json`](evidence/rust-m2-operations/forwarding-build.json).
Используемый build profile архивирует tracked Rust bridge/legacy/SDK inputs;
неизменённые dependency packages подключены из installed candidate tree.

Первоначальная версия `9b7bd37558cbf7a59f4e29d3ade2e280ffa44cdb` сохранена как
историческая, не как текущая квалификационная сборка. Её release SHA-256:
`8325e18cffe4cd197a8846efffe91db87db8747096f026121e2bbe992fde97fb`;
manifest — [`build.json`](evidence/rust-m2-operations/build.json). История
независимых попыток и замечаний сохранена в `inventory-attempt1.log` и
`inventory-attempt2.log`, `inventory-attempt3.json`–`inventory-attempt5.json`.
Отдельное свидетельство неизменённого JS echo baseline —
[`store-plugin-run.json`](evidence/rust-m2-operations/store-plugin-run.json).
Эти результаты не переносятся автоматически на forwarding candidate.

## Что исправлено в forwarding-кандидате

- HTTP command adapter сохраняет документированные поля операции, в том числе
  вложенные данные forms/permissions, `session.create` plugins/permissions и
  поля session/Instructions. Операция-владелец получает и проверяет исходные
  значения и типы; byte budget 1,048,576 относится к декодированному body,
  включая ровно 1,048,576 байт. Внутренний transport envelope не сокращает этот
  предел. Body на 1,048,577 байт отклоняется до JSON parse.
- Известный item retry в той же сессии проверяет identity до replacement text и
  resume, поэтому в рамках HTTP body лимита невалидная замена не меняет первое
  admission. Новый text выше лимита отклоняется. Unicode/JSON значения истории и
  Instructions остаются под исходной валидацией.
- Для Effect выбранной сессии SDK bridge вызывает `session.model.request` на
  первичном provider request: hook получает session/model, `kind: primary`,
  исходные headers и baseURL; проверенные возвращённые headers/baseURL используются
  в фактическом provider request. Этот путь зафиксирован в revision
  `1f2185e91b89755787cf7362cc0c63fdd9ee5b56`. Forwarding smoke не обращается к
  внешнему провайдеру и не доказывает live qualification.

## Публичные границы

Контрактные M2 routes — ровно `POST /experimental/m2/command` и
`GET /experimental/m2/events`; это не полный V2 HTTP API. Обычные Bearer-authenticated
`/api` form/permission adapters доступны без TUI opt-in. Более широкий Basic-authenticated
`/api` TUI adapter включается отдельно опциями `--tui-compat on --tool-policy none`.

Контракты JSONL/HTTP и истории версий: [M2A v1.1 + addendum v1.2](rust-m2a-public-contract.md),
[M2B v1.0 + addendum v1.1](rust-m2b-public-contract.md), [M3C v1.2](rust-m3c-public-contract.md).
M3C v1.2 уточняет joining, waits, prompt delivery и bounded drain observers,
заменяя на этих границах прежние M2F/H ожидания. `session.resume` может запустить
модель из сохранённой или пустой истории при отсутствии inbox item и передаёт ошибку
joined period. Невыбранное queued намерение `session.wake` process-local и может
потеряться при смерти процесса; durable execution claim возникает после выбора period. Формы, разрешения и Instructions
определены в [native form](rust-native-form-public-contract.md),
[native permission](rust-native-permission-public-corpus.md) и
[native instructions](rust-native-instructions-public-contract.md).

При отключённом permission профиле экспериментальная команда возвращает
HTTP 400 `PERMISSION_DISABLED` в command envelope с исходным `id`. Permission
`/api` permission adapters возвращают HTTP 501 для controls без профиля, кроме
двух pending-list операций. `permission.saved.list` требует профиль и возвращает
`PERMISSION_DISABLED`; пустой список без профиля дают только
`permission.request.list` и `session.permission.list`. `/api/session/{sessionID}/permission`
сначала проверяет сессию. Обычные Bearer `/api` form/permission adapters работают без opt-in; более широкий
TUI `/api` adapter использует Basic auth и требует указанные флаги. Уточнение 3-001
v1.2 ограничивает историческую HTTP 501 формулировку permission annex поверхностью
`/api`; обе поверхности описаны в JSON.
