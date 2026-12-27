# Что работает с официальным opencode-native

27 декабря 2026 года · GNU/Linux ARM64 · preview.9 · сервер Rust 0.1.0

Клиент можно использовать для текста и правок проекта на проверенной платформе. Укажите адрес нашего сервера через `--server`. Для правок нужны явный профиль coding, политика разрешений и снимки для восстановления файлов. Клиент предупреждает о различии версий в stderr и продолжает работу. Клиент по умолчанию остался прежним.

[Задание](stories/OCN-05-kvalificirovat-klient.md) · [Версии и SHA-256](../../../specs/evidence/rust-native/OCN-05/identity.json) · [Матрица](../../../specs/evidence/rust-native/OCN-05/matrix.json) · [Выходы stats](../../../specs/evidence/rust-native/OCN-05/stats.json) · [Наблюдения](../../../specs/evidence/rust-native/OCN-05/runs/)

[Итоги прогона](../../../specs/evidence/rust-native/OCN-05/checks.json) · 85 успешных проверок Python в 13 наборах и 16 отдельных наблюдений. В Cargo прошла 71 проверка. Ещё пять сценариев с владельцем фоновых работ отмечены как ignored в Cargo и запущены набором jobs в Python. В управляющем дереве `bun run check` завершился успешно, 35 задач из 35 взяты из кеша.

После 29 групп не осталось дочерних процессов, все временные каталоги удалены. Там, где драйвер записал отдельные статусы, получены 27 ответов close 200 и 27 кодов выхода 0. Одна из этих пар относится к созданию старой базы в OCN-03. Эти числа не включают остановки без записи статуса и принудительные завершения при проверке восстановления.

## Проверенные сценарии

Во всех текущих проверках работал один и тот же файл `opencode-rust` с SHA-256 `2e904858a9cfa4247a19b582a787431468f958a24602a96a32cc2e0b99fa868b`. Ветку epic-six проверили на ревизии `77dc31aa7d0c4fc4229488d08f5ba24d0e0c20f3`. Содержимое каталога rust совпадает с e0527a22e0. Сборки M2 и OCN-03 понадобились только при создании старых БД. [Протокол и архив](SPEC.md) закреплены отдельно. Версия 2.6.7 в opencode.version относится к комплектному серверу. Его не запускали.

