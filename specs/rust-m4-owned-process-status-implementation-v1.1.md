# 5-031 / M4.06.r02 — реализация v1.1

Кандидат `cf2a209e7433807ad0e449e9006ae01a13c0a22e`. Публичный JSONL Agent и явный logical shell profile из 5-030. Приёмка на Linux ARM64 с естественным exit 0 и одним timeout.

**STATUS01.** `shell.create` возвращает `status:"running"`. Пока release marker отсутствует, повторный `shell.get {shellID}` возвращает running с прежними ID, command, cwd, pid, metadata и `time.started`. Поля exit, signal и time.completed отсутствуют.

**STATUS02.** После release и естественного выхода get возвращает `status:"exited"`, фактический числовой exit. При естественном signal death status остаётся exited, signal содержит POSIX-имя и exit отсутствует. При timeout status timeout. Закрытие owner даёт killed, если запись ещё наблюдаема. При signal termination exit отсутствует. Started неизменен, `time.completed` в Unix ms не меньше started. Повторный get сохраняет terminal outcome и completed. Формат прежнего foreground tool result с числовым signal сохраняется.

**STATUS03.** Публиковать согласованную запись после действительного outcome и завершённого owned cleanup/reap. Running-ответ не содержит terminal fields. Неизвестный handle даёт NOT_FOUND, неверный тип входа INVALID_REQUEST. Guards и прежний foreground shell сохраняются.

Обновления в `rust/cli/src/agent/shell.rs` и только необходимой привязке операции. Worker и get используют согласованный snapshot одной registry record. Сохранить `ChildOwner` и владение лидером до последнего группового сигнала. Получить реальный exit outcome при безопасном наблюдении/окончательном reap, затем опубликовать поля вместе. Output cursor, stop и расширенные timeout/signal runtime cases принадлежат следующим историям.

Явные поля из pinned Original `packages/schema/src/shell.ts` и запись финального outcome в `packages/core/src/shell.ts`. Принятое наблюдение `specs/evidence/rust-m4-owned-process-spawn/attempt-01.json` содержит create и два running GET, exited/exit0/completed и cleanup. Акт `specs/evidence/rust-m4-shell-cancel/attempt-07.json` содержит реальные timeout и SIGTERM без значения exit. Условное отсутствие поля exit выведено из исходного контракта. Повторный Original run не нужен.

Обязательны Native status, spawn/guards, trusted shell regression, Rust build/fmt/test/clippy, canonical check и ревью. Тестовый владелец работает отдельно в `rust/e2e/tests/native-process/test_status.py`.
