# Реализация 6-046 / M5.02.r05 v1.0

В продуктовом дереве rust/target/seq-refactor-worktree проверить LO01–LO05. Производственные правки только rust/cli/src/** и rust/bridge-host/**. Тестами владеет отдельный проверяющий. Не менять тесты, эталоны, задания, зависимости и чужие изменения. Выполнить rustfmt. Остальные проверки запускает координатор.

Запись и удаление должны пережить завершение Agent и Bun. Rust владеет долговременным состоянием в прежней --db. Сохранять временный профиль моста нельзя. Новый --db не наследует данные старой базы. Удалять только указанное подключение. Не раскрывать секреты через API, логи и публичные RPC. Внутреннюю передачу для хранения отделить от внешнего доступа. Не добавлять публичный credential.list, не открывать JS доступ к БД Rust. Сохранить Basic/Origin, integration.connect, provider-disabled и ограничения M4. Не добавлять к DELETE проверку политики входа.

Эталон credential.remove 2.3.2 и specs/evidence/rust-m5/6-046/reference.json.gz. Новый Original не нужен. Выход означает локальное удаление. Отзыв у внешнего сервиса, конкуренция, незавершённый refresh и MCP вне проверки.

## Проверка 6-046 / M5.02.r05 v1.0

**LO01.** Проверить SHA-256 предоставленных файлов и загружаемых копий.

- OPENCODE_TEST_LOGOUT_CASES — d2c567ea5f88c4061753295e1ead4856f9e62720f0288cfeaec744dcc911f822
- OPENCODE_TEST_REFRESH_PLUGIN — 5bc0fd9c4dab6cbb1d746d7452e7ed01b563935f68b9b28b267c38dbb8a8ea8a
- OPENCODE_TEST_TOKEN_CONSUMER — b55629dcd9aa4518d31ed50680b1f52389a8cd03764b0cfac878e2e610e08686

Профиль primary token-model, http://127.0.0.1:49377/v1, logical с инструкциями v2 и двумя Effect-плагинами.

Абсолютные пути, EMPTY_DIR существует. Приватные HOME/XDG/TMPDIR. Без --model-route, provider-env и apiKey. Ready ≤70 с, HTTP timeout 10 с. Для /api/* Basic opencode:TOKEN. Один loopback-приёмник. Три полных запуска с той же DB и HOME/XDG/ROOT, каждый раз новый процесс и новый удаляемый профиль моста.

**LO02.** В A дождаться GET /api/integration/fixture-login с методом fixture-code за 10 с. До регистрации допустим 404. Выполнить вход.

```text
POST /api/integration/fixture-login/connect/oauth
{"methodID":"fixture-code","label":"Test valid"}
POST /api/integration/fixture-login/connect/oauth/ATTEMPT/complete
{"code":"valid"}
```

Повторить с label Test expired и code expired. Проверить завершение с 204 и status=complete. В GET интеграции активен ID2, сохранён ID1.

Создать сессию, отправить V2 prompt {"text":"LOGOUT_1"}. Приёмник получает B, отвечает RESULT_1 корректным SSE Chat Completions. Закрыть весь продукт.

После A дополнительно открыть другую новую DB с теми же HOME/XDG. Дождаться регистрации интеграции с connections=[]. Закрыть без входа и запросов модели. Затем B исходной DB обязан сохранить оба ID.

**LO03.** В B после перезапуска без входа проверить исходные connections и выполнить LOGOUT_2 с B без нового refresh.

DELETE /api/credential/ID2 даёт 204 с пустым телом. Два GET /api/integration/fixture-login содержат только ID1. Повторный DELETE даёт 204. LOGOUT_3 получает C.

Удалить ID1 тем же образом. Два чтения пусты. Повторный DELETE даёт 204. LOGOUT_4 приходит без Authorization.

**LO04.** В C после перезапуска connections пусты, LOGOUT_5 без Authorization. Всего пять запросов и четыре DELETE 204. Сверить fixture.phases с порядком и ID подключений, маркерами ROOT/refresh-events.jsonl, requests/path/model/response и безопасными результатами сравнения заголовков. Подстановка разных $ID1 и $ID2 стабильна между запусками.

Создать сессию POST /api/session с id/title/location.directory в каждом из A, B и C. Для каждого prompt POST /api/session/S/prompt должен дать 200. Сохранить data.id. Дождаться session.execution.succeeded в GET /api/event и пустого GET /api/session/active. В GET /api/session/S/message?order=asc&limit=100 статус 200, user с type=user и text, assistant с type=assistant, content=[{"type":"text","text":"RESULT_N"}] и finish=stop. Inbox пуст, id/title/location сессии сохранены.

**LO05.** Внешняя проверка не читает credential.list или SQL. Access/refresh не появляются в публичных ответах, SSE, логах и маркерах. Приёмник выдаёт только результаты сравнения. Watchdog каждого исполнения 35 с. M2 close через Bearer POST /experimental/m2/command с {"id":"close","op":"close"}. Подтверждение с result=null, exit 0 и исчезновение фактического bridge-профиля в общем пределе 10 с до внешней уборки. Регрессии повторяет координатор.
