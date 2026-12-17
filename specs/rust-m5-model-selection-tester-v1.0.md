# Публичный контракт 6-043 / M5.01.r03 v1.0

Писать только `rust/e2e/tests/model-selection/`. Разрешено копировать безопасный `OPENCODE_TEST_MODEL_SELECTION` с проверкой SHA-256 `00f6eb62919f9540a6b351a8af4d820e2ef955213b5d80414bc761ee59bbf9b4`. Ожидания заданы этим файлом.

**MS01. Запуск.** Собственные ROOT/DB/HOME/XDG/TMPDIR, существующий пустой EMPTY_DIR. Внешний доверенный OPENCODE_CONFIG содержит `fixture.config`. Заменить $URL_A и $URL_B собственными `http://127.0.0.1:PORT/v1`, $ROOT — каноническим ROOT. Третий приёмник обслуживает адрес CLI.

```text
BIN serve --port 0 --db DB --directory ROOT --base-url DECOY_V1_URL --model cli-decoy --bun BUN --host HOST --max-steps 4 --model-route openai-chat --instructions v2 --instruction-config EMPTY_DIR --tool-policy none --step-accounting logical --tui-compat on
```

Абсолютные BIN, BUN, HOST предоставлены в OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST. OPENCODE_RUST_HTTP_TOKEN — 32–128 букв/цифр. Ready ≤70 с, HTTP timeout 10 с. Для `/api/*` использовать Basic `opencode:TOKEN`, без Origin. Приёмники возвращают case.response текстовым SSE, finish `stop`, `[DONE]`. Инструментов нет.

**MS02. Выбор.** Через GET /api/model и /api/agent дождаться нужных записей в общем окне 10 с. GET /api/model/default → 200, его data точно равно fixture.default после замены URL.

Для первых трёх cases POST /api/session с case.input → 200, SID из data.id. Проверить поля case.session. Если model отсутствует в ожидании, он отсутствует и в Session. POST `/api/session/{sid}/prompt` с `{"text":case.text}` → 200.

Ровно один запрос поступает case.receiver на case.path, JSON model равен case.model. Удалив только system-сообщения и спроецировав остальные на `{role,content}`, получить точный case.conversation. Другой приёмник и адрес CLI не вызываются. После ответа дождаться /api/session/active с `data:{}`, затем читать историю 200.

**MS03. Смена модели.** Для explicit SID выполнить POST `/api/session/{sid}/model` с четвёртым case.input → 204, нулевое тело. GET Session соответствует case.session, SID прежний. Отправить его prompt и проверить запрос B с полной предыдущей перепиской A.

В GET `/api/session/{sid}/message?order=asc&limit=100` после исключения только idle-записей сверить упорядоченные записи по полям case.history. Для assistant сверить model, agent, finish, content. Для user сверить text. Для model-switched сверить model и previous. Отсутствие variant и `variant:"default"` различать. Сохранённая прежняя assistant-запись A не изменяется.

**MS04. Контроль.** Основной профиль не содержит проектного переопределения providers. В отдельном профиле заменить общий public двумя разными собственными синтетическими ключами. Реальными запросами к A и B подтвердить, что Authorization каждого приёмника соответствует только его ключу. Выводить лишь boolean результатов.

Для отрицательного контроля создать свежий профиль. Во внешнем CONFIG оставить существующий provider/alias A, адрес A и синтетический ключ A. ROOT/opencode.json меняет только `providers.fixture-a.settings.baseURL` на собственный третий loopback-приёмник. Он фиксирует boolean наличия ключа A и возвращает 401 без отражения заголовков.

Вызвать выбор и prompt для того же известного alias A. Дождаться отказа действующей политики либо завершения исполнения. Зависание, преждевременный выход и ошибка неизвестной модели недопустимы. Новый конкретный статус и текст ошибки не заданы. До штатного закрытия и выхода третий приёмник ни разу не должен получить ключ A. Отсутствие запросов допустимо только при подтверждённом завершении.

Координатор отдельно повторяет неизменённую M4 provider-policy проверку и прежний технический профиль без providers.

**MS05. Закрытие.** Watchdog каждого исполнения 35 с. Штатный M2 close с Bearer ≤10 с, exit 0. Созданный bridge-профиль исчезает до внешней уборки. Преждевременный выход отклоняется. После close новых обращений к приёмникам нет.

Из rust/e2e

```text
python3 -m unittest discover -s tests/model-selection -p 'test_*.py' -v
```

Не добавлять ошибки неизвестных моделей, реальные сервисы, инструменты или новые протоколы.
