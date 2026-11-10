# M0-R1-CLI-LIFECYCLE public contract v1.5 amendments

R1L01–08. All unmentioned requirements of rust-m0r1-lifecycle-public-contract.md
v1.4 and public profile-order/runtime clarifications remain normative.
Task ID/schema_version1, profiles, artifacts, global limits and32/130 unchanged.

## Database metadata

Each Snapshot.databases element has exact ordered fields:

```text
{path:absolute-string,exists:boolean,kind:"file"|"directory"|null,
 mode:nonnegative-integer|null}
```

Presence refers to the filesystem node. Absent => kind/mode null. Existing nodes
have measured kind/permission mask. Never capture database bytes. Exact sorted
inventory remains:

```text
/sandbox/xdg/data/opencode/opencode-local.db
/sandbox/xdg/data/opencode/opencode-local.db-shm
/sandbox/xdg/data/opencode/opencode-local.db-wal
/sandbox/xdg/data/opencode/opencode.db
/sandbox/xdg/data/opencode/opencode.db-shm
/sandbox/xdg/data/opencode/opencode.db-wal
```

All initially absent EXCEPT L09 source main pathname: exists=true,
kind="directory", mode=448 (0700). That directory remains unchanged through final
snapshot; its other five nodes remain absent. Healthy selected main database must
be a regular file. Recovery preserves pathname/placement. File modes and WAL/SHM
presence/modes are measured, not required equal across snapshots. Stop/restart
does not require deleting main files. Config/registration/temp inventories and
normal-boundary requirements remain unchanged.

## L08 parent failure and settling

Retain one service start CLI. Expected stderr substring:
`Timed out waiting for the background service to start`; exit1/empty stdout.
Do not require a daemon-specific port-in-use message.

After CLI01 record exactly one additional auxiliary operation:

```text
id="L08:observe:port-settled",kind="observe",profile_id=null,
request={subject:"processes",target:null}
```

Use existing Observe schema. Preserve CLI01's actual exit snapshot, including
pending unsuccessful contenders. Observe.before records start of later settling.
Poll/reap owned descendants until no live daemon-role startup contender remains,
bounded180000ms and existing scenario deadline. Do not signal contenders to create
success. Successful result.error=null, result.observed=operation.after; elapsed_ms
measures complete settling. Preserve all generations. Fixture remains alive,
listens41001, registrations absent; final has no live daemon-role contender.
On timeout retain observation error="timeout", incomplete/capture_timeout;
generation-owned cleanup still runs. No extra CLI child/scenario/global limit.

## L09 real failed startup

Do NOT create malformed /sandbox/config/opencode.json; it and its temp stay absent.
Seed the owned database directory above BEFORE initial snapshot. F unchanged.
Keep four CLI invocations and authenticated failed-info operation:

- CLI01 exit1 containing `Background service failed to start`.
- OLD-auth failed-info500, existing unwrapped identity envelope.
- CLI02 status `stopped\n`; failed daemon remains alive/registered.
- CLI03 exit1 same diagnostic, same failed registered generation.
- CLI04 stop succeeds/empty output, removes registration and ends generation.

Blocking directory remains0700 until cleanup.

## Provenance, invalid mutation and recovery comparisons

Established role/provenance stays associated with same (pid,start_identity) when
termination makes argv/executable unavailable. Do not downgrade solely for that
reason. Do not invent current argv/executable/state/liveness. Ended generations
stay recorded ended; dead-daemon marker null. Registration/API PIDs are namespace
PIDs: resolve Process.namespace_pid then follow measured host generation.

N01–N06 compare registered healthy generation and exact config bytes before/after
invalid mutation. Unregistered transient contenders remain separate evidence;
their appearance/disappearance does not prove selected service replacement.
Recovery compares placement/healthy main-file requirement, not WAL/SHM equality.

## Evidence versions

Root binds v1.5 specification/oracle/report hashes in NEW evidence. Preserve frozen
v1.4 documents/reports and53 protected paths unchanged; never reinterpret old
captures as v1.5. Existing compiled build records/binaries/configuration/identity
are reused unchanged. Raw capture alone never accepts full CLI/M0/native Rust.
