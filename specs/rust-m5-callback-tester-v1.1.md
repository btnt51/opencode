# Публичный контракт M5.18.r03 v1.1 для 6-053

Писать только rust/e2e/tests/vcs-callback/.

**VC01. Входы и запуск.** Читать предоставленные абсолютные файлы

- OPENCODE_TEST_VCS_CASES с SHA-256 `3872717290d3a07439c232d21221c4e9df300f406b61818a51fde4ba288ad63c`
- OPENCODE_TEST_VCS_PLUGIN с SHA-256 `197baba10891f00c57e010200ea6e19325e4cfcd5d69e2d39d076056b4cc8c5d`

Копировать плагин без изменений. Проверить SHA копии. Использовать предоставленные публичные SDK и Effect без чтения реализации. BIN, BUN, HOST, зависимости заданы абсолютными OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST, OPENCODE_TEST_PLUGIN_ROOT, OPENCODE_TEST_EFFECT_ROOT.

```text
BIN serve --port 0 --db DB --directory SOURCE --base-url LOOPBACK_V1_URL --model fixture-unused --bun BUN --host HOST --tui-compat on --tool-policy none --max-steps 1 --timeout-ms 15000 --plugin-mode effect --plugin ABS_COPY
```

Собственные HOME/XDG/TMPDIR. Ready ≤70 с, HTTP ≤10 с, каталог опрашивать на клиенте до 10 с. Для /api/* использовать Basic opencode:TOKEN без Origin. Собственный синтетический OPENCODE_RUST_HTTP_TOKEN.

**VC02. Репозиторий.** Создать одноразовый SOURCE, main, коммит A с `sample.txt="A\n"`, затем B с `"B\n"`, без remotes. Сохранить SHA_A. Получить project ID через GET /api/location?location[directory]=SOURCE. Создать SELECTED через POST /api/worktree с телом

```json
{"projectID":"PROJECT_ID","from":"SOURCE","directory":"PARENT","name":"selected-a","branch":"SHA_A"}
```

HTTP 200, прямой объект `{"directory":"SELECTED"}`. Проверить detached HEAD A. GET /api/vcs с Location query SOURCE и SELECTED должен вернуть соответствующие providers примера, включая provider callback-vcs.

**VC03. Четыре запроса.** Последовательно выполнить GET /api/vcs/diff с location[directory] и всеми query из cases. SOURCE, SELECTED и SHA_A подставлять в обозначенные пути, base и ожидаемый patch. Остальные значения, отсутствие ключей, типы и порядок массивов сохранять.

Для каждого запроса сравнить точный HTTP status/body. Прочитать UTF-8 JSONL LOCATION/callback.jsonl. Успешный запрос добавляет ровно одну строку, равную calls[0]. Invalid не добавляет строк. Сравнить input целиком, включая отсутствие base и untracked в default, и row. Другой marker и все ранее записанные строки неизменны.

**VC04. Контроль Native.** Создать собственный посторонний каталог вне SOURCE и SELECTED без регистрации. GET diff с его Location query должен дать безопасный HTTP 400. Ни один marker не меняется. Не требовать конкретного текста ошибки. Не создавать Session, модельных или внешних запросов.

**VC05. Сохранность и закрытие.** До и после каждого чтения сверять HEAD, refs, index и исходные файлы обоих деревьев. Исключать из исходного снимка только ожидаемые markers. Сервис остаётся живым до штатного close. Прежний M2 close ≤10 с, exit 0/EOF. Зафиксированный реальный bridge-профиль исчезает до уборки TMPDIR. Деревья не удаляются продуктом. Прежние Git/M4 регрессии выполняет координатор.

Из продуктового rust/e2e выполнить

```bash
python3 -m unittest discover -s tests/vcs-callback -p 'test_*.py' -v
```

### Дополнение VC05. Параллельное чтение Git

В tests/vcs-callback/ разрешены ещё один тест и синтетическая Effect-фикстура без регистрации VCS. Использовать публичный API

```text
Plugin.define({ id, effect: ctx =>
  ctx.session.hook("model.request", handler, {providerID:"native"})
})
```

Handler принимает событие, возвращает Effect. Только для уникальной проверяемой Session и kind primary создаёт свой entered-marker и ожидает release-файл. Пути принадлежат тесту и фиксируются в фикстуре до запуска. Сохранить SHA фактически загруженных байтов. Существующая VCS-фикстура неизменна.

Профиль logical primary без --model-route, с --tool-policy none --max-steps 1 --step-accounting logical --instructions v2 --instruction-config EMPTY_DIR --tui-compat on и явным выбором новой Effect-фикстуры. Собственная loopback-модель, без реальных учётных данных.

1. До prompt получить исходные ответы встроенного Git для GET /api/vcs и GET /api/vcs/diff?mode=working с Location query SOURCE. Использовать непустой текстовый diff.
2. Создать Session, принять prompt и дождаться entered-marker. Провайдер ещё не получил модельного запроса, release отсутствует.
3. Пока handler удерживается, выполнить оба GET. Каждый возвращает HTTP 200 в прежнем HTTP-пределе и точный прежний Git-результат. Подтвердить, что release всё ещё отсутствует и модельный запрос не поступил.
4. Создать release, получить настоящий запрос модели, вернуть финальный текст и подтвердить терминальное завершение этой Session.
5. Выполнить прежние проверки сохранности Git и штатного закрытия.

Не освобождать handler ради завершения GET и не принимать 503 как допустимый результат. Это отдельный контроль независимости встроенного Git. Остальные VC01–05 неизменны.
