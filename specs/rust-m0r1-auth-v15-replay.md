# CLI Auth v1.5 evidence and replay

Use the committed history archive plus the result delta archive under
`specs/evidence/rust-m0r1-auth-history` and `specs/evidence/rust-m0r1-auth-v15`.
Verify each archive SHA256 against its manifest, then verify every decompressed
member's SHA256, length and mode. Restore history qualification-relative files
first and overlay the result delta; historical snapshots keep their own names.
The result delta binds the base history SHA256. Its78members passed roundtrip
verification; the base history's3867members did too.

Old reports/manifests retain their original absolute provenance paths. Restore
owned fixture inputs at those paths to adjudicate the stored report. Do not
rebase or rewrite evidence. A different location/runtime/platform requires a new
frozen input profile and capture; it cannot inherit this acceptance.

From the continuation worktree's `rust/e2e`, the public artifact checker is:

```sh
env -i HOME="$HOME" PATH=/usr/bin:/bin LANG=C.UTF-8 LC_ALL=C.UTF-8 \
  OPENCODE_M0R1_AUTH_REPORT=/home/btnt51/ai/opencode/rust/target/qualification/m0r1-auth-runtime-v15-r4.report.json \
  OPENCODE_M0R1_AUTH_FIXTURE_MANIFEST=/home/btnt51/ai/opencode/rust/target/qualification/m0r1-auth-inputs-v15-r4/manifest.json \
  OPENCODE_M0R1_AUTH_FIXTURE_MANIFEST_SHA256=234ecd3f7400f1aaddb73d782f9441fa753edd4221aadbf67d379fef2c7228f7 \
  /usr/bin/python3 -I -B -m unittest discover -v -s tests/cli-auth -p test_evidence.py
```

This validates immutable artifacts and synthetic rejection/continuation cases;
it does not rerun the application or independently observe old processes.
`run-auth-independent.py` additionally preserves the original workspace guard
map. That historical guard includes existing user work and is not portable to a
modified checkout. Do not weaken old guards to make a new checkout pass.

Fresh execution uses `rust/tools/probe-cli-auth.ts --preflight|--run`, pinned
baseline/runtime/dependency identity, independently frozen owned inputs and
sanitized environment. Retained `run-auth-qualification.py` records the exact
original recipe: HOME string preserved with contents private, dotenv disabled,
private writable state/network and bounded processes. Freeze a new preservation
map for new work; do not overwrite previous runs or expose host credentials.
External physical audit must run in the same host PID namespace and verify both
reported and independently observed generations plus owned-path absence.

Qualification still requires trusted source/runtime provenance, isolation,
physical cleanup, required checks and review. A producer exit0 or artifact test
success alone cannot accept a fresh runtime capture. Native Rust parity, other
platforms/channels and the complete M0 worklist remain open.
