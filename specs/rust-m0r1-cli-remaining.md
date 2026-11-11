# M0-R1 CLI remaining obligations

**Current checkpoint, 2026-11-11:** retained text TUI MVP and historical repair are accepted. M0.01 debug-startup reference is now accepted; [M0.02 finite matrix](rust-m0r1-cli-matrix-status.md) is accepted; [M0.03.a explicit TUI reference](rust-m0r1-root-tui-a-status.md) is accepted; [M0.03.b configured managed startup/reuse](rust-m0r1-root-tui-b-status.md) is accepted; [M0.03.c version policy](rust-m0r1-root-tui-c-status.md) accepted in its declared source/compiled dev profile; [M0.03.d standalone lifecycle](rust-m0r1-root-tui-d-status.md) accepted in configured source-dev runtime; [M0.03.e explicit connection errors](rust-m0r1-root-tui-e-status.md) accepted for missing/wrong password and refused TCP; [M0.03.f explicit existing-session selection](rust-m0r1-root-tui-f-status.md) accepted in wide source-dev TUI; [M0.03.g continue latest/empty Home](rust-m0r1-root-tui-g-status.md) accepted with disclosed evidence reuse/reconciliation; [M0.03.h startup prompt](rust-m0r1-root-tui-h-status.md) accepted as reference qualification + Rust target delta (baseline H01 remains failed); [M0.03.i root permission modes](rust-m0r1-root-tui-i-status.md) accepted in four finite reference phases; [M0.03.j session selection errors](rust-m0r1-root-tui-j-status.md) accepted; [M0.03 finite root handler](rust-m0r1-root-tui-status.md) accepted with all nine parameter residuals retained under M0.29. [M0.04 mcp add](rust-m0r1-mcp-add-status.md) accepted in finite writeback profile; [M0.05 mcp auth](rust-m0r1-mcp-auth-status.md) accepted in finite three-branch OAuth reference; [M0.06 mcp list](rust-m0r1-mcp-list-status.md) accepted in three settled local stdio profiles; [M0.07 mcp logout](rust-m0r1-mcp-logout-status.md) accepted for removal/repeat/durable absence; [M0.08 session list](rust-m0r1-session-list-status.md) accepted for seven local non-TTY cases; [M0.09 session export](rust-m0r1-session-export-status.md) accepted for four raw/sanitize/missing cases; [M0.10 session import](rust-m0r1-session-import-status.md) accepted for five local/repeat/HTTP-destination/syntax/schema cases; [M0.11 session delete](rust-m0r1-session-delete-status.md) accepted for parent/child removal and repeated absent ID; [M0.12 run](rust-m0r1-run-status.md) accepted as seven-case reference characterization with disclosed JSON functional failures and open RUN09 under M6.12; [M0.13 mini](rust-m0r1-mini-status.md) accepted for six finite PTY phases; [M0.14 serve](rust-m0r1-serve-status.md) accepted for five finite loopback cases; [M0.15 api](rust-m0r1-api-status.md) accepted for nine finite CLI calls; [M0.16 acp](rust-m0r1-acp-status.md) accepted for two finite process lifecycles/four local prompts; [M0.17 models](rust-m0r1-models-status.md) accepted as four-case reference characterization; standalone counterexample is functional FAIL/MODELS06 open M6.12; [M0.18 pair](rust-m0r1-pair-status.md) accepted for default/HTTP/HTTPS/occupied-port source reference; QR presentation only; [M0.19 reload](rust-m0r1-reload-status.md) accepted for explicit OLD-to-NEW, standalone selection/lifecycle and refused selected endpoint; [M0.20 stats](rust-m0r1-stats-status.md) accepted for ten finite source cases; [M0.21 upgrade/update](rust-m0r1-upgrade-status.md) accepted for six isolated genuine installer cases; next M0.22 uninstall. Full CLI/M0 and native parity remain open.

Executable breakdown: [M0.01–M0.30](rust-migration-tasks.md).
See [startup acceptance](rust-m0r1-debug-startup-status.md) for scope, hashes,
17/17 independent checks, 35/35 Bun check and replay limitations.

Pinned baseline3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. All45 canonical nodes
plus update have accepted help; invalid parsing does not establish valid handlers.
Only accepted scoped qualifications may establish behavior, not this worklist.