| Вход | Что проверили | Свидетельство |
|---|---|---|
| `run` в обычном режиме и JSON, PTY с ONE и TWO | CLI вернул код 0 и нужный текст. После перезапуска на экране оба ответа. До и после открытия было два обращения к модели. THREE вызвал третье и передал историю. Двойной Esc дал interrupt 200, ожидание завершилось с 204, ответ AFTER_ESC появился в той же сессии. | [text](../../../specs/evidence/rust-native/OCN-05/runs/text.json), [native](../../../specs/evidence/rust-native/OCN-05/runs/native.json) |
| Чтение note.txt, затем повторное открытие | После once модель получила MARKER_9452. Сохранились результат чтения и READ_CONFIRMED. Повторное открытие не добавило вызовов. Новое чтение снова требует разрешения. Отказ и прерывание не дают успешного чтения. | [ptyread](../../../specs/evidence/rust-native/OCN-05/runs/ptyread.json), [повторное разрешение](../../../specs/evidence/rust-native/OCN-05/runs/read-permission.json) |
| Пять холодных запусков `models` | Все вышли с кодом 0 без обращения к модели. Текст и read показали rust/fixture, tools соответственно false и true. Пустой каталог дал пустой stdout и null по умолчанию. С заданной моделью виден ocnlocal/chat. В пятом запуске активны opencode.skill и fixture.m1c.effect. | [models](../../../specs/evidence/rust-native/OCN-05/runs/models.json), [cap](../../../specs/evidence/rust-native/OCN-05/runs/cap.json) |
| SEARCH и CHANGE | Четыре подтверждения once в PTY. Поиск показал 1:old и SEARCH_DONE. Затем read, edit и shell дали new, CHECK_OK и CODING_DONE. После перезапуска на Low видны ответы, на High также команды, вывод, чтение и патч. | [pty](../../../specs/evidence/rust-native/OCN-05/runs/pty.json) |
| Отклонить правку или дважды нажать Esc во время ответа | Отказ оставил old. После прерывания клиент подготовил и подтвердил откат истории. В обоих случаях CONTINUE дал FOLLOWUP_DONE. Набор HTTP проверяет отсутствие эффекта до разрешения, сочетание on с coding, запрет shell и границы MCP. | [reject](../../../specs/evidence/rust-native/OCN-05/runs/reject.json), [esc](../../../specs/evidence/rust-native/OCN-05/runs/esc.json), [public](../../../specs/evidence/rust-native/OCN-05/runs/public.json) |
| Подготовить откат, отменить, повторить и подтвердить после перезапуска | При files=false подготавливается откат истории без изменения файла. С файлами восстановилось old, отмена вернула new. Подтверждение после перезапуска оставило old. Следующий контекст содержит SEARCH и NEW_INPUT без CHANGE. Содержимое стороннего файла, HEAD и хеш индекса совпали. Без снимков файловый откат вернул 501. | [CLI и Git](../../../specs/evidence/rust-native/OCN-05/runs/cli.json), [HTTP](../../../specs/evidence/rust-native/OCN-05/runs/public.json) |
| ROOT → CHILD → NESTED, отдельно OTHER | В PTY две дочерние сессии. На запрос клиента с descendants=true и status=running получены только job_child и job_nested. Завершённая работа ROOT и чужая работа исключены. Обычная работа не попала в фоновые. После перезапуска совпали четыре записи, после ACK список пуст. Неверный Basic дал 401. Без TUI с Bearer фильтр descendants вернул 501. | [экран и HTTP](../../../specs/evidence/rust-native/OCN-05/runs/jobs-pty.json), [jobs-api](../../../specs/evidence/rust-native/OCN-05/runs/jobs-api.json), [jobs](../../../specs/evidence/rust-native/OCN-05/runs/jobs.json) |
| Восемь вызовов `stats` | Все коды 0. После поиска одна сессия, один запрос, два шага, 28 токенов, 0,50 USD, один успешный shell. За 2025 год расход нулевой. После повторного открытия показатели поиска совпали. После правки шесть шагов, 84 токена и 1,50 USD. | [ответы](../../../specs/evidence/rust-native/OCN-05/stats.json), [инструменты](../../../specs/evidence/rust-native/OCN-05/runs/stats-cli.json) |

## Учёт и восстановление

