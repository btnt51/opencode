# M0.03.a — explicit-server root/TUI reference принят

Приняты пять случаев по briefs v1.0.2. Использованы неизменённые CLI, TUI и server
закреплённого v2 `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.
Это reference исходного поведения, не новая Rust-функция и не полный M0.03.

| ID | Наблюдённый результат |
| --- | --- |
| A01 | Явный server: Home/composer показывает каталог запуска |
| A02 | Абсолютный directory: Home/composer показывает выбранный project |
| A03 | Относительный ../project даёт тот же выбранный project |
| A04 | Отсутствующий каталог: exit1, zero HTTP trap requests, TUI не запускается |
| A05 | --server + --standalone: exit1, ожидаемая диагностика, zero trap requests |

Повторный полный прогон **5/5 за121.241с**. Для трёх успехов один VT-кадр120×30
содержит `Ask anything…`, `commands` и ожидаемый полный путь. PID server совпал
в HTTP /api/info до/после клиента. Все три клиента и сервера завершились0/без
сигнала, server естественно после stdin EOF; timeout/fallback отсутствуют.
Owned case directories удалены. Root сверил все5record, отсутствие missing
observations, наличие raw файлов, HTTP bodies и frames. Исходный baseline tracked
source и test source неизменны в течение принятого прогона.

Канонический Bun check35/35, Python AST PASS, итоговое затронутое ревью CLEAR.
Начальный диагностический прогон тоже дал5/5 за124.175с, но не принят: не все
нужные наблюдения были сохранены. Он оставлен локально; недостающее не восстановлено
задним числом. Вместо него получен свежий полный прогон.

[Qualification](rust-m0r1-root-tui-a-qualification.json) фиксирует SHA.
[Публичный архив](evidence/rust-m0r1-root-tui-a/public-observations.tar.gz) содержит
21файл: observations/HTTP bodies/stdio readiness, operation, unittest outcome,
root audit и VT frames. Private raw stdout/stderr сохранены локально под
rust/target/qualification/m0r1-root-tui-a-v102-r2/observations; их SHA есть в audit,
но сами raw diagnostics в публичный архив не входят.
Пример фактического [A01 frame](evidence/rust-m0r1-root-tui-a/A01-frame.txt).

## Повторный локальный запуск

Из continuation-worktree/rust/e2e при доступном baseline и pyte:

```sh
PATH=/home/btnt51/.bun/bin:/home/btnt51/.nvm/versions/node/v24.21.0/bin:/usr/local/bin:/usr/bin:/bin \
PYTHONPATH=/home/btnt51/ai/opencode/rust/target/tui-python-deps \
ROOT_TUI_ARTIFACT_DIR=/tmp/root-tui-reference-replay \
ROOT_TUI_COMMAND_JSON='["/home/btnt51/.bun/bin/bun", "--no-env-file", "--preload", "/home/btnt51/ai/opencode/rust/target/v2-baseline/node_modules/.bun/@opentui+solid@0.5.10+b80727ad73327db2/node_modules/@opentui/solid/scripts/preload.js", "/home/btnt51/ai/opencode/rust/target/v2-baseline/packages/cli/src/index.ts"]' \
python3 -B -m unittest discover -s tests/cli-root-tui -p 'test_*.py' -v
```

Тесты создают собственные config/XDG/test-home и loopback servers; реальный HOME
сохраняется, внешние provider credentials/model calls отсутствуют. Установленный сервис не является
endpoint этих проверок. Требуются разрешённые loopback sockets/PTY.

Родитель M0.03 открыт: managed service missing/reuse/version replacement,
standalone lifecycle, explicit auth/transport/version errors, session/continue/
prompt/reopen и оставшиеся root options ещё не приняты этим блоком.
Следующий результат — M0.03.b: source/local managed service missing/reuse;
его конечный контракт фиксируется до тестов. Full CLI/M0/native parity открыты.
