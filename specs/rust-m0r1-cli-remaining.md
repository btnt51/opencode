# M0-R1 CLI remaining obligations

Pinned baseline3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. All45 canonical nodes
plus update have accepted help; invalid parsing does not establish valid handlers.
Only accepted scoped qualifications may establish behavior, not this worklist.

| Nodes | Accepted handlers | Remaining profiles |
| --- | --- | --- |
| Root | none | Default/TUI, server selection, config/env/defaults, valid flags/positionals |
| auth and list/login/logout/switch | none | Credentials, selection, interactive/noninteractive, failures |
| debug and agents/config | none | Valid handlers and config resolution |
| debug paths | fixed local10selectors/env/DB; eight channel DB filenames | Other selector/channel/env/platform combinations |
| mcp and add/auth/list/logout | none | Config, cardinalities, transport/auth/errors |
| plugin and add/check/list/remove/update | none | Config, JS compatibility, packages/lifecycle/errors |
| service and get/set/unset | fixed local state78/117; selected eight-channel get/set, migration/sharing/collisions | Remaining fields/operations/channel combinations; active mutation/host failures |
| service status/stop | selected offline absent/corrupt/unreachable status and absent/corrupt stop | Healthy discovery/real stop; broader host/platform profiles |
| service start/restart | none | Election/start/replacement/credentials/PTY/failure/recovery |
| session and delete/export/import/list | none | Valid handlers/defaults/boundaries/data/connection |
| acp/api/mini/models/pair/reload/run/serve/stats | none | Valid handlers/positive boundaries/cardinality/config/env/defaults/errors |
| uninstall/upgrade/update | none | Detection/dryrun/install/update/uninstall/rollback/platform |
| Framework globals | help/selected invalid parsing | version/completions/wizard/log-level/print-logs/interactions |
| Cross-cutting | pinned Linux scopes | inheritance/negation/legacy/platform/Rust parity |

M0-R1-CLI-SERVICE is accepted2026-11-10 for its fixed165scenario/207child
channel/migration/nonspawning reference profile after final review CLEAR.
This worklist retains every remaining CLI requirement above; accepted corpora do
not promote whole commands or platforms. Continue M0-R1 before other domains.
Full CLI/M0 stay open. No new native M3 work.
