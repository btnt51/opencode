# Plugin CLI settled-reference replay v1.4

Scope and final status are in [the qualification record](rust-m0r1-plugin-v14-qualification.json).
The pinned baseline is 3c50f3a2c00e0daab0043d3ce309c6fe1ec6ff6a.
This corpus contains 36 cases and 65 plugin commands, 17 explicit server launches
and 66 actual HTTP preparation requests. It exercises owned offline fixtures after explicit
server activation. Cold startup, remote resolution, broad plugin lifecycle and
native Rust parity remain open.

## Saved evidence

With the original qualification directory and frozen fixtures retained, run from
`rust/target/continuation-worktree/rust/e2e`:

```sh
OPENCODE_M0R1_PLUGIN_CAPTURE_REPORT=/home/btnt51/ai/opencode/rust/target/qualification/m0r1-plugin-runtime-v14-r2.report.json \
OPENCODE_M0R1_PLUGIN_FIXTURE_MANIFEST=/home/btnt51/ai/opencode/rust/target/qualification/m0r1-plugin-preparation-r1-fixtures/manifest.json \
OPENCODE_M0R1_PLUGIN_FIXTURE_MANIFEST_SHA256=885b03c8589bbaf40ae904c64f1f73bdf4bfcdf634920724e42eaf8df2783c13 \
OPENCODE_M0R1_PLUGIN_EVIDENCE_BINDINGS=/home/btnt51/ai/opencode/rust/target/qualification/m0r1-plugin-runtime-v14-r2-audit-r2-bindings.json \
PYTHONPATH=tests/cli-plugin python3 -B -m unittest discover -v -s tests/cli-plugin -p 'test_*.py'
```

No model key, host daemon or external network is used. Missing mandatory inputs
fail. The root-owned test execution additionally freezes binding/artifact,
fixture, test and protected-source bytes before and after validation.

Qualification evidence_archives lists original paths, raw SHA256, compressed
SHA256 and repository archive paths. Preserve raw bytes when restoring files;
never rewrite recorded paths or digests to fit a new report. The prepared 424-entry
fixture archive is retained under specs/evidence/rust-m0r1-plugin-preparation.
Historical oracle ZIPs and failed validation logs remain separate from the final
oracle, which is identified in the qualification record.

Saved-data validation checks the corpus and bound evidence. Physical absence and
actual process/namespace/Git observations come from the separately recorded
root audits. Replaying data does not repeat those runtime observations.

## Fresh capture

Use the committed rust/tools/probe-cli-plugin.ts --run with its required baseline,
identity and frozen-fixture environment inputs. The archived root runtime wrapper
records sanitized execution, an external process/Git-ref observer and before/after
input hashes. Its audit wrapper binds mandatory generations, exact case/shared
cleanup and all discovered physical resources. A fresh capture must use new output
names and pass its own audits, full saved-evidence suite and review before it can
be accepted. Raw complete and qualification unproven are intentionally separate.
