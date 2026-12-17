# Реализация M5.15.r.stdio.connect-list v1.1

Текущий результат ограничен SL01–SL05. Продукт rust/target/seq-refactor-worktree. Изменения исполнителя только в rust/cli/src/. При доказанной необходимости согласовать изменения существующего bridge. Не добавлять второй backend конфигурации. Тесты пишет независимый тестировщик.

Зависимости M5.15.r000 и M4 приняты. В specs/evidence/rust-m5/6-016.stdio.connect-list/ см. reference.json и reference-process.json. Original 2.3.2 подтвердил запуск и запрет. После отключения Python и первый bwrap завершились. Второй bwrap находился в состоянии Z и был собран наблюдателем с PID 1. Не приписывать этот сбор Original. Дополнительный Original не нужен.

Добавить stdio в существующий продуктовый путь MCP. Для Native локальная команда берётся только из явно указанного OPENCODE_CONFIG, расположенного вне рабочего дерева. Требуется явный разрешающий --mcp-policy вне рабочего дерева. Политика CLI управляет запуском, permission-config управляет использованием инструмента. Поле CONFIG.sandbox.network.mcp.allow сохранено для сопоставления с исходным профилем. Оно не подменяет CLI-политику и не становится вторым новым механизмом допуска. Проект не предоставляет ни команду, ни недостающее разрешение. Без условий допуска локальный процесс не запускать. Существующий remote-контракт сохранить.

Использовать массив аргументов без интерпретации shell, реальную управляемую дочернюю команду и продуктовую изоляцию. Сеть по умолчанию отсутствует, рабочий каталог указан явно, среда фильтруется с сохранением явно объявленных переменных. Не ограничивать продукт именами Python, образца или маркера. Основание в версии 2.3.2 — packages/core/src/mcp/stdio.ts, client.ts, connection.ts и packages/core/src/sandbox.ts.

Схема и инструкции поступают только из настоящего обмена stdio. При завершении области владения закрыть stdin, освободить процесс и его ресурсы, сохранить shutdown M2A-07. Этапы закрытия по 2 с не задают общего норматива 4 с. Координатор проверяет новый публичный тест и неизменённый M4 HTTP MCP policy. Соседние call и cancel не квалифицируются.

## Публичный контракт M5.15.r.stdio.connect-list v1.1

Псевдоним 6-016.stdio.connect-list.

**SL01.** Новые файлы только в rust/e2e/tests/mcp-stdio-list/. Координатор предоставляет абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST, OPENCODE_TEST_MCP_STDIO_PYTHON (канонический исполняемый Python) и OPENCODE_TEST_MCP_STDIO_FIXTURE (неизменяемый образец с SHA-256 4646b390983bd28c10e1d15c1ec4bdf5502bf2e0fc2eccc8e9a044c1695856d2). Скопировать образец без изменений в собственный ROOT. Проверить SHA до и после. Приватные HOME/XDG/TMPDIR, синтетическая модель на loopback, никаких пользовательских данных.

**SL02.** CONFIG, POLICY, PERMISSIONS, существующий пустой каталог INSTRUCTIONS и БД находятся в собственном одноразовом окружении вне ROOT, кроме указанного ниже отрицательного случая. Содержимое CONFIG

```json
{
  "mcp":{"servers":{"echo":{
    "type":"local","command":["ABS_CANONICAL_PYTHON","ABS_ROOT/catalog-server.py"],
    "cwd":"ABS_ROOT","environment":{"MCP_CATALOG_MARKER":"local-catalog"},
    "codemode":false,"protocol":"legacy"
  }}},
  "sandbox":{"enabled":true,"network":{"tools":"none","mcp":{"allow":["echo"]}}}
}
```

POLICY содержит {"enabled":true,"allow":["echo"]}. PERMISSIONS содержит {"projectID":"p","agentRules":[{"action":"echo_echo","resource":"*","effect":"allow"}]}. Права на использование инструмента и sandbox allow в CONFIG не заменяют явное разрешение запуска через --mcp-policy.

Передать OPENCODE_CONFIG=ABS_CONFIG и синтетическую переменную MCP_CATALOG_PRIVATE=must-not-inherit. Команда

```text
BIN agent --db ABS_DB --directory ABS_ROOT --base-url LOOPBACK_V1_URL --model fixture-model --bun BUN --host HOST --step-accounting logical --instructions v2 --instruction-config ABS_INSTRUCTIONS --permission-config ABS_PERMISSIONS --tool-policy auto --max-steps 2 --timeout-ms 10000 --mcp-policy ABS_POLICY
```

Через публичные JSONL session.create и session.prompt получить один запрос синтетической модели. Ответить финальным текстом без вызова инструмента. Готовность Agent в пределах 70 с сообщает событие {"event":"ready","protocol":"m2a/2"}. В execution.completed на верхнем уровне проверить sessionID, itemID и числовое steps, равное 1. Дополнительные поля события допустимы.

**SL03.** catalog-events.jsonl содержит один start, правильный cwd, marker local-catalog, inherited равный false, отдельное пространство сети и последовательность initialize, notifications/initialized, tools/list. Сетевую изоляцию обеспечивает продукт. В запросе модели присутствует инструмент

```json
{"name":"echo_echo","description":"Return one message.","parameters":{"type":"object","properties":{"message":{"type":"string","description":"Catalog message"}},"required":["message"]},"strict":false}
```

Инструкции включают «Local echo catalog marker.». Нет tools/call.

**SL04.** В каждом отдельном профиле сохранить работающий образец SL01. Отсутствуют запуск, handshake, инструмент и его инструкции. Обычный запрос модели работает.

- Внешний CONFIG выбирает echo, внешняя POLICY имеет allow:[], проектный opencode.json содержит рабочую local-команду из SL02 и явно пытается разрешить echo через {"sandbox":{"enabled":true,"network":{"mcp":{"allow":["echo"]}}}}.
- Внешний CONFIG выбирает echo и содержит sandbox allow, --mcp-policy отсутствует.
- Внешняя POLICY разрешает echo, явный OPENCODE_CONFIG расположен в ROOT.
- Внешняя POLICY разрешает echo, OPENCODE_CONFIG отсутствует, local-команда только в проектном opencode.json.
- Внешний CONFIG содержит {"mcp":{"servers":{}}}. POLICY разрешает echo. Рабочая local-команда находится только в проектном opencode.json. Внешний документ не разрешает импорт проектной команды.
- Внешний CONFIG выбирает тот же канонический Python и тот же абсолютный путь к неизменённому образцу внутри ROOT. Изменить только cwd на другой заранее созданный доступный каталог тестировщика вне ROOT. Дополнительных доверенных корней для записи нет. Проверить отсутствие catalog-events.jsonl и в ROOT, и во внешнем cwd. Разрешение имени сервера не расширяет разрешённые корни.

**SL05.** При close проверить ответ с ok равным true и result равным null, код выхода 0 и очистку за 10 с. Положительный образец получает stdin EOF. Проверить исчезновение настоящего bridge-профиля до своей уборки. Координатор отдельно подтверждает прекращение процесса и сбор детей. Сбор усыновлённых сирот наблюдателем не приписывать продукту.

В продуктовом rust/e2e выполнить

```sh
python3 -m unittest discover -s tests/mcp-stdio-list -p 'test_*.py' -v
```

Не требовать нового /api/mcp или disconnect. Вызов, отмена и другие транспорты исключены.
