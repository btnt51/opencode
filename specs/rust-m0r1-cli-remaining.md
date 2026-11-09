# M0-R1 CLI remaining obligations

Pinned baseline3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a. All45 canonical nodes
plus update have accepted help; invalid parsing does not establish valid handlers.
Only accepted scoped qualifications may establish behavior, not this worklist.

| Nodes | Accepted handlers | Remaining profiles |
| --- | --- | --- |
| Root | none | Default/TUI, server selection, config/env/defaults, valid flags/positionals |
| auth and list/login/logout/switch | none | Credentials, selection, interactive/noninteractive, failures |
| debug and agents/config | none | Valid handlers and config resolution |
| debug paths | fixed local10selectors/env/DB | Channels selected next; other platform/env combinations |
| mcp and add/auth/list/logout | none | Config, cardinalities, transport/auth/errors |
| plugin and add/check/list/remove/update | none | Config, JS compatibility, packages/lifecycle/errors |
| service and get/set/unset | fixed local state78/117 | Channel sharing/collisions/migration selected next; active mutation/host failures |
| service status/stop | none | Offline absent/corrupt/unreachable selected next; healthy discovery/real stop open |
| service start/restart | none | Election/start/replacement/credentials/PTY/failure/recovery |
| session and delete/export/import/list | none | Valid handlers/defaults/boundaries/data/connection |
| acp/api/mini/models/pair/reload/run/serve/stats | none | Valid handlers/positive boundaries/cardinality/config/env/defaults/errors |
| uninstall/upgrade/update | none | Detection/dryrun/install/update/uninstall/rollback/platform |
| Framework globals | help/selected invalid parsing | version/completions/wizard/log-level/print-logs/interactions |
| Cross-cutting | pinned Linux scopes | inheritance/negation/legacy/platform/Rust parity |

Next coherent domain: M0-R1-CLI-SERVICE, channel-aware config/migration and
nonspawning service behavior. Fixed165 scenarios/207children; paired v1.1 briefs
and public companion settle behavior/schema. Full CLI/M0 stay open. No new native M3 work.
