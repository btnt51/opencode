# OCN04-JOBS v1.0 · Публичные проверки

Сначала отправь план и дождись ответа. Допустимы только собственные тесты в `/home/btnt51/ai/opencode/rust/target/seq-refactor-worktree/rust/cli/tests/ocn04_jobs.rs`, `rust/e2e/tests/native-client-jobs/` того же дерева и замена устаревших TUI-проверок HTTP 501 в `rust/e2e/tests/native-client-session/test_native_client_session.py` (только строки 376–382, проверь теперь 200 и data=[] после подтверждения). Сохранить акт 4-020 и проверку Bearer. Допускается только одно изменение прежнего теста 4-020 согласно уточнению OJ05 ниже. Не искать и не читать production или существующие helpers, исключены introspection, приватные данные и БД. Разрешено читать только собственные файлы, разрешённые строки обеих прежних проверок и публичный договор `/home/btnt51/ai/opencode/specs/rust-m3-4-020-job-api-v1.1.md`. Запуски и сборки у координатора. Допустимы AST своих тестов и rustfmt своего файла.

Временные Git-проект, HOME/XDG, отдельный абсолютный путь DB вне проекта, только loopback. OPENCODE_RUST_HTTP_TOKEN — 40 случайных букв/цифр. OPENCODE_DISABLE_FREE_MODELS=1. Запускать

```text
$OPENCODE_RUST_BIN serve --port 0 --db DB --directory PROJECT --base-url http://127.0.0.1:PORT/v1 --model fixture --bun $OPENCODE_BUN --host $OPENCODE_BRIDGE_HOST --step-accounting logical --instructions v2 --instruction-config EMPTY_DIR --model-route openai-chat --tool-policy none --tui-compat on
```

Второй профиль меняет обе none/on на coding и добавляет --permission-config ABS_FILE с {"projectID":"ocn4","agentRules":[{"action":"*","resource":"*","effect":"ask"}]}. stdout ready {event:"ready",url} до 90 с, HTTP до 20 с. TUI Basic opencode:TOKEN. Без --tui-compat Bearer TOKEN. Остановка POST /experimental/m2/command с Bearer и {"id":"close","op":"close"}. Дождаться выхода, всегда очищать процессы и каталоги.

- OJ01. GET /api/experimental/job принимает sessionID, kind=shell|subagent|image|codemode, status=running|completed|error|cancelled, descendants=true|false. Фильтры пересекаются. Без sessionID descendants игнорируется. 200 {"data":[...]} с {kind:"shell",id,sessionID,shellID,command,status,time:{started,completed?},title?}, время Unix ms, без output.
- OJ02–03. POST /api/session {location:{directory:ABS_PROJECT}} создаёт root/other. POST {parentID:ROOT} создаёт child, аналогично grandchild. 200 {data:session}, GET /api/session/{ID} показывает parentID и расположение родителя и после restart. Пустой/нестроковый parentID 400, неизвестный 404. Не подавать prompt. Direct исключает детей, descendants включает саму сессию и обе глубины, исключает other. Global включает other.
- OJ04. Собственный Rust integration test-владелец через публичный JobRuntime с Recovery::Shell и Work future с управляемым завершением, реальным результатом и одноразовым артефактом. Запускается Python как отдельный процесс через OPENCODE_OCN_JOB_OWNER с ограниченными сроками и cleanup. Одновременные running и completed, один foreground невидим. Повторный GET сохраняет terminal, complete_background по notification_id убирает только его.
- OJ05–06. Проверить порядок, пересечения фильтров, все допустимые kind/status, пустые выборки, перезапуск сервера с живым владельцем. Bearer с descendants=true даёт 501, неверная авторизация 401, неизвестная Session 404, неверные или повторные и неизвестные ключи 400. Preview.9 проверит координатор.
- OJ07. Координатор компилирует тест через cargo test --release --offline --locked --test ocn04_jobs и запускает из rust/ python3 -B -m unittest discover -v -f -s e2e/tests/native-client-jobs -p 'test_*.py'. Укажи способ ручного использования владельца для PTY, не запускай сам.

### Операционное уточнение OJ04

Координатор компилирует собственный integration test владельца с --no-run. Запуск через `$OPENCODE_OCN_JOB_OWNER --ignored --exact ocn_job_owner --nocapture`. Через OPENCODE_OCN_PROFILE передаётся существующий абсолютный путь DB, OPENCODE_OCN_GATE_DIR содержит отдельный временный каталог, OPENCODE_OCN_JOB_CASES — JSON-массив {session_id,job_id,shell_id}. Индикаторы started.json, allow-background, owner.ready.json, release-JOB_ID, completed-JOB_ID.json, acknowledge-JOB_ID и acknowledged-JOB_ID задают порядок событий. Выполнять с конечным сроком 180 с. Перед очисткой завершить все запущенные работы.

### Уточнение OJ02–03, OJ05–06

В TUI on и coding с Basic запрос sessionID=ROOT&descendants=true возвращает 200 и подходящие Job самой ROOT, child и grandchild. В профиле без TUI с Bearer прежний 501 по 4-020. Проверять стабильность последовательности ID повторного одинакового запроса при неизменных данных и относительный порядок при фильтрации. После restart проверять состав, поля и родство. Конкретный порядок по времени, ID или родству не установлен.

### Профиль 4-020 и сборка OJ04–05

В e2e/tests/m3-background-job/test_m3_background_job.py разрешена только строка 316. Заменить статус 501 на 200 в этом сценарии для TUI on с Basic. Остальные проверки сохранить. Отдельно запустить профиль без --tui-compat, отправить Bearer Job GET с descendants=true и ожидать 501. Остановка сервера через Bearer не определяет профиль Job GET.

Использовать serde_json::Value для входного JSON без derive и дополнительных зависимостей. Применить rustfmt --edition 2021 к собственному файлу. Последний элемент массива — foreground, остальные работы запускаются в фоне. После освобождения всех работ проверить подтверждение отдельно выбранной фоновой задачи до подтверждения остальных.
