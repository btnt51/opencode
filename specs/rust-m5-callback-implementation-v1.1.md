# Реализация M5.18.r03 v1.1 для 6-053

Один результат. Неизменённый Effect VCS-плагин получает правильные параметры репозитория и ревизии и возвращает свой diff через публичный API. Зависимости 6-018 и 6-038. Сохранить принятые Git/worktree и M4 гарантии.

**VC01. Подключение.** Linux ARM64. Явный выбор через --plugin-mode effect --plugin ABS_PLUGIN. Настоящий публичный SDK. Файл provider.ts в specs/evidence/rust-m5/6-053/ имеет SHA-256 `197baba10891f00c57e010200ea6e19325e4cfcd5d69e2d39d076056b4cc8c5d`. Его editor.default.set выбирает пользовательский провайдер. Регистрации дожидается клиент через GET /api/vcs. Серверный обработчик не ждёт загрузки.

**VC02. Locations.** SOURCE — Git с двумя коммитами A/B. SELECTED создаётся штатным POST /api/worktree на A. Сохранить ограничения выбора SOURCE и зарегистрированного SELECTED. В SOURCE directory/worktree/canonical равны SOURCE, store равен SOURCE/.git. В SELECTED directory/worktree равны SELECTED, canonical равен SOURCE, store равен SOURCE/.git. Текущий каталог моста не определяет эти параметры.

**VC03. Передача и результат.** По public.json три GET diff с разными параметрами, затем один с неверным mode. Каждый успешный запрос создаёт ровно одну новую строку callback.jsonl в нужной Location. Сравниваются весь input/row и HTTP body. Default input имеет context 2147483647, maxOutputBytes 10000000, base и untracked отсутствуют. Ref передаётся в base. Возвращать действительный результат вызова плагина. При неверном режиме точный 400 без вызова.

**VC04. Ограничения.** Посторонний незарегистрированный каталог получает безопасный 400 без вызова. Регистрация плагина не расширяет доступ. Сохранить правила M4 и защиту данных и процессов. Плагин не запускает процессы и не обращается к модели или сети.

**VC05. Сохранность.** Сохранить прежние строки, marker другой Location, Git HEAD/refs/index и исходные файлы. Штатный close ≤10 с, успешный ответ, exit 0/EOF и исчезновение bridge-профиля. Без выбранного плагина сохранить Git diff. Регрессии worktree и M4 проверяет координатор.

Менять rust/cli/src/** и необходимые сопряжения rust/bridge-host/**. Маршрутизация и ограничения остаются у Rust. Запрещены второй полный TS backend и диагностические endpoints. См. материалы 2.3.2 в specs/evidence/rust-m5/6-053/. Init, ошибки callback, reload и новые сценарии жизненного цикла вне области. Сборку и проверки выполняет координатор. Разрешено форматирование собственных файлов.


## Дополнение VC05. Доступность встроенного Git

Сохранить VC01–05. Явно выбранный Effect-плагин без регистрации VCS не должен связывать встроенные Git GET /api/vcs и /api/vcs/diff с длительностью другой операции плагина.

Использовать в проверке настоящий ctx.session.hook("model.request", handler, {providerID:"native"}). Для заданной Session и event.kind primary обработчик отмечает вход и ожидает отдельного сигнала. Оба чтения Git должны вернуть прежние точные результаты HTTP 200 до освобождения обработчика, без 503. Чтение актуального состояния обязательно, кеширование ответа Git и подмена пустыми значениями недопустимы.

Различать отсутствие выбранного VCS-провайдера и временную недоступность мостового вызова. Сохранить выбор настоящего VCS-провайдера из VC01–04 и его ошибки. Занятость не означает отсутствие зарегистрированного провайдера.

После освобождения обработчика обычное исполнение завершается. Сохранность и уборка обязательны. Новая публичная фикстура и тест принадлежат тестеру. Дополнительное наблюдение Original не требуется.

## Публичный контракт M5.18.r03 v1.1 для 6-053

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
