# M0-R1-CLI-SERVICE public tester brief v1.1

Requirements R1V01–08. Normative companion: `rust-m0r1-service-public-contract.md`.
Apply exact v1.1 companion schema. Plan first; fresh context.
Read only supplied public contracts/owned tests. No production search/read,
introspection, observation-derived expectations or private tracebacks.
Root alone runs all checks. Own new rust/e2e/tests/cli-service/ tests/fixtures,
Python stdlib only. Preserve others' work.

Public CLI: <BUN> --no-env-file ABS/probe-cli-service.ts --preflight|--run.
Exactly one argument. Missing/unknown/duplicate/combined args: exit2, stdout
empty, stderr exactly usage: probe-cli-service.ts --preflight|--run followedLF.
Configuration OPENCODE_M0L_BASELINE_ROOT; no caller cases/fixtures/defines/output
destinations. Valid modes emit one canonical JSON document, empty stderr;
exit0 complete; exit1 blocked/incomplete. No import API.

R1V01–02: validate pinned baseline/Bun/source identity,8 recorded build profiles,
frozen selected dependency identity,12 controls, effective env names, HOME/UID,
bounds, namespace PID ownership attestations and cleanup. Reject unauthorized
registrations/missing evidence.

R1V03–06: independently validate all ordered165 scenarios/207 children, exact
argv/profile associations, stdout/status, before/after bytes/modes, password
shape/stability/redaction, rejected migration preservation, first eligible
registration precedence, absent/corrupt/unreachable status, absent/corrupt stop.

R1V07: literal independent positive anchors and isolated negative mutations for
each channel filename/DB mapping, migration row/version/order, shared-reader
transition, secrets, identity, inventory/output/state/ownership/cleanup. Missing
cases fail; no skips. Report case/clause IDs, no raw application stderr/private
traces. Never start capture from tests.

R1V08: fixed Linux/aarch64/uid1000/Bun1.4.2 reference only. Healthy discovery,
actual stop/start/restart/network lifecycle/listening ports, broader CLI,
platforms/Rust/fullM0 remain open.

Root supplies OPENCODE_M0R1_SERVICE_REPORT and
OPENCODE_M0R1_SERVICE_PREFLIGHT_REPORT; OPENCODE_REPO/OPENCODE_BUN identify
controller/runtime. Positive preflight needs
OPENCODE_M0R1_SERVICE_ALLOW_PREFLIGHT=1. Argument/config negatives and synthetic
fixtures require no reports. Preserve actual HOME in controller invocations.

Root runs from rust/e2e:
python3 -B -m unittest discover -s tests/cli-service -p 'test_*.py'

Return test plan first, then static authoring evidence and unresolved public
contract questions before root execution.

v1.1: root supplies frozen identity via
OPENCODE_M0R1_SERVICE_IDENTITY_MANIFEST; tests may read that public artifact,
never production. Validate exact key/path/profile order and PID relationships;
root independently audits measured ownership/cleanup. No strict OS source
isolation claimed. Missing manifest fails identity-dependent checks.
