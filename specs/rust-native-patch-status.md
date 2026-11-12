# M4.04 — native patch

**M4.04 принят; PATCH01–06, briefs v1.0.2, ревью CLEAR.**

Rust-агент в logical-профиле `--tool-policy patch` выполняет инструмент
`patch {patchText:string}`: parser, подготовку, Add/Delete/Update/Move,
контекстное сопоставление, файловые операции и итоговые diffs. TS patch executor
не используется. Patch и write/edit разделяют упорядоченные блокировки путей.
Опциональный `--formatter-config` вызывает реальный зарегистрированный Formatter
через существующий мост после всех файловых операций.

**21/21 Native,2/2 unittest;20/20 Original** на pinned OpenCode
`3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`. Original использует настоящий
зарегистрированный patch и локальный model ID `gpt-native-patch`, при котором
исходные model hooks предлагают этот инструмент. Перед каждым случаем обе стороны
независимо восстанавливают весь fixture-каталог и журнал.

Сравнены точные before/after bytes и типы всех путей, success model content,
полные files metadata с patch/status/additions/deletions, порядок/cwd/env
форматтера. Для ошибок совпадают фаза/операция/ресурс, выполненные до сбоя
изменения и устойчивый текст. Только case16 сохраняет различающиеся OS diagnostic
bytes отдельно: сравниваются failed write/resource/completed suffix и реальные
эффекты, а не выдуманное совпадение системных сообщений.

Проверены multi-file add/update/delete, move с перезаписью, повторные updates и
однократное форматирование, context selector/EOF, exact-before-fuzzy, все исходные
Unicode-space mappings, append/no-LF, add overwrite, BOM/CRLF и heredoc/header.
Ошибки подготовки не меняют файлов. Ошибка применения оставляет выполненные
операции. Update→delete даёт post-apply reread failure при фактически удалённом
файле. Failed formatter может изменить bytes, сохранив pre-format diff — это
исходная семантика patch. Все7 recoverable errors продолжились PATCH_DONE и свежим
NEXT_DONE в той же сессии. Native-only none guard не создаёт tool result/изменений
и также допускает свежий текстовый запрос.

49 native и47 original запросов только к локальным fixture-провайдерам.
Два явных Agent.close: 0.520s, 0.367s, reply.ok/exit0/reap, закрытые pipes/readers,
без fallback/errors. Все6 наблюдавшихся поколений native test процессов остановлены;
это не полный census короткоживущих formatter subprocesses. Provider/thread/env/DB
cleanup подтверждён, Source helper очищен, health identity сервера сохранена.

Проверки на том же финальном бинарнике: Cargo build/fmt/clippy(-D warnings),
36 Cargo tests, bridge typecheck, canonical `bun run check`35/35;
retained write20, formatter10 и echo/cancel/coordinator6. Первый lifecycle-запуск
стенда был неуспешным из-за отсутствующего TMPDIR; после исправления повторены
только затронутые6 проверок, все прошли. Неуспешный receipt сохранён.

[Отчёт с hashes](rust-native-patch-qualification.json).
Полные private captures: `rust/target/qualification/native-patch-v100-r1` и
`native-patch-v102-r2`. Между этими прогонами production/binary не менялись;
добавлены две проверки и исправлено независимое сохранение completion в тесте.

Trusted owned fixtures; permission UI/filesystem sandbox и общая config discovery
остаются M4.07/.08 и M6. Combined coding tools/TUI и полная совместимость плагинов
не объявляются завершёнными. Следующий атомарный результат — M4.07 permission decisions/forms.
