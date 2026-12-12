# Публичная приёмка 5-004, версия 1

Owned project, fresh DB, local provider, разрешённый `read`. Предоставить план перед записью. Переиспользовать публичный JSONL/provider/snapshot и Original lifecycle из `rust/e2e/tests/epic5-directory`. Runtime-пути даёт координатор.

- **PAGE01**. `cases/lines.txt` содержит `L0001`–`L2200` по строке с LF. `offset:1,limit:3000` возвращает первые 2000 строк, `truncated:true`, `next:2001`.
- **PAGE02**. Тот же файл, `offset:2001,limit:3000`, возвращает строки `L2001`–`L2200`, без `next`, `truncated:false`.
- **PAGE03**. `cases/wide.txt` содержит 200 строк из 300 `x` плюс LF. `offset:1,limit:2000` возвращает 170 строк, 51 169 bytes, `truncated:true`, `next:171`.
- **PAGE04**. `cases/long.txt` содержит 2001 `q` и LF. `offset:1,limit:10` возвращает 2000 `q` и `... (line truncated to 2000 chars)`, `truncated:false`, без `next`.

Все native outputs — `type:"text-page"`, `mime:"text/plain"`, offset из запроса, `isError:false`. `content` соединяет выбранные строки LF. Model content начинает `Read file INPUT, lines START-END`, далее строки `N: TEXT`, а у отсечённых страниц в конце `[Output truncated. Continue reading with offset: NEXT]`. Текст без конечного LF.

**PAGE-LIFE**. Точный текст и call ID совпадают в event/history/provider. Два запроса, `FILE_DONE`, fixture unchanged. Сохранять актуальные безопасные наблюдения до assertions, включая таймаут. Ошибки capture/persist завершают успешный сценарий с failure. Первичная ошибка сохраняется, cleanup выполняется всегда. Успешный close с `result:null`, exit 0 в пределах десяти секунд и закрытие provider/readers. Только AST у тестера, live у координатора.
