# 4-044 / M3.11.r03 v1.0

Одна штатная остановка native сервера для каждого профиля Promise и Effect. Две временные Location A/B и фиксированные alpha/beta plugins. Применяется ранее принятая обычная HTTP Session операция, тот же manifest, локальные provider fixtures и env из 4-031.

IC-R01. A1/alpha, B1/alpha, A2/alpha, A3/beta завершаются после последовательных prompt, awaitIdle и history. В каждом настоящем setup создать один activation ID и записать в свой instance-lifecycle.jsonl запись {kind:"setup",activation,profile,key,location}. Promise возвращает async disposer, Effect добавляет Effect.addFinalizer(() => Effect.promise(...)); каждый пишет такую же запись с kind:"release". Проверить ровно три setup, разные B и beta, общую activation A1/A2. Связать ID с реальными provider/hook receipts. До close releases нет.

IC-R02. Коррелированный POST /experimental/m2/command {id:"cleanup-close",op:"close"} -> ok:true,result:null; дождаться штатного exit code 0. До удаления временных каталогов проверить точное равенство множеств и количества по activation/profile/key/location: для каждого setup ровно один release; посторонних нет. Срок свидетельства — к выходу процесса. Порядок независимых финализаторов не определён.

IC-R03. Проверки отдельных bridge handles: test_m1c_bridge.BridgeM1CTest.test_reload_waits_for_promise_cleanup_and_effect_finalizers, test_m1c_bridge.BridgeM1CTest.test_dispose_and_reload_cleanup_finish_before_close, test_m1d_legacy.LegacyBridgeTests.test_rejected_dispose_attempts_all_once_and_preserves_other_instance. Последняя проверяет отдельный legacy/error профиль. Аварийный shutdown и move в scope не входят.

Эталон M0.55.r03/r06; принятая 4-031 подтверждает selection/reuse. Текущий engine закрывает Bun host, который закрывает SDK instances. Функциональные правки только при воспроизводимом дефекте в rust/cli/src/{agent.rs,serve.rs,agent/execution.rs} либо rust/bridge-host/{main.ts,sdk.ts}. Новый native endpoint не нужен.
