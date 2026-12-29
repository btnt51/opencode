# E6-D6 D52 v1.0 · M5.10.r.model.list.finalizer

D52-R1. Сохранить матрицу D51 v1.1, полные ответы Effect и наследование compatibility.
D52-R2. Два независимых процесса. После ABC и двух чтений B завершить область через Effect.fail(expectedError) либо прервать ожидающую fiber. В первом случае проверить Exit.isFailure, ровно одну причину в exit.cause.reasons, Cause.isFailReason(reason) и reason.error === expectedError. Во втором через Deferred дождаться готовности, подтвердить незавершённость fiber, имя B и отсутствие маркера, затем прервать и дождаться Exit.isFailure с Cause.hasInterruptsOnly. В обоих случаях автоматическое снятие B даёт ровно AC и имя A. Сохранить остальные проверки восстановления D51.
D52-R3. Маркер области ровно один сразу после завершения и до EOF. Владелец жив до instance.dispose, затем один маркер. Нет собственного финализатора метода. Ошибка и прерывание относятся к области после успешного вызова.

Manifest 6-012 /tasks/194, context:effect.model.list, SC.PLUGIN, typed-service-boundary, без дополнительного порядка или обязательного отказа backend. Зависимость M5.10.r000. Сохранить источники D51. Только при подтверждённом расхождении разрешены packages/core/src/{model,state,plugin/host}.ts, rust/bridge-host/{main,sdk}.ts в epic-six. Без изменений клиента, Original и тестов.
