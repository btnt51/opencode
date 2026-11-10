# TUI-HISTORY-REPAIR — public tester brief v1.2

Return test plan before writing. No app/tests/Git execution by tester: coordinator runs.
Use public HTTP/JSONL/subprocess behavior only; no production source/search, SQL,
storage inspection, introspection or fault injection. Ask for missing public details.

- **HR-1:** historical sessions missing displayed users reopen with complete chronology.
- **HR-2:** old visible assistant IDs/content and native history remain unchanged.
- **HR-3:** unrepresentable assistant identity mapping gives sanitized HTTP503; reads
  do not invent IDs, execute/replay models or change native data/sidecar state.
- **HR-4:** verify old→new compatibility through compiled executables/public operations.

Coordinator supplies absolute OPENCODE_RUST_OLD_BIN, OPENCODE_RUST_BIN,
OPENCODE_BUN and OPENCODE_BRIDGE_HOST. Old executable:
/home/btnt51/ai/opencode/rust/target/qualification/tui-old-projection-binary.
Treat artifacts as compiled programs. Existing serve arguments and public interfaces:
[TUI public contract](rust-tui-mvp-public-contract.md), including Basic auth and
message order asc/desc/default-desc. Synthetic credentials, loopback provider and
temporary isolated database/directory only. No paid calls or user databases.

Core case: old serve creates a session and completes two short prompts. Save public
assistant IDs/content and native committed history; confirm displayed users are
missing (otherwise invalid fixture). Stop old; current opens same DB/directory.
GET messages asc returns each user then its assistant with old assistant IDs intact.
Desc/default reverse that sequence. Repeat reads and current restart: stable results,
no new provider requests and unchanged public native history. Include identical
assistant content where useful to detect identity swaps; order is committed sequence.

User time.created: preserve already exposed valid user time; otherwise matching
admission time; otherwise first following preserved assistant.created; otherwise
session.created. Last two are derived display time, not exact admission time. Verify
stable fallback using public experimental HTTP admission without UI-admission metadata
but with preserved assistant identity. No advancing clock or guessed identities.

HR-3 case: old serve creates repair_failure and completes a prompt. Stop it; old binary
agent JSONL opens same DB/directory/provider/model/Bun/host (omit HTTP/TUI flags).
After ready send {id:1,op:"session.prompt",sessionID:"repair_failure",
itemID:"native_only",text:"NATIVE_ONLY"}; require admission and execution.completed.
Read {id:2,op:"session.history",sessionID:"repair_failure"}; then {id:3,op:"close"}.
Current serve against same profile returns sanitized503 for V2 messages; repeated
reads make no model calls; public native history retains both exchanges unchanged.
Do not edit storage to manufacture failures or missing timestamps.

Exclusive writes C=/home/btnt51/ai/opencode/rust/target/continuation-worktree:
rust/e2e/test_tui_history_repair.py, rust/e2e/fixtures/tui-history-repair/**.
Other agents work here: preserve their files. Python standard library.
From C/rust: PYTHONPATH=e2e python3 -B -m unittest -v test_tui_history_repair.

Public runtime details: [operations](rust-tui-history-repair-public-operations.md).
