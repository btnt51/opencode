# E6-D4 D33 v1.0 · M5.09.r.editor.provider.remove.transform-order

D33-R1. Promise. Синхронный редактор внутри ctx.provider.transform(editor => {...}). editor.get(id) возвращает {provider:Provider.Info,models:ReadonlyMap<string,Model.Info>,sourceConnection?:ConnectionInfo} или undefined, list() в порядке вставки. Проверять полные значения X/Y, модели и подключение после каждого изменения, порядок и ссылки прочих записей, полное совпадение исходных записей с независимым снимком на выходе каждого обработчика. Проверять публичные ctx.provider.get/list до RPC, location в Promise {directory:ctx.location.directory}.

editor.remove(id) возвращает undefined. Удалить X, проверить отсутствие в get/list, сохранность Y, повторное удаление и неизвестный ID без изменений. Ранняя ссылка X сохраняет полное значение.

D33-R2. A добавляет активный X с двумя моделями и скрытый Y с sourceConnection:{type:"env",name:"TEST_UNUSED"}. Контекст get находит Y, list исключает. B применяет операцию, C наблюдает. Явный reload даёт undefined и ABC. Снятие B даёт ровно AC с исходным X, два стабильных чтения, следующий reload AC, снятие C даёт A, снятие A восстанавливает исходное состояние. Повторный dispose B ничего не меняет.

D33-R3. Нет ранней очистки или отдельного финализатора редактора. Маркеры владельцев единожды, EOF и exit 0. Срок RPC 5000 мс, счётчики настройки свободные.

Сначала прислать план. Писать только rust/target/seq-refactor-worktree/rust/e2e/tests/model-context/d33*.ts и test_d33.py. Разрешены публичные фикстуры D25–28 и уже принятые D29–D32, driver, finalizer_markers из tests/agent-context. Не читать продукт и зависимости. Публичные импорты Plugin/Rpc из @opencode/plugin либо /effect, Provider/Model/Location из @opencode/schema/*, Effect/Schema/Scope/Fiber/Deferred/Cause/Exit из effect. CLI opencode-rust bridge --bun ABS_BUN --host ABS_HOST, JSONL через instance.open, rpc.call, instance.dispose, close. Изоляция M4 без сети и секретов. Только координатор запускает из продуктового rust/e2e PYTHONPATH=tests/agent-context python3 -m unittest discover -s tests/model-context -p 'test_d33.py' -v и проверяет типы Bun.
