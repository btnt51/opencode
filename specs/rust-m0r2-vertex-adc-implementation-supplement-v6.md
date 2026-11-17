# Private correction supplement v6

ADC01–06, 16 случаев и 9 requests неизменны. Production edits NONE.
Review6 нашёл medium ADC05: объединение ошибок пропускает удаление root при
существующей cleanup failure. Attempt6 unsuccessful по review; сохранить runtime6.
Перед исправлением зарезервировать attempt7 того же бюджета.

Tester исправляет own launcher и добавляет test_cleanup.py. Удаление root всегда
выполняется; operation failure и первая cleanup failure не затираются. Небольшой
экспортируемый finalize_root_cleanup используется и actual finally, и regression;
не создавать копию алгоритма или framework.

Regression с настоящим temporary directory, marker file и prior cleanup failure,
без SDK/model/mocks/production reads: проверить удаление и сохранение первой ошибки.
Native Н из runtime6 reuse при неизменных runner/oracle/runtime inputs; не называть
его runtime7. Новый readiness manifest7 связывает изменённый launcher с hashes.
Regression, readiness, canonical check и affected ADC05 review обязательны.
Новый Original target для этого Python failure-path fix не требуется.