| Nodes | Accepted handlers | Remaining profiles |
| --- | --- | --- |
| Root | fixed5case explicit reference M0.03.a plus configured source-dev startup/reuse M0.03.b and scoped version policy M0.03.c plus standalone lifecycle M0.03.d and scoped explicit errors M0.03.e plus explicit existing-session selection M0.03.f and scoped continue M0.03.g | Finite handler A–J accepted; explicit unproven aliases/true-false/negation/quoted-empty/missing values under M0.29; cross-cutting config/globals/completeness/platforms under M0.27/.28/.30/.36; native parity M6.12 |
| auth and list/login/logout/switch | fixed88cases/93CLI source-local owned-fixture profile;86servers/397HTTP | Other auth/config/env/channel/platform/legacy profiles and native Rust parity |
| debug and agents/config | fixed v1.1:21assertions/15groups/26CLI/13servers/66HTTP after explicit activation | Fixed early-startup profile now accepted separately; other profiles/channels/platforms; native Rust parity |
| debug paths | fixed local10selectors/env/DB; eight channel DB filenames | Other selector/channel/env/platform combinations |
| mcp and add/auth/list/logout | mcp add finite writeback M0.04, auth three-branch OAuth M0.05 list three settled stdio profiles M0.06 and logout removal/repeat/durable absence M0.07 | General option residuals M0.29; broader HTTP/cancel M0.38 and native auth/transport M5.16/M5.15 remain open |
| plugin and add/check/list/remove/update | fixed settled36/65 source/local owned-fixture profile;17server launches/66HTTP | Cold-start inventory; remote resolution; broader JS/legacy/Effect/lifecycle/TUI; channels/platforms/Rust parity |
| service and get/set/unset | fixed local state78/117; selected eight-channel get/set, migration/sharing/collisions; fixed lifecycle M/N active mutations | Remaining fields/operations/channel combinations and host failure profiles |
| service status/stop | selected offline absent/corrupt/unreachable status and absent/corrupt stop; fixed lifecycle healthy source-local/dev discovery and real stop | Broader channel/host/platform profiles |
| service start/restart | fixed lifecycle32/130 source-local/dev election/start/replacement/credentials/PTY/failure/recovery | Other channels/platforms, legacy replacement and arbitrary terminal workloads |
| session and delete/export/import/list | session list seven-case M0.08, export four-case M0.09 import five-case M0.10 and delete parent/child/repeat M0.11 source profiles | List/export/import/delete parameter residuals M0.29; broader connections/pager/platform/native parity open |
| run | Seven-case finite source characterization M0.12; JSON functional failures disclosed | RUN09 complete positive/error JSON under M6.12; fifteen parameter residuals M0.29; broader/native parity open |
| mini | Six finite source PTY phases M0.13 | Eleven parameter residuals M0.29; full command/native parity open under M6.12 |
| serve | Five finite source loopback cases M0.14 | Five local parameter residuals M0.29; full command/native parity open under M6.12 |
| api | Nine finite source CLI calls M0.15 | Six local parameter residuals M0.29; full command/native parity open under M6.12 |
| acp | Two finite source process lifecycles/four local prompts M0.16 | Globals/config-defaults M0.29 separately owned; source early-selection observation retained; target model readiness M6.10 and full ACP/platform/native parity open |
| models | Four finite source cases M0.17; standalone functional result disclosed | MODELS06 complete configured standalone M6.12; two parameter residuals M0.29; full/native parity open |
| pair | Four finite source cases M0.18; Link payload/QR presentation | url variants M0.29; independent QR decoding and full/native parity open |
| reload | Three finite source cases M0.19; explicit OLD-to-NEW with session preserved | Two local parameter residuals M0.29; full/native parity open |
| stats | Ten finite source cases M0.20; fixture-derived aggregates and preservation | Twelve parameter residuals M0.29; standalone/seeded default calendar text and full/native parity open |
| upgrade/update | Six genuine isolated curl-installer cases M0.21 | Two target/method parameter residuals M0.29; other methods/platforms/native parity open; no public dry-run flag |
| uninstall | none | Isolated removal/data-preservation/repeat/platform |
| Framework globals | help/selected invalid parsing | version/completions/wizard/log-level/print-logs/interactions |
| Cross-cutting | pinned Linux scopes | inheritance/negation/legacy/platform/Rust parity |

M0-R1-CLI-SERVICE is accepted2026-11-10 for its fixed165scenario/207child
channel/migration/nonspawning reference profile after final review CLEAR.
This worklist retains every remaining CLI requirement above; accepted corpora do
not promote whole commands or platforms. Continue M0-R1 before other domains.
Full CLI/M0 stay open. No new native M3 work.

M0-R1-CLI-LIFECYCLE v1.5 is accepted2026-11-10 for its fixed32scenario/130child
source-local/dev-compiled API-only reference profile, independent17/17 and final
review CLEAR. See `rust-m0r1-lifecycle-v15-qualification.json` and replay notes.
Only those selected profiles are promoted; native Rust CLI parity remains open.

M0-R1-CLI-PLUGIN v1.4 is accepted2026-11-10 for its explicit settled reference
profile:36cases/65plugin captures,17server launches,66HTTP requests,21Git
repositories and27/27 independent tests; final review CLEAR. Physical proof
covers355generations and3051paths, with45sampled auxiliary misses disclosed.
See `rust-m0r1-plugin-v14-qualification.json` and replay notes. Initial cold-start
inventory race and all remaining profiles stay open. Full CLI/M0/native Rust
parity are not accepted by this qualification.

M0-R1-CLI-AUTH v1.5 is accepted2026-11-10 for its fixed88case/93CLI/86server/
397HTTP source-local profile,17/17 independent tests and final review CLEAR.
Artifact rejection coverage includes72required-member omission variants,
9encoding/JSON variants and2nested-inventory variants with later same-case
failure preservation. Physical audit verifies465union generations and4538paths
absent, with external matches for267mandatory and9auxiliary mappings; sampling
is not exhaustive. See [Auth status](rust-m0r1-auth-status.md) and its qualification/replay.
Other auth profiles, native Rust parity, full CLI and full M0 stay open.

M0-R1-CLI-DEBUG-REFERENCE v1.1 accepts21assertions over15shared inputgroups after
explicit integration/plugin activation. Fullcapture26CLI/13servers/66HTTP,
independent21/21, rootaudit98generations/13781paths and54mandatorymappings,
canonical35/35, runtime/testreviewCLEAR. Failedv1.0.1r1/r2 remainunaccepted.
Early-startupvariability, nativeparity/fullCLI/fullM0 remainopen.
See [debug status](rust-m0r1-debug-reference-status.md) andqualification.

M0.01 startup acceptance supersedes the historical early-startup-open statement above only for its fixed 20-group profile. Other debug profiles remain open.
