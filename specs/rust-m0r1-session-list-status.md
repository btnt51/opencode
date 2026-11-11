# M0.08 — session list reference

Focused runtime **1/1 PASS, 108.440с, семь CLI invocations**. Final
runtime/archive/matrix review **CLEAR; конечный reference принят**.
SESSLIST01–05, paired briefs v1.0.3, pinned V2 source CLI reference.

| Случай | Результат |
| --- | --- |
| Empty table / JSON | stdout0bytes / []+LF, exit0/stderrempty |
| Seeded default table / JSON |100 подходящих rows, updated/id descending |
| JSON max-count1 | ровно newest eligible session |
| Table max-count101 | все101 eligible session |
| Refused explicit URL | exit1, stdoutempty, exact Could not reach server at URL+LF |

Fixture содержит100 root-directory sessions, одну same-project subdirectory
session, outside-project decoy и genuine imported child: всего103 сессии.
Child newer than all eligible roots, поэтому его исключение доказывает parent
filter, а не отсечение limit. Root/subdir share projectID; outside отличается.
Выборка проверена независимо по metadata, полученным при создании, без oracle
из текущего CLI list. Child seed — public export/import без модели; пустой fork
не подменял fixture и не использовался. Import не объявлен квалифицированным M0.10.

JSON содержит ровно id/title/updated/created/projectId/directory в заданном
порядке, indent2+LF. Table без header, ID/title/updated разделены TAB; CR/LF/TAB
в title заменены по одному пробелу. Date oracle — supplied Bun public
new Date(updated).toLocaleString() без options, проверены en-US и UTC.

Полные SessionInfo103 до/после CLI совпали; config/Git fixture config unchanged,
active data{} до/после, public service identity stable. Frozen TestMcpList API
переиспользован через composition; его MCP test не запускался, MCP fixtures,
модели и tools не запускались. Новый process runner/lifecycle не создавался.

Observer подтвердил один live service generation по public PID/start identity/
owned CWD и его nonrunning. Owned root удалён, live owned candidates[]. Exact
stopped witness получен через4.133с после stop return, внутри10с. Это не заявление
OS daemon exit code. Source baseline tracked clean до/после.

Initial capture v1.0.0-r1 проверил все7CLI, child/filter/date/refused setup и
cleanup; он не является final unittest acceptance и не имеет заявленного live
OS witness. Tester сообщил import-only ModuleNotFoundError до supplied PYTHONPATH;
app не запускался, это не retained coordinator suite и не переименованный PASS.
Final ordered discover выполняет ровно один новый test. Статические замечания к
setup/fixtures/evidence и date oracle исправлены до финального app suite.

Canonical Bun **35/35, 3.36с, все cached**; AST/global names/diff PASS. Production
и shared helpers не менялись, executed test/helper/runtime/contracts hash-bound.
Public archive содержит controlled fixture CLI/Git/HTTP streams; auth headers
исключены, synthetic literals сохранены. Реальные аккаунты/credentials не применялись.

Доказательства: [qualification](rust-m0r1-session-list-qualification.json),
[manifest](evidence/rust-m0r1-session-list/manifest.json),
[public archive](evidence/rust-m0r1-session-list/public-observations.tar.gz),
[matrix reconciliation](evidence/rust-m0r1-session-list/matrix-reconciliation.json).

Все969ID и исходные операции/варианты сохранены. Только handler получает scoped
reference; standalone/server/maxCount/format residuals остаются missing/partial
M0.29. Help/zero-max/invalid-format accepted fixtures переиспользованы без fresh
rerun claim. Whole commands0; другие connections/standalone/parser/pager/platform
и full CLI/native parity открыты, как и полный M0–M8.

Следующий пункт **M0.09 — reference session export**.
