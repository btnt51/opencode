# M0.25 — public replay operation

Root owns application/namespace execution. The tester runs no applications.
The single unittest validates frozen public evidence; it is not an independent
application replay. Requirements are the tester brief and shared schema amendments
v1.1.1–v1.1.3. Production writes: none.

From `rust/target/continuation-worktree/rust/e2e`:

```sh
ROOT_PLUGIN_COLD_REPORT_PATH=/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-plugin-cold/report.json \
ROOT_PLUGIN_COLD_BINDINGS_PATH=/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-plugin-cold/bindings.json \
ROOT_PLUGIN_COLD_FIXTURE_PATH=/home/btnt51/ai/opencode/specs/fixtures/rust-m0r1-plugin-cold/manifest.json \
ROOT_PLUGIN_COLD_ORACLES_PATH=/home/btnt51/ai/opencode/specs/rust-m0r1-plugin-cold-public-oracles.json \
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -v -s tests/cli-plugin-cold -p test_plugin_cold.py
```

Refs with `visibility:private` in accepted bindings/attestations are descriptors
verified by Root; the tester must not open them. Public qualification is readable.
Fixture archive members are opaque byte/mode/hash inputs; never execute them.
The immutable fixture exposes configuration_by_profile, archive member bindings,
and marker_record. Oracle.exact binds dispatch/settled streams; oracle.cold
separates empty/full characterization and functional verdicts.

The final capture has seven target invocations, six activation HTTP operations,
17 independently observed mandatory identities and62 physical process checks.
All target processes completed naturally. Earlier attempts remain explicit in
retained-attempts.json. No captured target is retried within a profile.

Cold commands start their managed service without pre-warming. Activation uses
90s total and30s/request or remaining; CLI30s. No timeout/read/transport/schema
error may be overwritten by a later successful request. All requests and target
processes run in separate persistent owned unshare+bwrap profiles, with original
S bytes and revision and /sandbox/cwd as the exact location.

Root checks every private original descriptor and actual namespace/process/path
cleanup separately. `/proc` sampling is not exhaustive; mandatory CLI/service/
controller identities were all observed. Full CLI/Rust/platform/native parity
is outside this qualification.
