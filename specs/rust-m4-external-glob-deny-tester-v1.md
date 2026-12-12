# Публичная приёмка 5-013, версия 1

Сначала представить план. Разрешена узкая проверка в `rust/e2e/tests/native-search-permission/`. Переиспользовать approved public search-permission harness и operation/API docs. Координатор предоставляет пути Rust, Bun, host, project, external и evidence.

Owned project и обычный sibling external directory. Последний содержит `outside.txt` с `OUTSIDE_SENTINEL\n`. Абсолютный external path нормализован, symlinks отсутствуют. Config содержит project glob allow и `{"action":"external_directory","resource":ABS_EXTERNAL+"/*","effect":"deny"}`.

**EXTDENY01**. Local provider вызывает `glob({"pattern":"*","path":ABS_EXTERNAL})`. Glob объявлен. Permission request отсутствует. Native `output` равен `{"type":"error","code":"PERMISSION_DENIED","message":"Permission denied: external_directory"}`, durable row `isError:true`. Completion/history/provider содержат одинаковую строку.

```text
{"error":{"type":"permission.rejected","message":"Permission denied: external_directory"},"content":[]}
```

**EXTDENY02**. Call ID сохраняется. Два provider requests, успешный `SEARCH_DONE`. В результатах для модели отсутствуют external filename и sentinel. Отдельный prompt в том же процессе и Session доходит до `NEXT_DONE`.

**EXTDENY03**. Снимки project/external совпадают. Сохранять наблюдения до смысловых assertions и primary failure при ошибке persistence. Cleanup независим и выполняется всегда. Public close возвращает `result:null`, процесс reaped с exit 0 за 10 секунд, provider/pipes/readers закрыты. Сохранить проверки project glob и прежних provisional external guards.

Тестер выполняет AST/EOF. Координатор выполняет runtime и один Original probe.
