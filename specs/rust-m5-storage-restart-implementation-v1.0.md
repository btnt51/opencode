# Реализация 6-029 v1.0

Сначала проверить существующий продукт rust/target/seq-refactor-worktree по R01–R05 без изменений production. Когда контракт уже выполняется, достаточно независимых испытаний и акта. При обнаружении дефекта координатор отдельно направит узкую коррекцию в rust/cli/src/ и связанные с хранилищем модули rust/bridge-host/. Не менять тесты, фикстуры, задания и журнал.

Н. specs/rust-m0-55-r05-instance-storage-qualification.json закрепляет три независимо завершённых процесса Bun 2.3.2 Linux ARM64, одну БД, один pluginID и Promise A/B/C. К. Контракты Promise, Effect и KV совпадают в ec718a9f9ea590753fd6c88721eff165a9c8a7b7 и 0cb1d0f04eade50562487292f53f5146cb07734d. Повтор Effect проверяет контракт и принятую маршрутизацию 6-013/6-028. Дополнительного наблюдения Original для Effect нет. Новый Original не нужен.

Не переносить значения через тестовое состояние, служебные файлы или переменные среды. Scan, ревизии M1c, аварийное восстановление и активный прямой доступ к БД вне R01–R05.

## Публичный контракт 6-029 / M5.12.r03 v1.0

**R01.** Выполнить A→B→C для Promise и отдельно A→B→C для Effect. У каждого цикла собственная новая БД, общий неизменный pluginID и один workspace на все три запуска. БД SHARED/m5-storage-restart-RUN.sqlite хранить вне удаляемых HOME/XDG/TMPDIR. Не удалять, подменять и копировать между фазами. Для каждой фазы новые HOME, XDG_CONFIG_HOME, XDG_DATA_HOME, XDG_CACHE_HOME, XDG_STATE_HOME и TMPDIR. Каждый раз запускать новый процесс Agent и новый Bun host после полного завершения предыдущих. Один reload или dispose недостаточен.

**R02.** У Promise использовать Plugin.define из @opencode/plugin, async setup и публичный ctx.storage. У Effect использовать Plugin из @opencode/plugin/effect, Effect из effect и yield*. Закрепить SHA-256 всех файлов плагинов до первого запуска, не переписывать между фазами. Сверить загруженные копии до и после. Допустимы отдельные неизменяемые файлы A/B/C.

Ключ "fixture", значение saved равно {"value":"saved"}.

| Фаза | Обязательные операции и результат |
|---|---|
| A | get → undefined, set saved → void, get → точный saved |
| B | первоначальный get → точный saved, remove → void, get → undefined |
| C | первоначальный get → undefined |

Записать результаты через appendFile в /sandbox/markers/storage-restart.jsonl, различая {"present":false} и {"present":true,"value":…}. В B и C до первого get не менять ключ.

**R03.** В каждой фазе выполнить

```text
BIN agent --db ABS_SHARED_DB --directory ABS_WORKSPACE --base-url LOOPBACK_URL --model fixture-unused --bun BUN --host HOST
```

Дождаться {"event":"ready","protocol":"m2a/2"} за 70 с. Новая сессия и itemID каждой фазы.

```jsonl
{"id":1,"op":"session.create","sessionID":"sA","plugins":{"mode":"promise","paths":["ABS_PHASE_A_FIXTURE"]}}
{"id":2,"op":"session.prompt","sessionID":"sA","itemID":"iA","text":"storage restart"}
```

У Effect указать mode "effect". Нужны ответы с соответствующими id, ok true и result {"sessionID":"sA"} и {"sessionID":"sA","itemID":"iA"}. Дождаться execution.completed с верхнеуровневыми sessionID/itemID и полной соответствующей строки метки до close. Loopback /chat/completions отвечает обычным текстовым SSE ok, затем stop и [DONE]. Без внешних сервисов и реальных учётных данных.

**R04.** Между A и B, B и C полностью завершать приложение. Следующий запуск только с новой средой и прежней БД. Проверить ровно одну отчётную строку каждой фазы и требуемую последовательность. Не восстанавливать значения из метки. БД не читать через SQL, вспомогательные программы или другое приложение.

**R05.** В каждой фазе отправить {"id":"close","op":"close"}, получить успешный null и exit 0. Полное завершение Agent за 10 с, очистка bridge за 5 с. До уборки убедиться в исчезновении наблюдавшихся профилей opencode-rust-bridge-* и завершении дочерних процессов. Нормальный выход Bun координатор проверяет внешним аудитом. Затем можно удалить только каталоги среды фазы. Сохранить общую БД, workspace и плагины до завершения C. Проверить неизменность плагинов. После C убрать собственное окружение. Удаление оставшегося профиля в finally не исправляет провал.
