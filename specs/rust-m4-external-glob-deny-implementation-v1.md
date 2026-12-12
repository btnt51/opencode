# Реализация 5-013 / M4.07.r02.search-permission.12-glob-deny, версия 1

Попытка 1. В inventory search permission case12 выбран один `glob` на принадлежащем проверке обычном sibling-каталоге вне проекта. Входные M0.41 и M0.57 приняты.

**EXTDENY01**. Настроить allow для project glob и явное deny для `external_directory` по ресурсу `ABS_EXTERNAL + "/*"`. Путь абсолютный и лексически нормализованный. Аргументы `glob({"pattern":"*","path":ABS_EXTERNAL})`. Инструмент объявлен. Вызов завершается recoverable error без permission ask, enumeration result или эффекта. Native `output` равен `{"type":"error","code":"PERMISSION_DENIED","message":"Permission denied: external_directory"}`, durable row сохраняет `isError:true`. Completion/history/provider содержат одинаковую строку.

```text
{"error":{"type":"permission.rejected","message":"Permission denied: external_directory"},"content":[]}
```

**EXTDENY02**. Filename `outside.txt` и строка `OUTSIDE_SENTINEL` отсутствуют в model-facing output. Сохраняется call ID. Два requests доходят до `SEARCH_DONE`, отдельный новый prompt в той же Session и процессе доходит до `NEXT_DONE`.

**EXTDENY03**. Снимки project/external совпадают. Сохраняются фактические observations до assertions, первичная ошибка при сбоях capture и независимый cleanup. Public close/reap, exit 0 за 10 секунд, закрытие provider/pipes/readers. Ранее согласованные project glob и provisional external guards сохраняют прежние исходы.

Pinned Original 2.3.2 glob вызывает `FileAccess.resolve` и `authorizeExternal` до glob permission и поиска. Внешний ресурс строится из пути каталога с `/*` и нормализацией разделителей. `Permission.BlockedError` даёт `Permission denied: external_directory`, `session/to-session-error.ts` классифицирует как `permission.rejected`. C1 case12 закрывал provisional guard только на Native. Нужен один Original пробный вызов для конкретного deny, истории, no-effect и continuation, изолированным оператором OpenCode 2.3.2.

В Rust использовать существующий evaluator для определения effective deny до поиска, без создания pending request. Ограничить результат configured `glob`; external allow/ask/grep остаются в provisional guard. Провести category/message до logical model-error encoding. Production write paths `rust/cli/src/agent/permission.rs`, `agent/search.rs`, `agent/logical.rs`. Не менять контракт прочих инструментов. Тестер владеет узкой проверкой в `rust/e2e/tests/native-search-permission/`.

Нужны focused native, применимые existing glob/guard regressions, Rust build/fmt/test/clippy, canonical check и независимое ревью. Полная c3 authorization и sandbox сохраняют отдельный scope.