- Пока поток открыт, [отчёт](../../../specs/evidence/rust-native/OCN-05/runs/live.json) показал один начатый шаг без расхода. После прерывания шагов в отчёте стало ноль, следующий запрос завершился. После получения расхода от модели прерывание на запросе разрешения сохранило 6 входных, 2 выходных, 2 токена рассуждения, 3 чтения и 1 запись кеша, всего 0,25 USD. [Проверка API](../../../specs/evidence/rust-native/OCN-05/runs/stats-api.json) охватывает read и окно в 1 мс. [Отдельное наблюдение](../../../specs/evidence/rust-native/OCN-05/runs/charge.json) охватывает shell и фиксированный интервал целиком.
- При [сжатии](../../../specs/evidence/rust-native/OCN-05/runs/cp.json) добавились 28 входных, 5 выходных, 3 токена рассуждения, 10 чтений и 2 записи кеша, 0,0125 USD. За этот интервал новых запросов и шагов нет. Суммы сохранились при повторном открытии. [Переход с OCN-03](../../../specs/evidence/rust-native/OCN-05/runs/upgrade.json) сохранил идентификаторы и время сообщений. В каждом из двух интервалов по 1 мс остался один шаг стоимостью 0,25 USD.
- При [первой проверке тарифов](../../../specs/evidence/rust-native/OCN-05/runs/prices.json) и [повторе](../../../specs/evidence/rust-native/OCN-05/runs/prices-repeat.json) увеличение цен в 20 раз сохранило отчёт за прежний интервал. В каждом случае три обращения к модели и 0,000204 USD. Во всех четырёх случаях close вернул 200, сервер вышел с кодом 0. Единичный [сбой close 400 SERVER_FAILED в OCN-04](verification-ocn-04.md#диагностика-контрольного-прогона) не повторился. Причина остаётся неизвестной.
- [Восстановление HTTP и WebSocket](../../../specs/evidence/rust-native/OCN-05/runs/m3.json) прошло последовательно на свободном узле при исходном сроке ожидания 15 с. Это срок отдельного ожидания. Гарантий под нагрузкой нет. Прежнее превышение при параллельной работе остаётся в истории OCN-04.
- У [старого набора M2](verification-ocn-04.md#диагностика-контрольного-прогона) остаётся **10 из 11**. Полное сравнение с объектом до M3 отвергает добавленное [размещение сессии](../../../specs/evidence/rust-m3-session-location/act.json). В [отдельной проверке импорта](../../../specs/evidence/rust-native/OCN-05/runs/location.json) единственным новым полем оказалось location с точным directory проекта. В старые сообщения не добавился usage, при открытии не было запросов к модели. Эта проверка не заменяет исторический тест и не входит в итог Python.

## Как повторить

Проверка уже записанных материалов из корня управляющего дерева

```bash
python3 -B specs/evidence/rust-native/OCN-05/verify.py
```

Команда проверяет состав, поля записей, пару SHA-256 и хеши из [манифеста](../../../specs/evidence/rust-native/OCN-05/manifest.json). Подлинность дистрибутива и смысл наблюдений требуют отдельной проверки. Локальные журналы содержат временные адреса и не распространяются. В записях даны выдержки с нормализованными адресами и пробелами и хеши исходных журналов. В поле interface указано, кто обращался к серверу. В passed_assertions приведены результаты успешных проверок публичного поведения. client_sha256 обозначает выбранный для квалификации клиент. Наборы HTTP и прежний TUI не запускают preview.9, если это не указано отдельно.

Для нового прогона возьмите три ревизии из identity.json. Выполните [подготовку OCN-01](verification.md#подготовка) и [проверку зависимостей моста](verification-ocn-02.md). Сверьте хеши release, клиента и соседнего opencode.version. Из каталога rust продуктового дерева выполните

```bash
cargo test --release --offline --locked -p opencode-rust --test ocn04_jobs --no-run
cargo test --release --offline --locked -p opencode-rust \
  --test m3_background_job --test m3c_coordinator --test route_compaction \
  --test openai_chat_errors --test openai_chat_reasoning_continuation \
  --test openai_chat_text --test openai_chat_tools --test openai_chat_usage_cache
```

Из вывода Cargo возьмите пути к исполняемым файлам тестов ocn04_jobs и m3_background_job. Укажите эти пути в OPENCODE_OCN_JOB_OWNER и OPENCODE_M3_JOB_OWNER. Из [инструкции OCN-01](verification.md#публичный-сценарий) возьмите переменные окружения для моста, Python и Promise-клиента. Добавьте OPENCODE_TEST_PLUGIN_ROOT из packages/plugin ветки rust-continuation и OPENCODE_TEST_EFFECT_ROOT из её node_modules/effect. Для каждого набора создайте отдельное пространство PID, mount и сети Linux только с lo, без маршрута по умолчанию. Используйте пустые HOME, XDG и TMPDIR, отдельный Git-проект, тестовый токен, временную БД за пределами проекта и локальные ответы модели. Не используйте реальный сервис, ключи или каталог пользовательских данных.

```bash
python3 -B -m unittest discover -v -f -s "e2e/tests/$SUITE" -p 'test_*.py'
```

| SUITE или отдельный запуск | Записи | Прошло |
|---|---|---:|
| native-client-session, native-client-capabilities, native-client-coding | native, cap, public | 11 + 5 + 17 |
| native-client-jobs, native-client-stats, m3-background-job | jobs-api, stats-api, jobs | 2 + 9 + 5 |
| m3-session-location, m3-durable-usage, m3-compaction-accounting | placement, m3, compact | 1 + 2 + 12 |
| Контракт прежнего TUI, PTY с перезапуском, разрешение на чтение, мост | tui, tui-reopen, read-permission, bridge | 4 + 1 + 1 + 15 |

Для последней строки используйте отдельные имена проверок из [tui](../../../specs/evidence/rust-native/OCN-05/runs/tui.json), [tui-reopen](../../../specs/evidence/rust-native/OCN-05/runs/tui-reopen.json), [read-permission](../../../specs/evidence/rust-native/OCN-05/runs/read-permission.json) и [bridge](../../../specs/evidence/rust-native/OCN-05/runs/bridge.json). Запускайте unittest из e2e. Для TuiMvpTests в test_tui_mvp укажите OPENCODE_TUI_ENTRY и OPENCODE_TUI_CWD из packages/cli ветки rust-continuation, вход src/index.ts и срок OPENCODE_TUI_TEST_TIMEOUT=100. Для test_permission.NativePermission подключите tests/native-permission в PYTHONPATH и задайте временные каталоги ROOT_PERMISSION_PROJECT_DIR и ROOT_PERMISSION_ARTIFACT_DIR вместе с ROOT_PERMISSION_RUST_BIN, ROOT_PERMISSION_BUN и ROOT_PERMISSION_HOST. Для моста запустите весь test_bridge_m1a, два сценария test_m1b_bridge.M1BBridgeTests и три test_m1c_bridge.BridgeM1CTest из записи bridge на неизменённых копиях fixtures с @opencode/plugin и effect из rust-continuation.

Для воспроизведения интерактивных наблюдений следуйте инструкциям [текст и чтение](verification.md#отдельная-проверка-в-терминале), [каталог моделей](verification-ocn-02.md#холодный-запуск-models), [правка и восстановление](verification-ocn-03.md), [фоновые работы, тарифы, сжатие и статистика](verification-ocn-04.md). Перед остановкой дождитесь завершения работы. Для штатного закрытия передайте Bearer и `{"id":"close","op":"close"}` на `POST /experimental/m2/command`. Запишите статус HTTP, код процесса и результат удаления временных ресурсов. Поля close_http и server_exit присутствуют только при отдельном наблюдении. exit относится к запуску группы. pty_harness_exit фиксирует код процесса при завершении его терминальным драйвером. В проверках восстановления есть принудительные остановки. Если tmpdir_nonempty_before_removal равен true, временный каталог ещё содержал файлы до общей очистки. Удаление проверялось по полю removed после выхода из группы.

## Границы решения

Проверены Linux ARM64 GNU и локальные модели по управляемым сценариям. Остаются другие архитектуры и ОС, включая Linux x86-64, macOS и Windows, реальные облачные провайдеры, клиентские плагины, обнаружение и замена службы, полная поверхность CLI и HTTP и интерактивное управление процессами через /api/shell. JobRuntime выполнял контролируемую работу. На вкладке Shell было видно No shell commands. Команды сценария правки действительно выполнялись через инструмент shell.

На уровне продукта эта проверка не меняет сервер, клиентов и плагины. Следующим в [эпике 6](../epic-6/README.md) остаётся E6-A3 с `M5.09.r.editor.agent.get.transform-order`. Сохраняются 726 заданий M5, в том числе хуки SDK, и оставшаяся работа M6.
