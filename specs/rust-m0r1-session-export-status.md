# M0.09 — session export reference

Focused runtime **1/1 PASS, 62.060с, четыре CLI invocations**. Final
runtime/archive/matrix review **CLEAR; конечный reference принят**.
SESSEXPORT01–05, paired briefs v1.0.2, pinned V2 source CLI reference.

| Случай | Подтверждённый результат |
| --- | --- |
| Empty raw | exit0/stderrempty, unwrapped {info,messages:[]} pretty2+LF |
| Nonempty raw | exit0/stderrempty, verified canonical transfer pretty2+LF |
| Nonempty sanitized | exit0/stderrempty, exact declared replacements, остальные поля/order/MIME сохранены |
| Missing ID | exit1/stdoutempty, exact Session not found: ses_sessexport_missing+LF; subsequent GET404 |

Две собственные сессии: newly created empty и публично импортированная история
с двумя settled user messages и synthetic file attachment. User IDs/type/order/
timestamps/text/metadata/full file array и session ID/title/metadata проверены
независимо от canonical API перед использованием его как byte oracle. Import
нормализует порядок свойств; raw stdout повторяет verified canonical order,
а не key order входного import payload. HTTP data wrapper в CLI отсутствует.

Sanitization проверена для session title/location.directory/metadata, обоих
user texts, message metadata, file data/source/name/description. MIME и прочие
поля/ID/order не изменены. Raw и sanitized outputs не меняют stored exports.
После missing-вызова project-list по-прежнему содержит ровно два seeded ID.
Полные session details, canonical exports и configbytes до/после совпали; active
execution data{}, service identity stable. Модели/tools не вызывались; file data
и URI являются объявленными synthetic markers, пользовательские файлы не читались.

Frozen TestMcpList API переиспользован по documented composition, новый runner
или lifecycle не создавался, его MCP test/fixtures не запускались. Production
и shared helpers не менялись. Capture v1.0.1-r1 подтвердил typed fixture, все4
CLI oracles и cleanup с реальным live OS witness, но не является final unittest
acceptance. Статические замечания к новому тесту исправлены до app suite.

Final observer подтвердил один live generation по public PID/start identity/
owned CWD, затем original nonrunning и rootabsent; external owned live candidates[].
Exact stopped status и nonrunning подтверждены в пределах10с после stop return.
Это не заявление OS daemon exit code. Source baseline tracked clean.

Canonical Bun **35/35, 3.47с, все cached**; AST/global names/diff PASS. Executed
code/helper/public contracts/runtime связаны SHA256. Controlled fixture outputs
и redaction markers намеренно публичны; actual encoded auth header исключён.
Слово Basic в public operation prose не является runtime authentication header.

Доказательства: [qualification](rust-m0r1-session-export-qualification.json),
[manifest](evidence/rust-m0r1-session-export/manifest.json),
[public archive](evidence/rust-m0r1-session-export/public-observations.tar.gz),
[matrix reconciliation](evidence/rust-m0r1-session-export/matrix-reconciliation.json).

Все969ID и original operations/input_variants сохранены. Только export handler
получает scoped reference; standalone/server/session/sanitize residuals остаются
missing/partial M0.29. Help evidence переиспользован без fresh rerun. Whole commands0.
Остальные history/file types, interactive omitted ID, parser/negation/modes,
platform/full CLI/native parity открыты. Fixture import не квалифицирует M0.10.

Следующий пункт **M0.10 — reference session import**.
