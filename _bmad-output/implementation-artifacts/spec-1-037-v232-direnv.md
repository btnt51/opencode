---
title: '1-037. Direnv на базе форка OpenCode 2.3.2'
type: 'chore'
created: '2026-11-24'
status: 'done'
route: 'oneshot'
review_loop_iteration: 1
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

Подтвердить на Linux ARM64, что неизменённый Direnv 0.1.2 активируется на закреплённой базе форка OpenCode 2.3.2 и передаёт значение из одобренного тестового .envrc в реальный shell. Для новой ревизии нужен отдельный запуск. Прежнее наблюдение относится к опубликованному CLI 2.3.1.

</frozen-after-approval>

## Implementation Notes

Применяем существующий HTTP-сценарий со своим каталогом конфигурации и частной сетью. Вход для Bun привязан к точному Git checkout базы форка.

## Verification

На Linux ARM64 неизменённый Direnv 0.1.2 активировался на исходном CLI форка 2.3.2. Shell напечатал `direnv-231`, завершился с кодом 0, удалился с HTTP 204 и затем вернул HTTP 404. После завершения сервера соединение отклонено с ECONNREFUSED. Каталог профиля удалён. Общая проверка прошла 35/35. [Наблюдение и ревью](../../specs/evidence/rust-epic1-v232-reference/direnv-fork-partial-checkpoint-attempt13.json).

## Review Triage Log

В успешном запуске строка готовности получена целиком, поток вывода закрыт, хвост занял 43 байта ASCII. Для диагностики будущих сбоев рецензент отметил обработку фрагментов строки, ограничение ожидания потока вывода и ограничение UTF-8 после декодирования. История 1-037 остаётся открытой.
