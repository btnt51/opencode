# M0-R1-CLI-SERVICE implementation brief v1.1

Requirements R1V01–08. Normative companion: `rust-m0r1-service-public-contract.md`.
The companion v1.1 amendment fixes the exact report/manifest/PID schema.

R1V01 Authenticity: unchanged baseline3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a,
ordinary entrypoint/parser/configs/Solid preload. Eight explicit official Bun build
profiles bind name opencode, version9.8.7, artifact cli and companion channel.
Record exact defines/argv. No source rewriting, handler/parser substitution,
dependency installation or release-build execution. Statically freeze selected
dependency manifest/digest and build bindings before application capture.

R1V02 Containment: retain12 controls, actual HOME/private contents, UID, denied
network, sanitized env, closed stdin/nonTTY,15s/1MiB child bounds and generation
cleanup. Closed fixtures only. Valid registration fixtures ONLY for status;
their PID must belong to an attested controller-owned process in that child's
PID namespace. Reject arbitrary/live-user PIDs. Other invocations require absent
registrations or the exact malformed/invalid fixture. Never execute start,
restart, serve or signal fixture registration PIDs.

R1V03–06 Behavior: companion A–E exactly165 scenarios/207 CLI children. Fresh
private state per scenario; share only between its ordered children. Cover channel
config/DB paths, password persistence/redaction, config migration/nonoverwrite,
registration eligibility/order and nonspawning status/stop.

R1V07 Evidence: closed probe-cli-service.ts --preflight|--run; inherited report,
identity/containment plus companion amendments. Raw outcomes unproven; freeze
independent expectations before capture and adjudicate separately. Bind sources,
controller/oracle/reports completely. Missing evidence fails.

R1V08 Delivery: this reference scope only; preserve34 accepted coordinator-frozen
artifacts. No registry promotion, native implementation, fullCLI/M0 closure or
JS-plugin scope reduction.

Production ownership: new rust/tools/probe-cli-service.ts and necessary changes
only in rust/tools/cli-runtime/{controller.ts,identity.ts,supervisor.py}. Selected
handler seeds: service get/set/status/stop, debug paths. Preserve old policies.
Stop's static imports require server-connection/standalone/public-client closure;
do not execute Core/Server. Verify actual selected closure instead of assuming134.
Tester owns dedicated tests/cli-service; coordinator owns briefs/status/evidence.

Private technical references in pinned B: packages/cli/src/services/service-config.ts,
database-path.ts, commands/handlers/service/{status,stop}.ts,
services/server-connection.ts, packages/client/src/effect/service.ts,
packages/cli/script/build.ts:151 and src/version.ts. Shared service filename family
differs from DB family: prod shares DB only. Version defines are build inputs.

Root alone executes tests/controllers/apps. Required: harmless preflight,
independent tests, cleanup audit, strict/lint/AST, canonical check. Shared execution
changes require fresh original28,coverage62,state78/117 captures/adjudication and
their existing suites. Final reviewer checks both briefs, full matrix and diff.

v1.1: behavioral matrix unchanged165/207. Root freezes public identity manifest
before preflight/capture. Owned namespace wrapper remains alive around status;
registration-derived signals prohibited, generation-owned cleanup authorized.
