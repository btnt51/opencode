# M4.05.a/b — нативный bash с отдельными pipe

**M4.05.a/b приняты; финальное ревью CLEAR.** BASH01–06,
briefs v1.0.4. Код находится в rust-continuation; TUI text-only по умолчанию сохранён.

Rust-агент с явным `--step-accounting logical --tool-policy shell` предоставляет
инструмент shell. Bash запускается через /bin/bash --noprofile --norc -c в собственной
process group. stdin/stdout/stderr — отдельные OS pipe; stdin закрывается для EOF,
оба выхода читаются без взаимной блокировки и передаются событиями tool.output.
Команда наследует окружение вызывающего агента; cwd задаётся явно либо берётся из
его настроенного проекта. Результат инструмента хранит stdout/stderr отдельно,
exit/signal, timedOut/cancelled/truncated. Сохраняется связанная история tool call.

## Проверено на Rust, затем сравнено с оригиналом

| Случай | Rust | Оригинальный OpenCode |
| --- | --- | --- |
| Вывод/cwd/env/EOF | exit0, точный stdout и131072 E в stderr до stdout, живой child при OUT, split UTF-8 Я без искажения, затем LAST | Те же bytes/маркеры/cwd/env/EOF, объединённый output |
| exit7 | Структурированный exit7, stderr отдельно; агент отвечает NEXT_DONE | exit7, те же компоненты output |
| SIGSEGV внутри bash | exit:null/signal11; тот же агент отвечает NEXT_DONE | status exited, поле exit не возвращается; сервер остаётся жив |
| Timeout | timedOut:true, группа прекращается; delayed marker отсутствует | status timeout, тот же marker отсутствует |
| Cancel | cancelled:true, interrupt settlement, NEXT_DONE в том же агенте; marker отсутствует | DELETE204 прекращает команду, marker отсутствует |
| Policy none | Shell не объявляется/не запускается, marker отсутствует, следующий запрос работает | Native protection case; прямой shell HTTP не объявляется проверкой LLM permissions |

Финальный native corpus: **1/1 unittest, шесть сценариев, 41.206s**,16 local
provider requests, без предупреждений. История, корреляция, продолжение в том же
процессе и отсутствие живых наблюдавшихся owned processes проверены.
Оригинал: **5/5** через настоящий публичный Shell API pinned baseline
3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a, отдельный временный source server.
Сравнение выполнено после рабочей Rust-реализации. Source server и его temporary
root очищены; его health identity не менялась после падения shell.

Source comparison использует тот же финальный native run и идентичные строки
команд, cwd и synthetic env. Подстановки путей не нужны. Original combined streams
и отсутствие signal поля не скрываются нормализацией. Потоковые chunks Rust
собираются ровно в финальный текст, включая Я, разделённый между двумя pipe writes.

Проверки: Cargo build/fmt/clippy(-D warnings), **36 Rust tests**, **6 существующих
echo/cancel/coordinator tests**, canonical **Bun35/35**. Полный реестр M0 не запускался.
[Краткий отчёт с hashes и исходами](rust-native-shell-qualification.json).
Полные provider/history/output и операционные логи приватно сохранены в
rust/target/qualification/native-shell-v104-r5; original comparison — v104-r5/original.

Ранние попытки сохранены: R1 обнаружил реальную потерю custom env, исправленную
generic inheritance; R2 указал на измерение задержки test dispatcher вместо live
streaming; R3 прошёл все сценарии с ResourceWarning от test handles. R4
прошёл без warnings; ревью выявило split-UTF8 дефект потоковых событий. Финальный
R5 после исправления повторяет corpus с разделённым Я и original comparison.

## Границы

Это opt-in trusted-host execution, а не готовый permission UI или sandbox.
Auto/none/echo и text-only TUI не получают shell автоматически. Tool JSON background
не поддерживается; валидный Bash с &/wait работает в foreground-вызове с group cleanup.
Интерактивного stdin нет. Удерживаются до262144 исходных байт на поток, лишние
данные продолжают вычитываться. Защита от намеренного kill-parent/host OOM относится
к M4.08/.12. Полный M4.05 и TUI/tools/permission integration остаются открытыми.
Обычные timeout/cancel/descendant cleanup также закрывают M4.05.b. Следующий
результат — M4.01: native read/list, затем отдельные coding/permission/TUI поставки.
