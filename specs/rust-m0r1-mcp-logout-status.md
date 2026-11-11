# M0.07 — mcp logout reference

Focused runtime **1/1 PASS, 130.657с**. Final runtime/archive/matrix
review **CLEAR; конечный reference принят**. MCPLOGOUT01–04, paired briefs v1.0.0.
Конечный source CLI reference на pinned V2 baseline, не Rust/native parity.

| Фаза | Подтверждённое поведение |
| --- | --- |
| Genuine seed | Frozen accepted M0.05 accept operation создал ровно один OAuth credential и проверил его persistence restart |
| Первый logout | exit0/stderrempty, exact stdout `Removed OAuth credentials for owned`+LF; connections[] |
| Повтор | exit0/stderrempty, exact stdout `No stored credentials for owned`+LF; connections[] |
| Durable absence | Public stop/start с новым положительным PID; connections[] |

Выполнены ровно два logout и один новый ordered unittest. Принятый seed operation
переиспользован по documented test-side API через composition; reject/pending и
остальной auth suite не запускались. Новый runner/lifecycle/fixture не создавался;
изменён только новый test module, production и accepted helpers frozen.

Source config byte/hash unchanged. OAuth transcript остался четырьмя событиями
initialize401→metadata200→authorize302→token200: logout/repeat/restart не добавили
OAuth requests. Один owned synthetic account/profile, без внешних аккаунтов,
моделей и сети. Credential IDs и stderr в новых public facts представлены
счётчиками/типами/хешами; raw streams остаются private/hash-bound.

OS observer подтвердил три live поколения сервиса (initial, seed restart,
post-logout restart) по public PID/start identity/owned CWD, затем их nonrunning.
Owned root удалён, live owned candidates[], callback закрыт. Final public stopped
status и callback closure подтверждены менее10с после stop return. Промежуточные
stop timestamps выведены из записанных start+rounded elapsed с миллисекундной
точностью; это не заявление OS daemon exit code.

Canonical Bun check **35/35, 3.395с, все cached**; AST/global names/diff PASS.
Frozen test/harness/fixture/runtime/contracts связаны SHA256; accepted harness
qualification отдельно hash-bound. Новый module не читает helper implementation,
production или private credential storage. Shared workspace не означает строгую
OS isolation.

Доказательства: [qualification](rust-m0r1-mcp-logout-qualification.json),
[manifest](evidence/rust-m0r1-mcp-logout/manifest.json),
[public archive](evidence/rust-m0r1-mcp-logout/public-observations.tar.gz),
[matrix reconciliation](evidence/rust-m0r1-mcp-logout/matrix-reconciliation.json).

Все969ID и исходные operation/input_variants сохранены. Только logout handler
получает scoped reference; name residual остаётся missing/partial M0.29. Help и
missing-name evidence переиспользованы без fresh rerun claim; whole commands0.
Unknown server, local/no integration, multiple accounts/credentials, refresh,
provider logout, transport, broader HTTP/auth M0.38/M5.16 и full CLI/Rust parity
остаются открытыми.

Следующий пункт **M0.08 — reference session list**.
