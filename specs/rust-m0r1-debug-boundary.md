# Debug boundary discovery v0.4

The three-case V01–V03 boundary profile extends the accepted v0.3 discovery.
Final 21-case debug qualification, native Rust parity and full M0 remain open.
The paired v0.4.1 briefs and public input annex define this discovery only.

## Operator recipe

Execute from the continuation worktree's `rust` directory with pinned Bun1.4.2,
using `bun --no-env-file tools/probe-cli-debug.ts MODE`. ROOT uses a sanitized
environment and independently observes processes in the host PID namespace.
All paths below must be explicit absolute paths; choose fresh output locations.

Required environment:

- `OPENCODE_M0R1_DEBUG_DISCOVERY_PROFILE=boundary`
- `OPENCODE_M0R1_DEBUG_PRIOR_FIXTURE_MANIFEST=<Q>/m0r1-debug-inputs-v03-r1/manifest.json`
- `OPENCODE_M0R1_DEBUG_PRIOR_FIXTURE_MANIFEST_SHA256=5aaeaaeb0f5e148c2647c5b180d4f4b8d298e14fb883fea3079b28fb20a3bcd3`
- `OPENCODE_M0L_BASELINE_ROOT=<B>` pinned to3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a
- `OPENCODE_M0R1_LIFECYCLE_IDENTITY_MANIFEST=<Q>/m0r1-lifecycle-identity-manifest.json`

For `MODE=--prepare`, set `OPENCODE_M0R1_DEBUG_PREPARE_OUTPUT` to a fresh owned
directory. For `--preflight` and `--discover`, set
`OPENCODE_M0R1_DEBUG_FIXTURE_MANIFEST` to its generated manifest,
`OPENCODE_M0R1_DEBUG_FIXTURE_MANIFEST_SHA256` to independently verified SHA256,
and `OPENCODE_M0R1_DEBUG_AUDIT_OUTPUT` to a fresh audit output file.
Never load host dotenv/credentials/models/services. Preserve the real HOME string
while keeping its contents private inside the accepted sandbox. Source baseline,
previous evidence and user work remain immutable.

Preparation input manifest SHA256:
`c3cd7dd3e0d4d5826893aa558015bdd7d6b1bef88e9b9bbf96742e2a8cc343b4`.
ROOT independently verified all16 copied files/modes and the sole V01 absolute
explicit-config environment change. Preflight passed with zero source CLI
processes; independent cleanup checked13union generations and1019paths absent.
Python AST7, focused strict/lint and canonical Bun35/35 passed. Canonical tasks
were cached. Runtime evidence review is CLEAR for discovery only.

Each case records the integration request before plugin/config/agent observations
and both debug commands. Integration retries are bounded at5attempts,200ms delay,
10s per request; retain every reply. An unsuccessful boundary cannot establish
settled behavior. No SDK fixture plugin or application behavior is added.

## Captured observations

All3cases completed27ordered actions,6CLI captures,3real servers and18HTTP
responses in119.165s. Every integration request succeeded on its first attempt;
all88public plugin states per case were active. Every CLI returned0, empty stderr,
two-space JSON with final LF and no timeout/truncation.

V01 loads the absolute explicit file. Present/absent environment substitutions
produce username `owned-owned-env-`; file substitution produces
`owned "quoted" \ path` with surrounding whitespace trimmed. V02 contains8agents,
including alpha/zeta and excluding build. V03 contains10agents, adding nested/leaf,
owned and primary. Complete initial/after agent HTTP data agree in all3cases,
and CLI arrays equal that data sorted by ID. Config HTTP bytes stay unchanged.

Independent physical audit verified31union process generations and3723owned
paths absent; all12mandatory external mappings matched, with no errors.
Sampling is nonexhaustive. All1475protected C/R paths,7908baseline records,
1485resolved/native inputs and old/new owned fixtures retained their hashes.
A first ROOT sequence calculation treated the HTTP envelope as an array; it was
corrected to use its public data member. Raw captures were unchanged.

Raw report SHA256:
`02d06763c7440d8ee9d79e5891616cc69d5489005ae197aa10d35e81b9b4e467`.
Tooling and runtime evidence reviews are CLEAR. Retry/failure paths were not
exercised by these successful observations. Final repeatability/qualification,
native Rust parity and full M0 remain OPEN. Next work is the frozen final debug
reference, retaining21assertions over15shared input groups.

The delta archive in `evidence/rust-m0r1-debug-boundary/manifest.json` extends
the v0.3 delta over the v0.2 base. Restore in that order. Archive members are
SHA/length/mode checked after decompression; historical sources remain separate.
