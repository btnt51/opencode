# Как проверить OCN-01 на Linux ARM64

Используется клиент [preview.9](https://github.com/anomalyco/opencode/releases/tag/cli-rs-v0.1.0-preview.9) из GNU-архива для aarch64. Сверить SHA-256 по [карте эпика](SPEC.md). Понадобятся только исполняемый файл клиента и соседний opencode.version. Комплектный сервер не использовать.

## Подготовка

В управляющем репозитории задайте абсолютные пути в переменных OPENCODE_NATIVE_BIN и OPENCODE_BUN. Нужны Bun 1.4.2, Rust 1.85.1, Python 3, bubblewrap, зависимости Cargo из lockfile и уже установленный SDK в rust-continuation. Не подмешивайте пакеты из управляющего дерева в SDK этой ветки.

```bash
root=$PWD
product=$root/rust/target/seq-refactor-worktree/rust
anchor=$root/rust/target/continuation-worktree
export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$product/target}"
cd "$product"
cargo build --offline --locked --release --bin opencode-rust
cargo test --offline --locked --release --test m3_background_job --test m3c_coordinator
export OPENCODE_RUST_BIN="$CARGO_TARGET_DIR/release/opencode-rust"
export OPENCODE_M3_JOB_OWNER="$(find "$CARGO_TARGET_DIR/release/deps" -maxdepth 1 -type f -executable -name 'm3_background_job-*' -print -quit)"
```

Если каталог сборки содержит несколько версий владельца Job, укажите путь к исполняемому файлу из вывода текущего cargo test. Часть Rust-проверок помечена ignored, так как их запускает Python с временными ресурсами.

## Публичный сценарий

В отдельном пространстве имён Linux с включённым только loopback и временными HOME, XDG и TMPDIR подключите каталог "$product/bridge-host" поверх "$anchor/rust/bridge-host" в режиме только чтения. Так устроен запуск сохранённых проверок в rust/target/epic-6-evidence/ops/run.sh. Не выполняйте mount в основной системе. Другой вариант — скопировать неизменённый bridge-host во временное дерево с тем же относительным расположением зависимостей.

```bash
export OPENCODE_BRIDGE_HOST="$anchor/rust/bridge-host/main.ts"
python3 -B -m unittest discover -v -f -s e2e/tests/native-client-session -p 'test_*.py'
```

Набор создаёт временные сервер, модель и файловый проект. Проверяются команды run обеих форм, фактическое ожидание, разрешения, история и выдача фоновых задач до подтверждения. Для повторения прежней проверки 4-020 подключите неизменённый Promise-клиент 2.3.2 и штатные операторы только к тестовой БД.

```bash
export PYTHONPATH="$root/rust/target/tui-python-deps:$product/e2e"
export OPENCODE_M3_CLIENT_ENTRY="$root/packages/client/src/promise/index.ts"
export OPENCODE_M3_JOB_OBSERVER="$root/specs/evidence/rust-m3-background-job/observe.py"
export OPENCODE_M3_JOB_FAULT="$root/specs/evidence/rust-m3-background-job/fault.py"
python3 -B -m unittest discover -v -f -s e2e/tests/m3-background-job -p 'test_*.py'
```

## Отдельная проверка в терминале

Для PTY используйте те же флаги, что в [публичном задании](../../../specs/rust-ocn-01-tester-v1.0.md). Передайте клиенту временный OPENCODE_PASSWORD. В каталоге тестового проекта запустите `"$OPENCODE_NATIVE_BIN" --server "$URL" --prompt ONE` с адресом из события ready.

1. Введите TWO и перезапустите сервер с той же БД. С новым адресом и `--session "$SID" --prompt THREE` проверьте историю на экране и все три сообщения у модели.
2. Удержите поток после первого фрагмента, прервите его Esc с подтверждением. Проверьте событие session.execution.interrupted, отсутствие ошибки wait и возможность нового ввода.
3. В профиле read разрешите чтение тестового файла один раз. До подтверждения модель не должна получить содержимое. После подтверждения проверьте маркер во втором запросе модели и завершение на экране. Заново откройте сессию. Проверьте выдачу /message, карточку инструмента и итоговый ответ.

## Результат на сборке 090533cee3

[Акт OCN-01](../../../specs/evidence/rust-native/OCN-01/attempt-07.json) подтверждает сохранённый результат read и итоговый ответ на экране после повторного открытия. Отдельной карточки инструмента в видимой области не было. Первый Esc показывал подсказку о подтверждении, второй прерывал запрос. Последующий ввод сработал, хотя запрос подготовки отката получил 501. В списке задач фильтр `status=running` с `descendants=true` также дал 501. Эти границы выделены в OCN-03 и OCN-04.
