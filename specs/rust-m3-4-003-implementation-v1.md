# 4-003 / M3.06.r01 — требования к реализации, v1.0

- **ST-R01.** Каждому начатому Physical Attempt соответствует один primary stream request.
- **ST-R02.** События попыток и итоговые счётчики сохраняют связь с logical Step.
- **ST-R03.** После результата echo следующий Step передаёт связанный результат инструментального вызова в следующем запросе модели.
- **ST-R04.** Сохраняются default physical и явно включаемый logical профиль, оба транспорта и формы истории и событий.

К для версии 2.3.2 задаёт packages/core/src/session/runner/step.ts, SessionStep.attempt. Н — specs/rust-m0r1-step-attempt-qualification.json и его projection.json: у G01.1 один запрос и один logical Step, у G02.2 два запроса и один logical Step. Исторический baseline указан в акте. Различать primary requests, фрагменты SSE, повторные чтения событий и отдельное создание заголовка.

Rust M2 E031 на кандидате c35a133d1dd629189f1d93e62c4819735b253eb2 включал ordinary prompt и echo continuation. Применимые результаты прежних M3B/D описаны в specs/rust-m3b-status.md и specs/rust-m3d-closure.md. Проверить на текущей сборке обычный успешный ответ, echo и фиксированный локальный сценарий 503→success. Последний иллюстрирует номера попыток и шага, но не закрывает retry-политику 4-010.

В continuation-worktree проверить physical путь в rust/cli/src/agent.rs, logical integration в agent/logical.rs, общий драйвер в session_step.rs и применение публичными адаптерами. Изменения кода и тестов нужны при конкретном разрыве. Выполнить пять существующих публичных сценариев из tester brief. Сохранить хеши, результаты и независимое ревью. Recovery и incomplete-stream continuation вне этой поставки.
