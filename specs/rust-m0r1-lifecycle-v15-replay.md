# Lifecycle v1.5 qualification evidence

Scope: the fixed Linux aarch64 source-local and dev-compiled API-only lifecycle
reference profile, 32 scenarios and 130 CLI children. This evidence does not
establish native Rust CLI parity or complete M0.

Files under `specs/evidence/rust-m0r1-lifecycle-v15/` preserve gzip-compressed
original observations and audits without rewriting the raw report's unproven
status. Qualification is recorded separately. Decompress with Python's `gzip`
module; verify both compressed and decompressed SHA-256 against the qualification
manifest before interpreting the contents.

The first full independent validation is retained, including its failure.
The corrected checker follows the public namespace-lifetime/registered-generation
clarification. Replay uses the same immutable v1.5 report; the older v1.4 captures
are not reinterpreted. Numeric namespace identifiers can be recycled after a
namespace ends. Physical freshness proof uses distinct observed controller,
namespace-init and network-launcher generations, ancestry and frozen creation
policy, with nonoverlapping observations for reused identifiers.

The external observer samples owned descendants. It does not guarantee capture
of every short-lived process and is not a syscall trace. The generation mapping,
physical cleanup and namespace-lifetime audits supply separate evidence; a green
semantic test alone does not substitute for those audits.

Run the independent suite from `rust/e2e`, never the repository root:

```sh
python3 -B -m unittest discover -v -s tests/cli-lifecycle -p 'test_*.py'
```

Its public tester brief describes required baseline, identity, preflight, build,
manifest and runtime report environment inputs. Use the frozen Bun, genuine
compiled artifacts and pinned baseline; missing artifacts prevent full replay.
The raw report's absolute paths describe the original isolated run and are not
an instruction to operate on a current installed service.
