# E6-D5 D45 v1.3 · M5.09.r.editor.provider.models.remove.transform-order

D45-R1. Promise. В синхронном ctx.provider.transform(editor => {...}) проверять editor.get(id), list() по порядку вставки, полные provider, [...models], sourceConnection после каждого действия, сохранность позиций и ссылок записей, исходного каталога по независимому снимку на выходе обработчиков. Каждая целевая операция возвращает undefined. X активен с моделями z,a, Y скрыт через sourceConnection {type:"env",name:"TEST_UNUSED"} с моделью hidden. Операции над моделями сохраняют провайдер и подключение. Проверять неизменность исходных массивов и моделей по независимому снимку. ctx.provider.get/list проверять до сериализации, get видит Y, list исключает Y, location в Promise {directory:ctx.location.directory}, в Effect полная ctx.location. Список моделей проверять в редакторе.

editor.models.remove(X,z) оставляет только a. Повтор, неизвестная модель и отсутствующий Z ничего не меняют, Z не возникает. Удаление hidden оставляет Y с пустой картой и подключением.

D45-R2. A добавляет X/Y, B применяет операцию, C проверяет полный результат. Явный reload возвращает undefined и ABC. Снятие B даёт ровно AC с исходными моделями, два стабильных чтения, следующий reload AC, снятие C даёт A, снятие A восстанавливает каталог. Повторный dispose B ничего не меняет.

D45-R3. Нет ранней очистки или отдельного финализатора редактора. Маркеры владельцев единожды до EOF, exit 0. RPC 5000 мс, счётчики настройки свободные.

Сначала прислать план. Писать только rust/target/seq-refactor-worktree/rust/e2e/tests/model-context/d45*.ts и test_d45.py рядом. Можно адаптировать публичные фикстуры и тесты D29, уже принятые D37+ и driver, finalizer_markers из tests/agent-context. Не читать продукт или зависимости. Импорты Plugin/Rpc из @opencode/plugin либо /effect, Provider/Model из @opencode/schema/provider и /model, Effect/Schema/Scope/Fiber/Deferred/Cause/Exit из effect. CLI opencode-rust bridge --bun ABS_BUN --host ABS_HOST, JSONL instance.open, rpc.call, instance.dispose, close. M4 без сети и секретов. Только координатор запускает из продуктового rust/e2e PYTHONPATH=tests/agent-context python3 -m unittest discover -s tests/model-context -p 'test_d45.py' -v и проверяет типы Bun.

D45-R1. Сначала вызвать editor.models.remove(Z, z), пока Z отсутствует, а X содержит z. Проверить полную неизменность каталога. В отдельной проверке разместить разные модели с одинаковым ключом z у X и Y. Удаление z у X сохраняет z у Y с исходным значением и подключением. Восстановить начальные данные и выполнить исходный сценарий.
