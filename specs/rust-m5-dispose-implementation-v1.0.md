# Реализация 6-059 / M5.11.r03 v1.0

**PD01. Профиль.** Linux ARM64, один публичный bridge, два одновременно открытых экземпляра Promise в разных workspace. Использовать неизменённые A.js и B.js 6-058 и прежние hashes. Оба регистрируют fixture.reload. Вызовы через свои дескрипторы возвращают соответственно A и B.

**PD02. Явное освобождение.** Через публичный opencode.bridge.state каждого экземпляра сохранить разные значения. Instance.dispose A ждёт cleanup, удаляет его KV и возвращает null. К ACK у A только setup A и cleanup A. Старый дескриптор даёт INVALID_HANDLE на rpc.call, agents.list и повторном dispose.

**PD03. Сосед и повторное открытие.** B остаётся доступным, version B, onlyB, прежняя ревизия и значение, без cleanup. Повторно открытый A с прежним источником и каталогом имеет новый дескриптор, рабочую регистрацию A, пустой KV с revision 0.

**PD04. Ресурсы и процессы.** В отдельном Native-контроле дополнительный явно выбранный синтетический Promise-плагин A владеет долгоживущим дочерним процессом. Cleanup останавливает и дожидается именно его. До dispose подтверждаются READY и живая идентичность процесса, к ACK его завершение и метка. Общий bridge/host и B продолжают работать. Проверяется выполнение cleanup, гарантия остановки произвольного JS не предполагается.

**PD05. Завершение.** Успешный close с null, exit 0/EOF, отсутствие оставшихся процессов, удаление фактического bridge-профиля ≤5 с. Dispose/cleanup ≤5 с, open 60 с. Сохранить гарантии M1c и 6-031.

Сначала проверить существующий продукт. Только при подтверждённом дефекте менять rust/cli/src/** или rust/bridge-host/**. Тесты принадлежат тестеру. Координатор выполняет запуск. Сохранить M4, явный выбор и безопасные ошибки. Failed rollback, replacement и новые cancellation-сценарии исключены.

## Публичный контракт 6-059 / M5.11.r03 v1.0

Только rust/e2e/tests/plugin-dispose/ с дополнительной публичной resource-fixture. Можно использовать неизменённые публичные драйверы tests/plugin-reload и tests/rpc-correlation.

**PD01. Два экземпляра.** Абсолютные OPENCODE_RUST_BIN, OPENCODE_BUN, OPENCODE_BRIDGE_HOST, OPENCODE_TEST_RELOAD_ROOT, OPENCODE_TEST_PLUGIN_ROOT и OPENCODE_TEST_EFFECT_ROOT. Проверить прежние SHA A.js и B.js из 6-058, скопировать в разные пакеты. Отдельные workspace и временный TMPDIR без внешней сети, модели и credentials. Запустить BIN bridge --bun BUN --host HOST. Открыть за 60 с каждый

```json
{"id":"open-a","op":"instance.open","mode":"promise","directory":"WORK_A","plugins":["PACKAGE_A"]}
```

Аналогично B. Дескрипторы непустые, разные. rpc.call с rpcID fixture.reload и method version возвращает A или B с исходным input.

**PD02. Освобождение.** Через opencode.bridge.state.put сохранить в каждом экземпляре своё {key,value} и запомнить ответы и ревизии. Отправить {"id":"dispose-a","op":"instance.dispose","instance":"A_HANDLE"}. Получить {"id":"dispose-a","ok":true,"result":null} за ≤5 с. К ответу A/reload.jsonl содержит setup A, cleanup A ровно по одному. Вызов RPC, agents.list и повторный dispose со старым дескриптором дают ok false и error.code INVALID_HANDLE.

**PD03. Изоляция.** B/version и onlyB продолжают отвечать правильно. B/state.get сохраняет прежний revision/value. У B только setup B. Открыть A заново по прежнему target/workspace. Новый дескриптор, новый setup A. Метод state.get прежнего ключа возвращает {"revision":0,"value":null}. A/version вновь A. B остаётся неизменным.

**PD04. Ресурс плагина.** Отдельный запуск с двумя экземплярами. У A дополнительно выбрать свою синтетическую Promise-fixture. Setup запускает только собственный долгоживущий локальный child с явным READY. Возвращаемый cleanup завершает child и ожидает его выхода, затем пишет cleanup-marker. Использовать предоставленный абсолютный BUN, не полагаться на передачу произвольных env. Закрепить resource-fixture до первого запуска.

До dispose подтвердить READY и живой child. Dispose A завершается ≤5 с, к ответу child завершён и marker записан. Координатор независимо проверяет идентичность и reap процесса. Тест не убивает child ради получения результата. Bridge и B живы, B RPC работает. Это отдельный Native-контроль. A.js и B.js неизменны.

**PD05. Завершение.** Штатный close даёт успешный null, exit 0/EOF, cleanup всех оставшихся экземпляров и исчезновение реального bridge-профиля за ≤5 с до уборки. Исходные fixtures неизменны. Координатор повторяет M1c test_reload_waits_for_promise_cleanup_and_effect_finalizers и test_dispose_and_reload_cleanup_finish_before_close.

Из продуктового rust/e2e выполнить

```bash
PYTHONPATH=tests/plugin-reload:tests/rpc-correlation python3 -m unittest discover -s tests/plugin-dispose -p 'test_*.py' -v
```
