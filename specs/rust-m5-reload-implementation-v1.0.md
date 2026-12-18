# Реализация 6-058 / M5.11.r02 v1.0

Один результат. Reload одного явно выбранного локального источника действительно заменяет версию A на B, закрывает A и удаляет её регистрации. Основания — Н 2.3.2 specs/evidence/rust-m5/6-058/reference.json.gz, pinned Plugin lifecycle и принятый M1c.

**PR01. Входы.** Один постоянный абсолютный package target, один server.js. Пакет fixture-reload, version 1.0.0 и 2.0.0, type module без exports. Открытие через существующий bridge JSONL, mode promise. Наблюдавшийся Original HTTP location.reload и Native instance.reload имеют разные протоколы.

**PR02. A.** После open зарегистрированы fixture.reload.version и onlyA. Version возвращает {revision:"A",input}, onlyA возвращает {method:"onlyA",input}. Метод onlyB недоступен. Marker ровно setup A.

**PR03. Реальная замена.** Перезаписать выбранные manifest/server.js bytes B по прежним путям и вызвать instance.reload. Новый handle отличается, старый недействителен. По контракту M1c reload ждёт cleanup и reactivation. К успешному ответу есть cleanup A и setup B. Последовательность ровно setup A → cleanup A → setup B. Version нового instance возвращает B, onlyB работает, onlyA недоступен. Внешняя ошибка RPC на Native — действующий CALL_FAILED. Старый handle даёт INVALID_HANDLE.

**PR04. Сохранение M1c.** Сохранить instance KV при reload, изоляцию остальных instances, deadlines, cancellation/control ordering и отсутствие повторных ответов. Не обходить кеш всех неизменённых модулей. Обновление выбранного источника должно учитывать фактическое изменение его версии или bytes, сохраняя зависимости и остальные instances. Учесть закреплённый packages/plugin/src/source.ts и source.bun.ts.

**PR05. Завершение.** Close добавляет единственный cleanup B. Успешный null, exit 0/EOF, реальный bridge-профиль исчезает до внешней уборки за прежние 5 с. Открытие и реконструкция — 60 с. Входные A.js и B.js неизменны.

Менять при необходимости rust/cli/src/** и rust/bridge-host/**. Сохранить M4 и explicit source selection. Failed replacement rollback, explicit dispose и новые pending-call сценарии исключены, их прежние гарантии не ослаблять. Тесты принадлежат тестеру. Сборку и проверки выполняет координатор.

## Публичный контракт 6-058 / M5.11.r02 v1.0

Новые файлы только rust/e2e/tests/plugin-reload/. Доступны абсолютные OPENCODE_TEST_RELOAD_ROOT, OPENCODE_TEST_PLUGIN_ROOT, OPENCODE_TEST_EFFECT_ROOT, OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST. В первом каталоге разрешено только читать исходные A.js и B.js. Разрешено повторно использовать публичный драйвер rpc-correlation.

**PR01. Фикстура.** В собственном временном каталоге пакета создать package.json {"name":"fixture-reload","version":"1.0.0","type":"module"}. Скопировать A.js в server.js и проверить SHA-256 839eadaa6eb4fc7534b9f3352ddb32be83e84cb80c5eb25f71b191062b0962bc.

Подключить предоставленные публичные SDK dependencies через node_modules/@opencode/plugin и node_modules/effect. Запустить BIN bridge --bun BUN --host HOST с изолированным TMPDIR.

```json
{"id":"open","op":"instance.open","mode":"promise","directory":"ABS_WORKSPACE","plugins":["ABS_PACKAGE_DIR"]}
```

Ответ {"id":"open","ok":true,"result":{"instance":"A_HANDLE"}}.

**PR02. A.** Пример запроса JSONL

```json
{"id":"a-version","op":"rpc.call","instance":"A_HANDLE","rpcID":"fixture.reload","method":"version","input":{"phase":"initial"},"timeoutMs":5000}
```

Version result {"revision":"A","input":{"phase":"initial"}}. Для onlyA результат {"method":"onlyA","input":{"phase":"initial"}}. Для onlyB получить ok false и error.code CALL_FAILED. WORKSPACE/reload.jsonl содержит только {"event":"setup","revision":"A"}.

**PR03. B.** По тем же путям заменить manifest version на 2.0.0 и server.js точной копией B.js с SHA-256 f24a330de7025ead78a23d20cdd48fccb9bdfa2f50c015eb414073b2bb713ac6. Не менять target/entrypoint и не добавлять query.

```json
{"id":"reload","op":"instance.reload","instance":"A_HANDLE"}
```

Успешный ответ содержит новый B_HANDLE. К ответу записи ровно setup A, cleanup A, setup B. Version B_HANDLE возвращает B и новый input. onlyB работает, onlyA даёт CALL_FAILED. agents.list со старым handle даёт INVALID_HANDLE. Все ответы сохраняют свои request IDs.

**PR04. Прежние гарантии.** Координатор повторяет неизменённые BridgeM1CTest.test_promise_and_effect_reentry_is_instance_scoped_and_reload_retains_state и test_reload_waits_for_promise_cleanup_and_effect_finalizers. Не менять эти файлы и fixtures.

**PR05. Закрытие.** JSONL close даёт успешный null, exit 0/EOF без дублей. Записи теперь ровно setup A, cleanup A, setup B, cleanup B. Реальный bridge-профиль исчезает до уборки TMPDIR за ≤5 с. На open/reload действует прежний предел 60 с. Проверить неизменность исходных A.js и B.js.

Из продуктового rust/e2e выполнить

```bash
PYTHONPATH=tests/rpc-correlation python3 -m unittest discover -s tests/plugin-reload -p 'test_*.py' -v
```

HTTP-формат ошибок Original не переносить на JSONL. Reload failure и dispose отдельно не квалифицируются.
