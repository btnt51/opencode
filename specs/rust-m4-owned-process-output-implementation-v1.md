# 5-032 / M4.06.r03 — реализация v1

Кандидат `d3b5618d9adad6ef3225f14200ce75f2bd68fb00`. Публичный JSONL Agent и явный logical shell profile из 5-030. Новый вход `shell.output {shellID,cursor?,limit?}` возвращает `{output,cursor,size,truncated}`. Cursor/limit — целые числа ≥0, defaults 0/65536.

**OUTPUT01.** Owned command `printf 'A\n'; /usr/bin/sleep 0.15; printf 'B\n' >&2; /usr/bin/sleep 0.15; printf 'ЯZ\n'` даёт восемь bytes combined output. После естественного выхода default возвращает `"A\nB\nЯZ\n"` и cursor8. Параметры 0/2 → `"A\n"`/2, 2/2 → `"B\n"`/4, 4/1 → `"Я"`/6, 5/2 → `"Z"`/7, 4/0 → empty/4, 8/1 и 99/1 → empty/8. Все size8, truncated false. Повторный read возвращает тот же результат. Использовать byte cursor и pinned escape/partial UTF-8 правила.

**OUTPUT02.** Сохранить очередность stdout/stderr через единый OS stream для direct process capture. Прежний foreground shell сохраняет отдельные streams. Unknown ID даёт NOT_FOUND, неверный тип или отрицательные параметры дают INVALID_REQUEST. Удержание bytes ограничено. При превышении capture capacity результат явно обозначает truncation. Полная квалификация лимитов принадлежит 5-040.

**OUTPUT03.** Read не потребляет данные и не меняет stable ID, status, timestamps, outcome или fixture. Публиковать terminal status после drain и owned cleanup/reap. Сохранить существующий guards/cleanup и область владения. Публичный stop не входит.

Production scope `rust/cli/src/agent/shell.rs` и `rust/cli/src/agent/execution.rs`. Возвращать только четыре публичных поля. Не использовать два отдельно вычитанных потока для определения порядка. Использовать согласованный snapshot capture и состояния, без unbounded memory/spill. Exact ranges, defaults и UTF-8 из pinned `packages/core/src/shell.ts` и `packages/schema/src/shell.ts`. Прежний акт spawn подтвердил только полную страницу. Координатор проверяет восемь GET окон в одном targeted Original запуске и фиксирует фактический expected JSON.

Обязательны Native windows/typed errors, spawn/status и trusted shell regressions, Rust build/fmt/test/clippy, canonical check и ревью. Тестовый владелец работает отдельно в `rust/e2e/tests/native-process/test_output.py`.
