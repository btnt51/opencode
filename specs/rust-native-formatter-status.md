# M4.03.b — форматирование после native write/edit

**M4.03.b и родитель M4.03 приняты; ревью CLEAR.**
FMT01–06, briefs v1.0.1. Rust выполняет write/edit, удерживает блокировку пути,
вызывает зарегистрированный Formatter.Service оригинального SDK через узкий мост,
повторно читает файл и строит окончательный diff.

В logical write-policy добавлен `--formatter-config /absolute/config.json`.
Файл содержит только `{"formatter": false|true|MAP}` по исходной схеме.
Без флага сохраняется принятый профиль M4.03.a. Конфигурация и реальный
ConfigFormatterPlugin активируются до READY; ambient config discovery остаётся M6.

**10/10 Native и 10/10 Original** на pinned OpenCode
`3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`. Перед каждым вызовом независимо
восстанавливаются весь fixture-каталог и журнал. Сравнены точные before/after bytes,
model content, порядок команд, абсолютный target, cwd, inherited/configured env.
Для edit совпали целиком files metadata, patch/status/additions/deletions.

Проверены создание/перезапись, edit и изменения форматтером других строк,
BOM/CRLF, disabled/неподходящее расширение, остановка на первом exit0,
nonzero → следующий форматтер, частичная запись при nonzero без отката/BOM-repair,
recoverable NO_MATCH без вызова форматтера и свежий запрос в той же сессии.
История и следующий provider request сохраняют только корректный tool content/callID.
21 запрос только к локальному провайдеру; внешние модели не использовались.

Финальный Native прогон: 1/1 unittest,10 случаев. Явный Agent.close прошёл
за 0.671s с reply.ok/exit0/reap, закрытыми pipes/readers, без fallback/errors.
Все3 наблюдавшихся поколения процессов больше не выполняются. Это наблюдение
не заявляет полноту учёта короткоживущих formatter subprocesses.
Source helper очищен, идентичность работающего тестового сервера сохранена.

Проверки: Cargo build/fmt/clippy(-D warnings),36 Cargo tests; bridge typecheck;
canonical `bun run check`35/35. На том же бинарнике прошли write20, read3,
search19, shell6, echo/cancel/coordinator6 и три bridge-проверки
promise/effect reentry, instance capacity и cleanup/finalizers.

[Отчёт с hashes](rust-native-formatter-qualification.json).
Полные captures и ранние неуспешные прогоны стенда сохранены приватно под
`rust/target/qualification/native-formatter-v101-r1…r3`.

Изменения файлов и diff остаются Rust; команды форматтера выполняет реальный
зарегистрированный исходный сервис. Общая config discovery, полная совместимость
плагинов, permission UI/sandbox и сквозной coding/TUI сценарий остаются своими
задачами M5/M6, M4.07/.08 и M3. Следующий атомарный результат — M4.04 patch.
