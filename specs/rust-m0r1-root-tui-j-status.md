# M0.03.j — ошибки явного выбора сессии

ROOTJ01–03, briefs v1.0.1. Runtime PASS; итоговое runtime/archive review CLEAR, профиль принят.
Pinned v2 `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`, accepted source-dev runtime.
Это reference qualification, не Rust parity. Production и прежние helpers не менялись.

**1/1 unittest, два случая,59.612с,exit0.** Один настоящий stdio-server и пустая
sentinel-сессия; отдельные client-state home/config/XDG без сохранённых tabs.

| Случай | Независимый public GET | Реальный TUI | Quit,с |
| --- | --- | --- | --- |
| ses_rootj_missing |404 SessionNotFoundError, точные ID/message|Session not found: ses_rootj_missing → Home|0,591|
| rootj-invalid |400 InvalidRequestError, kind Params, точный validation message|Expected a string starting with "ses" / at ["sessionID"] → Home|0,474|

[Unknown frame](evidence/rust-m0r1-root-tui-j/rootj01_unknown-frame.txt),
[invalid frame](evidence/rust-m0r1-root-tui-j/rootj02_invalid-frame.txt).
Home включает Ask anything… и owned cwd/commands footer в одном кадре, наблюдён
одновременно с error или позже. Toast disappearance не требуется. Public probes
не объявляются трассой запросов CLI. CLI не завершался ранней usage-ошибкой.

До/после каждого случая public inventory содержит ту же sentinel с ID/title/location;
её detail доступен, messages[]/inbox[], active{}. Version local/PID/URLs неизменны.
Ни prompt, ни модель, ни инструменты не запускались; реальные ключи не использованы.
Клиенты exit0/no signal/no timeout/fallback, quit <=10с от Ctrl-X.
Server stdin EOF natural exit0 за0,368с; внешний observer подтвердил живое поколение
и его завершение. Terminal audit: owned root/server PID отсутствуют, live candidates[];
coordinator ничего дополнительно не удалял/не завершал. Missing observations[].

## Проверки и происхождение oracle

ROOTJ02 впервые снят отдельным coordinator capture v1.0.0: HTTP400 JSON и реальные
кадры определили oracle v1.0.1. Capture не является unittest/приёмкой. Его клиент0,
сервер natural0 за0,365с, root удалён; отдельный внешний audit подтверждает отсутствие
owned actors/root. Исходные executed briefs и capture script сохранены.

До первого полного прогона исправлены статические дефекты теста: последовательность
error→Home, лишний key-ack oracle, bounded timeout/fallback, owned-root cleanup,
полнота failure evidence и ошибка preflight plumbing. Analyst перепроверил ROOTJ03;
контракт/число случаев не расширялись. Неуспешных live unittest-прогонов J не было.

AST/неопределённые global names/diff PASS; affected static review CLEAR.
Canonical Bun35/35,3.351с, все35cached. Новые dependencies не установлены;
pytest/pyflakes не требуются для stdlib unittest. F/A не повторялись: shared helpers,
production и их runtime bindings неизменны; это не новый combined regression pass.

[Qualification](rust-m0r1-root-tui-j-qualification.json),
[manifest](evidence/rust-m0r1-root-tui-j/manifest.json),
[архив](evidence/rust-m0r1-root-tui-j/public-observations.tar.gz):74 public members,
88 hash bindings, включая private PTY/stderr. Public HTTP bodies/chronological
frames/VT selections, actual lifecycle, runtime/provenance, frozen executed briefs/
tests/coordinator scripts доступны; raw private streams остаются в ignored Q.
Synthetic credential redactions сохраняют original/public SHA.

Повтор из C/rust/e2e с localhost, approved env/argv/runtime в operation.json,
PYTHONPATH pyte+tests/cli-root-tui и запущенным observer:
`python3 -B -m unittest -v test_root_session_errors.RootSessionErrorTests.test_unknown_and_invalid_session_errors_preserve_home`.
Source preflight status без explicit preload; version с accepted prefix. Startup90с,
quit10с от Ctrl-X, natural server EOF10с. Fallback не устанавливает успех.

J и конечная [сверка родителя M0.03](rust-m0r1-root-tui-status.md) приняты.
Следующая строка — M0.04, reference mcp add.
