# 4-011 / M3.06.r03 v1 — allowance после нового user input

AR-R01. Изменение допуска происходит при продвижении нового пользовательского ввода. Admission само по себе не запускает дополнительный model Step в удерживаемом period. AR-R02. При исходном лимите 1 после продвижения steer разрешается Step 2 в том же периоде. AR-R03. Retry ID сохраняет первый текст; завершённый tool result остаётся перед steer в следующем model context.

Сопоставить результаты с 4-007 и pinned Original 2.3.2 test «resets the configured step allowance when steering input promotes». M0 history-reload подтверждает порядок, но не allowance; для этой границы допустим узкий reference запуск. Переиспользовать M2G/M2H public cases. Production только при реальном нарушении: agent.rs, agent/execution.rs (и tui_api.rs лишь при нарушении normal HTTP path).
