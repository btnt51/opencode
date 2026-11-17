# Public correction supplement v6

ADC01–06 и oracle 16 cases / 9 requests неизменны. Начать после reserve7.

ADC05: cleanup всегда пытается удалить существующий owned root, даже при ошибке
receiver cleanup/child reap. First operation failure сохраняется отдельно;
прежняя cleanup failure не заменяется успешным последующим удалением.

Разрешены только own launcher.py и новый test_cleanup.py в tests/vertex-adc-resolution.
Экспортируемая функция собственного launcher:
`finalize_root_cleanup(root, prior_failure, evidence_path) -> result`.

Публичный контракт:
- root — собственный Path либо None; evidence_path вне удаляемого root;
- удаление существующего root выполняется независимо от prior_failure;
- возвращает и записывает JSON result с rootRemoved, cleanupFailure, rootFailure;
- успешное удаление: rootRemoved true, rootFailure null; cleanupFailure сохраняет
  ненулевой prior_failure, иначе null;
- ошибка удаления отражается в rootFailure и становится cleanupFailure только
  при отсутствии предыдущей cleanup failure;
- этот же finalizer вызывает actual-run finally; отдельный тестовый дубль запрещён.

Regression: создать настоящий temporary parent, owned root и marker file;
передать {"stage":"receiver-cleanup","detail":"prior"}. Проверить удаление root,
сохранение ошибки и совпадение returned result с сохранённым evidence вне root.

Из own test directory: `python3 -m unittest test_cleanup.py`.
Никаких SDK/model/Original calls, mocks или production reads. Сначала corrections
и отчёт готовности, затем gates по команде coordinator. Первый failed gate STOP.
Runtime6 reuse только при неизменных inputs; это не новый native прогон.
Manifest7 связывает исправленный launcher с readiness.
