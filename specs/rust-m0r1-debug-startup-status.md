# M0.01 — debug early-startup reference принят

Принят ограниченный reference-профиль контракта 1.0.1, исправления по briefs 1.0.2.
Это завершение M0.01, не полный CLI/M0 и не Rust parity.

Сохранённый runtime: 20 групп, 20 серверов, 60 CLI, 120 HTTP, 629.199 с.
Независимые исправленные проверки — 17/17; повтор отчёта из архива — 17/17;
канонический Bun check — 35/35; AST 11 Python helpers; итоговое затронутое ревью CLEAR.
Аудит на момент capture: 154 поколения процессов и 19104 пути отсутствуют,
100 обязательных external mappings совпадают, 1522 защищённых входа неизменны.
Sampling не исчерпывающий. Исходные report/audit и их pending-флаги не переписаны:
внешняя приёмка записана в [qualification](rust-m0r1-debug-startup-qualification.json).

После capture исправлен только startup_capture.py: неожиданный integration HTTP
status немедленно завершает activation ошибкой; наблюдённый ответ сохраняется.
Тестер отдельно проверяет terminal JSON и отклонение 500→200. Успешный исторический
путь не менялся; повторного runtime capture исправленного producer не было.
Оба набора source hashes приведены в qualification. Six-default фаза и runtime
503 retries не объявлены наблюдавшимися; conformance vectors остаются синтетическими.

## Воспроизведение публичных проверок

[Архив](evidence/rust-m0r1-debug-startup/public-observations.tar.gz) содержит report,
public audit, frozen inputs/expected и captured source manifest. Raw capture в архив
не входит и остаётся локальным evidence в rust/target/qualification.

Распаковать архив в отдельный каталог. Из rust/target/continuation-worktree/rust/e2e:

```sh
DEBUG_STARTUP_REPORT=/tmp/rust-startup-public-replay/report.json \
DEBUG_STARTUP_AUDIT=/tmp/rust-startup-public-replay/public-audit.json \
python3 -B -m unittest discover -s tests/cli-debug-startup -p 'test_*.py' -v
```

Inputs/expected должны оставаться по исходным путям в continuation-worktree/specs,
зафиксированным в report, с SHA из qualification. При переносе всех четырёх путей
в /tmp получено 16/17: намеренная проверка fixture path binding отвергает новый
путь. Это не переносимый fresh runtime replay; команда проверяет публичные
исторические наблюдения. Для новой машины требуется исходная структура путей.

Следующая задача — M0.02: конечная матрица оставшихся CLI-профилей.
