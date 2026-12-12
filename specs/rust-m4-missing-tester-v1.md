# Публичная приёмка 5-002, версия 1

Новый файл теста под `rust/e2e/tests/epic5-directory/`. Перед записью предоставить план. Публичный JSONL read policy, локальный provider, отдельный каталог `cases/` вне репозитория и новая БД. Допустимо переиспользовать публичную test fixture 5-001. Координатор предоставляет `OPENCODE_RUST_BIN`, `OPENCODE_BUN`, `OPENCODE_BRIDGE_HOST`, `OPENCODE_EPIC5_PROJECT` и `OPENCODE_EPIC5_ARTIFACTS`. Существующие имена в `cases/` отличаются от имени запроса.

- **MISS01**. Provider вызывает `read({"path":"cases/missing-da77f4975c0049df84df93372a80f2f9.txt"})`. Событие `tool.completed` имеет `isError:true`, `output` типа `error`, код `NOT_FOUND` и сообщение `File not found: cases/missing-da77f4975c0049df84df93372a80f2f9.txt`. `content` равен сообщению, без завершающего LF.
- **MISS02**. История и второй запрос модели содержат этот же текст и call ID. После двух запросов результат модели `FILE_DONE`.
- **MISS03**. Свежий prompt в той же сессии даёт `NEXT_DONE` и третий запрос к модели. Снимки файлов до/после совпадают, отсутствующий файл не появляется.
- **MISS04**. Записать фактическое наблюдение перед assertions и выполнить публичный close с `ok:true`, `result:null`, exit 0 не позднее 10 секунд. Провайдер и каналы завершены.

JSONL параметры `--step-accounting logical --restart-recovery managed --tool-policy read --max-steps 4 --timeout-ms 5000`. Можно проверять AST. Runtime запускает координатор. Original сравнивается по ошибке, model history, эффектам и lifecycle.
