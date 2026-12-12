# Задание на реализацию 5-005, версия 1

Проверить `M4.05.r01` в `epic-five@96f6763128f9f921012aebe6e7f2e1a83fa37061`. Production ownership при подтверждённом дефекте ограничено `rust/cli/src/agent/shell.rs`. Эталон 2.3.2 `0cb1d0f04eade50562487292f53f5146cb07734d`.

- **CWD01**. Внутри fixture создать физический `cwd-work`, отличный от project root. Native `{command:"pwd",workdir:ABS_WORK,timeout:5000}` выводит `ABS_WORK+"\n"`, stderr пуст, exit 0, signal null, timedOut/cancelled/truncated false. Original public shell использует `cwd` в payload.
- **CWD02**. События вывода дают тот же stdout. Публичная история и второй запрос модели сохраняют корреляцию tool result и call ID. Два запроса, завершающий текст `CASE_DONE`.
- **CWD03**. Снимки fixture совпадают, подготовка и итог процесса наблюдаемы, двусмысленность между текущим каталогом проекта и переданным cwd исключена. Публичный close успешен, provider/readers/owned processes закрыты. Capture/persist failure сохраняет primary failure или становится ошибкой теста при его отсутствии.

В закреплённом Original `packages/server/src/handlers/shell.ts` и `packages/core/src/shell.ts` передают явный cwd в команду. Проверить через `POST /api/shell` с location проекта и явным cwd, `GET` статуса/вывода и `DELETE` ресурса. Предыдущий runtime `M4.05.a/b` наблюдал явный cwd в stdout на `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`; новый запуск задаёт один вопрос о текущем Original и том же эффектах. Пять прежних циклов M4.05.a/b импортируются в бюджет этой строки.

Переиспользовать `rust/e2e/tests/native-shell/test_shell.py`. Запустить CWD01–03, канонический check и независимое ревью. При изменении Rust выполнить fmt, release build, Cargo tests и Clippy. Следующие env/stdin/crash проверки имеют собственные критерии.
