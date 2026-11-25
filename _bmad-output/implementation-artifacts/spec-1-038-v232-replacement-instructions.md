---
title: '1-038. Отказы при замене плагинов и изменении инструкций OpenCode 2.3.2'
type: 'chore'
created: '2026-11-25'
status: 'done'
route: 'oneshot'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

Зафиксировать на Linux ARM64 поведение OpenCode 2.3.2 при неудачной замене плагина и при отклонённых операциях с инструкциями сессии. Для этих входов нужны отдельные наблюдения на закреплённой ревизии форка.

</frozen-after-approval>

## Implementation Notes

Используем четыре неизменённых теста с закреплённым Bun 1.4.4, одноразовыми профилями и сетью loopback. В тестах инструкций наблюдаем подготовленные данные запроса. Провайдер модели не вызывается.

## Verification

Прошли четыре теста. После отказа замены команда не восстановилась. Тесты инструкций подтвердили подготовку контекста и ошибки для неизвестной сессии, некорректного ключа и слишком большого значения. Все три профиля удалены. Независимое ревью подтвердило границы наблюдений. Общая проверка `bun run check` прошла 35/35 с кешем typecheck. [Акт проверки](../../specs/evidence/rust-m0r3-plugin-rejections/replacement-instructions-v232/partial-checkpoint-attempt8.json).
