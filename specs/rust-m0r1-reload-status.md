# M0.19 — конечный reference-профиль reload

**Принят конечный reference-профиль; финальное ревью CLEAR.**
RELOAD01–04, briefs v1.0.7; три CLI-вызова/один независимый тест:
**1/1 PASS за 80.908 с**. Baseline `3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a`.
Production/shared helper не менялись; это source reference, не Rust parity.

## Наблюдаемое поведение

- После публичной активации проектный агент показывает RELOAD_OLD. File watcher
  отключён до запуска. После намеренной записи NEW, но до CLI, API всё ещё показывает
  OLD. Explicit-server reload завершается естественно exit0, stdout Configuration
  reloaded+LF, stderr пуст. Повторная integration/plugin activation затем даёт NEW.
- Standalone естественно завершается exit0 с тем же stdout/пустым stderr; root
  наблюдает отдельные CLI/owned child generation без обнаружения private endpoint
  или credentials. Managed PID/URLs/version и состояние сессии не меняются.
- Явный owned bound non-listening endpoint: natural exit1/пустой stdout; первая
  логическая ANSI-stripped строка Error: Could not reach server at REFUSED_URL.
  Оставшийся framework trace приватен. Нет успешного fallback на managed service.

После каждого вызова подтверждены agent NEW, прежний canonical export единственной
пустой titled session, точный sentinel inventory с сохранением pagination metadata,
пустой active map, stable health и намеренно NEW config bytes. Это не inference.

ORIGINAL/OLD/NEW/after snapshots содержат фактические bytes. Cleanup независимо
восстанавливает ORIGINAL перед frozen helper cleanup; ожидания helper не меняются.
Проверены actual start/reap/deadlines/no harness timeout/signal/fallback, managed
и standalone child original nonrunning/rootabsent. Daemon exitcode не заявляется.
CLI30s, service90s, frozen stopped witness10s; HTTP typed503/read-partial rules
сохранены. Canonical Bun35/35 (35cached,3.906s), AST/globalnames/bindings проверены.

## Сохранённые неуспешные попытки

Capture v101-r1 не принят: до повторной активации после reload тестовый агент
отсутствовал в immediate catalog; изменённый helper fixture не был восстановлен,
поэтому общий cleanup false, хотя public stop/stopped witness прошли и root удалён.
После уточнения public activation и ORIGINAL restore capture v103-r2 прошёл все
три случая и cleanup. Ни один capture не заменяет независимую приёмку.

Unexecuted draft v104 сохранён отдельно. Независимый v105-r1 завершился setupERROR
за0.014s до любого CLI: внешний объект не настроил composed inner helper. Root
удалён, приложения не запускались; OSwitness не мог установить процессы без
обязательного evidence file. Это ошибка стенда, не приложения. Публичный v1.0.6
уточнил exact inner setup, JSON-safe evidence, API predicates и lifecycle facts.
R2 normal-path прошёл1/1 за80.717s; ревью подтвердило поведение/48members/62bindings,
но RELOAD04 требовал сохранения поздних partial streams в существующих timeout
handlers. R2 сохранён без приёмки; после узкого уточненияv1.0.7 повторён полный
тот же corpus (текущий R3), без новых случаев или fault injection.

[Qualification](rust-m0r1-reload-qualification.json),
[manifest](evidence/rust-m0r1-reload/manifest.json),
[public archive](evidence/rust-m0r1-reload/public-observations.tar.gz),
[matrix reconciliation](evidence/rust-m0r1-reload/matrix-reconciliation.json).
Original streams/config/session/system/agent prompts PRIVATE/hash-bound; публикуются
отдельные recursive projections и определения синтетических fixtures.

Матрица805accepted/164missing;969ID/original operations/variants
сохранены. Help fixture переиспользован, два local parameter residuals missing/partial
M0.29, wholecommands0. RUN09/MODELS06M6.12 открыты. Следующий **M0.20 stats**.
