# M0.03 — конечный reference root/TUI handler

**M0.03 принят; итоговое ревью CLEAR.** Профиль A–J
покрывает конечный результат строки M0.03: выбор сервера, directory/positionals,
запуск сохранённого TUI, локальные параметры и наблюдаемые ошибки/жизненный цикл.
Это приёмка reference characterization. Full CLI, exhaustive handler и Rust parity
остаются открытыми; `whole_handler_accepted:false` и whole_commands_accepted0 сохранены.

| Поверхность root | Принятый профиль |
| --- | --- |
| implicit managed startup/reuse |B|
| explicit server, connection/version outcomes |A/C/E|
| standalone, конфликт server/standalone |D/A05|
| directory omitted/absolute/relative/missing |A|
| existing session/location и unknown/invalid selection |F/J|
| continue latest matching/empty directory |G|
| prompt |H: baseline Home failure сохранён; existing-session success и явный Rust target delta|
| auto/yolo/dangerously-skip-permissions |I|

Все десять [дочерних qualifications](rust-m0r1-root-tui-qualification.json) связаны
с точными SHA и актами. Заявлены девять локальных параметров pinned root, включая
argument directory; не выдумываются root --agent/--model/--fork.
F/G подтверждают close/reopen как нормальное закрытие и повторный реальный запуск
на том же сервере/с retained client profile и tabs. Они не доказывают populated
history восстановления той же selected session или recovery после server restart.

## Что остаётся открытым и где

В [матрице](rust-m0r1-cli-profile-matrix.json) закрывается только root handler cell
`remaining:cli:$:handler` как scoped reference. Девять parameter residual cells
остаются **missing/partial**, сохраняя исходные IDs и input_variants. Точные A–J
uses связаны отдельно; unproven explicit true/false/negation, quoted-empty/missing
values и aliases -c/-s переданы M0.29. Ни один исходный вариант не удалён и не
получил недоказанный accepted status.

Существующие cross-cutting rows не меняются: config-location M0.27,
runtime/build-inputs и globals M0.28, option-rules/connections M0.29,
платформы M0.36. Полнота матрицы M0.30 и полный Rust CLI parity M6.12 открыты.
Исторический акт M0.02 относится к прежнему matrix SHA в Git; новая сверка имеет
отдельное qualification и не переписывает исходный producer/акт.

## Ограничения reference

Условия каждого A–J сохранены: настроенный source-dev runtime не является clean
portability; compiled version replacement имеет собственный Linux-профиль;
H01 functional FAIL (zero admission/provider, timeout/fallback) не переименован
в PASS. Rust bare prompt/delayed bootstrap — отдельный ограниченный delta H.
H target SIGTERM cleanup не устанавливает normal target quit. I cancellation и
ResourceWarnings раскрыты. G metadata-only reconciliation/evidence reuse раскрыты.
Все прежние failed attempts остаются failed.

Сверка использует принятые runtime evidence и J59.612с; новых runtime-сценариев не
добавляет. Mechanical inventory/reference/hash checks PASS, финальное reviewer CLEAR.
Следующая строка —
M0.04, reference mcp add по исходному порядку. M0–M8 не завершены.
