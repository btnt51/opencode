# M4.03.a — native write/edit без включённого форматтера

**M4.03.a принят; финальное ревью CLEAR.**
WRITE01–06, briefs v1.0.1. Существующий Rust-агент с явным
`--step-accounting logical --tool-policy write` предоставляет write и edit.
Файлы изменяются нативным Rust, без shell/TypeScript-исполнителя.

## Реальные изменения файлов

20 native invocations, **2/2 unittest**, 30.137s,47 запросов
только к локальному провайдеру. Две проверки none-policy подтверждают отсутствие
записи и утечки результата плюс новый ответ в той же сессии/процессе.
Остальные **18/18** сравнены с зарегистрированными write/edit оригинального
OpenCode, commit3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.

Каждый случай начинается с собственного неизменяемого recipe. Перед Native и перед
Original recipe восстанавливается независимо: оригинал не получает уже изменённый
Rust файл. Проверены точные before/after bytes, типы, неизменность остальных путей,
model text и для edit — весь files metadata, включая patch/status/additions/deletions.

| Группа | Проверено |
| --- | --- |
| Write | Родительские каталоги/UTF8 Я🙂, нулевой файл, перезапись/BOM, абсолютный owned внешний путь |
| Edit | Unicode, неперекрывающийся replaceAll, неоднозначность/нет совпадения/отсутствующий файл/неизменная или пустая строка |
| Совместимость замены | BOM/CRLF, smart quotes/minus/NBSP, приоритет exact над normalized, fallback trailing whitespace |
| Diff | Нативный generic Myers,4contextlines, два раздельных hunk и no-final-LF markers; patch применяется к BOM-free text, BOM сохраняется отдельно |
| Ошибки | Parent-file/directory IO_ERROR; все7 recoverable errors сохраняют fixture и допускают свежий NEXT_DONE в том же процессе/сессии |
| История/провайдер | Correlated tool content/callID; output/isError/metadata не передаются в provider messages |

Source comparison сохранён в native-write-v101-r4; финальный native run — r5.
Повторно проверено совпадение всех literal arguments, reset recipes, before/after
снимков и production/binary hashes. После Source comparison менялись только
исключительные пути сохранения evidence/cleanup тестов. Оба native агента закрылись
public close/exit0≤10s; все5 наблюдавшихся поколений процессов больше не выполняются.
Source helper/server root очищен; health identity сервера сохранена.

Проверки: build/fmt/clippy(-D warnings), **36 Cargo tests**, canonical **Bun35/35**.
На том же бинарнике прошли регрессии **read3**, **search19**, **shell6**,
**echo/cancel/coordinator6**. Новый test suite импортирует документированный
[Agent transport API](rust-native-jsonl-agent-api.md); существующий транспорт получил
только публичный alias, без изменения поведения.
[Краткий отчёт с hashes](rust-native-write-qualification.json).
Полные provider/history/filesystem/patch/процессные captures остаются приватно в
rust/target/qualification/native-write-v101-r1…r5; ранние сбои стенда сохранены.

## Следующий атомарный результат

[M4.03.b принят](rust-native-formatter-status.md): реальный formatter hook прошёл
10 Native/10 Original. Родитель M4.03 закрыт; следующий результат — M4.04 patch.
Приведённые выше20 случаев относятся именно к профилю без форматтера. LSP/snapshot/undo/watch notifications уже отложены в исходных
write/edit leaves и не объявляются реализованным исходным поведением.

Режим trusted-host, включая явно разрешённые внешние пути; permission UI/sandbox
остаются M4.07/.08. Есть process-local сериализация cooperating same-path операций;
внешние писатели и crash-replay idempotency здесь не квалифицированы. Совместная
доступность read/search/write/shell в coding/TUI пути остаётся отдельным результатом.
