# Публичная приёмка 5-002, версия 2

Заменяет v1. Публичные tests `test_native_missing_read.py` и observer этого сценария в `rust/e2e/tests/epic5-directory`. Сначала краткий план. Публичные инструкции `rust-native-jsonl-test-operation.md` и `rust-native-permission-test-operation.md`. Координатор предоставляет 5 прежних runtime-путей и `OPENCODE_EPIC5_PERMISSION_CONFIG` к JSON `{"projectID":"epic5-missing","agentRules":[{"action":"read","resource":"*","effect":"allow"}]}`. Запуск native включает `--permission-config` с этим путём. Fresh DB, локальный провайдер, временный проект, отсутствующий файл в уже существующем каталоге без похожих соседей.

- **MISS01**. `read` path `cases/missing-da77f4975c0049df84df93372a80f2f9.txt`. Native event имеет `isError:true`, `output` типа `error`, `code:"NOT_FOUND"` и `message:"File not found: cases/missing-da77f4975c0049df84df93372a80f2f9.txt"`.
- **MISS02**. Сообщение Original public history совпадает с `message`. Провайдер в обоих профилях получает точную компактную JSON-строку `{"error":{"type":"tool.execution","message":"File not found: cases/missing-da77f4975c0049df84df93372a80f2f9.txt"},"content":[]}`. В Rust `tool.completed.content` и `session.history` содержат тот же текст и call ID. Два запроса и `FILE_DONE`.
- **MISS03**. Свежий prompt даёт `NEXT_DONE` с третьим запросом, файлы и отсутствие цели сохранены.
- **MISS04**. До assertions сохранять safe actual observation, в том числе если сценарий завершится ошибкой. Успешный close, exit 0 в пределах десяти секунд для Rust, закрыты провайдер и каналы ввода-вывода. Original завершает свою группу штатно.

Публичный JSONL включает logical accounting, managed recovery и read policy. AST-проверка разрешена, runtime запускает координатор. Ожидания заданы точными значениями из профиля приёмки.

## Уточнение v2.1

После cleanup сбой фиксации наблюдений или записи файла завершает тест с failure. При первоначальном failure тест сохраняет первоначальную ошибку и сообщает вторичную через доступную диагностику. Свежий снимок при сбое сохраняется при доступной записи. Проверка остановки читателей сохраняется.
