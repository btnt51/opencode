# Public tester brief v1.1 — debug reference

Task M0-R1-CLI-DEBUG-REFERENCE. Baseline3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.
Return test plan first. Test exactly21assertions over15shared groups in public
annex against frozen public input/expected fixtures, independently of producer
assertion booleans. Complete records matter, not counts/sentinel absence alone.

- DBGREF01: Verify exact assertion/group catalog, literal bytes/modes/environment
  presence/absence and independent immutable expected fixtures.
- DBGREF02: Verify pinned baseline/runtime identity and fixture hashes; execution
  uses isolated owned inputs.
- DBGREF03: Check ordered public captures, complete stdout/public stderr,
  exit/signal/bounds and HTTP method/path/status/body. All ten boundary groups require integration
  then plugin status200 before config/agent reads. Retain complete bodies without
  asserting unrelated inventory order/membership. Required plugin IDs:
  opencode.agent, opencode.config.agent, opencode.config.reference,
  opencode.config.compatibility, opencode.config.worktree; active, no failedstate.
- DBGREF04: Check annex's21exact public expectations: JSON records, source order,
  sorted agents, errors, redaction limits and unchanged HTTP/input evidence.
- DBGREF05: Check schema1.1 required fields/21assertion results. Producer
  status:complete means capture complete only; functional_pass describes producer
  checks. Require external_audit_pending:true/final_accepted:false. Missing capture,
  timeout/truncation, unknown identity or required boundary failure cannot yield
  complete capture; observable mismatch cannot pass functional checks.
- DBGREF06: Separately supplied ROOT audit binds public capture and both fixtures,
  confirms physical cleanup, mandatory external mappings and unchanged protected
  inputs. Final qualification also requires tests/review. Producer cannot accept
  itself. Sampling may be nonexhaustive if accurately disclosed.

Interfaces: DEBUG_REFERENCE_REPORT, DEBUG_REFERENCE_INPUTS,
DEBUG_REFERENCE_EXPECTED, DEBUG_REFERENCE_AUDIT are absolute paths ROOT supplies.
Read only these PUBLIC artifacts plus annex/brief. NEVER open raw_capture.path,
production files/diffs or introspect implementation. Raw private streams/chunks
are ROOT-only; public report binds raw SHA/length. Exact group/action schema is
in annex. CLI: debug/debug config/debug agents/serve --service. HTTP uses
location[directory]=/sandbox/cwd with authenticated requests.

Successful JSON: exit0, empty stderr, nullsignal, two-space indent/finalLF,
no timeout/truncation. Missing file: exit1/empty stdout/public first diagnostic
ClientError: UnexpectedStatus: 500 followed by LF; private traceback omitted.
Clean config: document /sandbox/config/opencode.json info:{} then its directory.
Absolute variant resolves username owned-owned-env- and trimmed quoted filetext.
Unsupportedflags exit1 with exact frozen help/error. Config masks ownedcredentials,
agents retain original requeststrings. Fullvalues live in frozenfixtures.

Own ONLY C/rust/e2e/tests/cli-debug/**, fresh context, no acceptedtest edits.
C=/home/btnt51/ai/opencode/rust/target/continuation-worktree. ROOT executes commands;
read-only inspection limited topublicinputs/ownedtests. Pythonstdlib unittest:
from C/rust/e2e run python3 -m unittest discover -s tests/cli-debug -p 'test_*.py'.
No thirdpartydependencies or generic malformed-report framework. Ask coordinator
if contract insufficient. Fixed source reference only; nativeparity/fullM0open.

Mechanical v1.1 clarification: exact nested identity/input bindings are in the
public annex; compare frozen expected.identity including resolved dependencies,
with report identity.verified:true. Required active plugin IDs are opencode.agent,
opencode.config.agent,opencode.config.reference,opencode.config.compatibility,
opencode.config.worktree. Public audit minima derive from public application
CLI/server actions; matching0/0 cannot pass. Raw artifacts remain ROOT-only.

Annex field clarification: declared-input hash maps exclude mutable runtime state;
preservation.verified/unchanged reflect actual fixture verification. Compare
identity to frozen identity plusverified:true. Normalize startupattempt IDs and
server_launch/server publickind; private traceback hashes are evidenceonly.

Analyst additive clarification v1.1: public CLI records include optional
 two_space_JSON_with_final_LF:boolean whenever stdout_json exists. Derive it from
actual captured stdout text versus two-space serialization of actual parsed JSON
plus LF, never from the expected flag. Existing frozen fixtures/tests stay fixed.

Revision v1.1 supersedes earlier boundary scope: P02,P03,E01,E02-new,E02-legacy,
E02-precedence,E03,V01,V02,V03 establish integration200 then plugin200/five IDs
active/no failedstates BEFORE ANY config/agent observation. New seven groups
insert <group>-activation and <group>-plugins after server launch, preserving
existing actionIDs. Both initial/final agent HTTP records equal frozen complete
prior later records (including arrayorder), CLI equals sorted data. Do not poll
for expected lists or permit transient empty arrays. Exactly15groups/21assertions,
26CLI/13servers/66HTTP before extra startupattempts. Earlystartup remains open.
Prior r1/r2 failures remain unaccepted. Fixtures freeze from prior observations,
not v1.1 candidate. Capture/cleanup/provenance/tests/review requirements unchanged.
