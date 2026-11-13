# M0.26 public replay

Root executed Original; this single unittest validates saved public artifacts.
Run from rust/target/continuation-worktree/rust/e2e:

```sh
ROOT_PLUGIN_REMOTE_REPORT_PATH=/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-plugin-remote/report.json \
ROOT_PLUGIN_REMOTE_BINDINGS_PATH=/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-plugin-remote/bindings.json \
ROOT_PLUGIN_REMOTE_FIXTURE_PATH=/home/btnt51/ai/opencode/specs/fixtures/rust-m0r1-plugin-remote/manifest.json \
ROOT_PLUGIN_REMOTE_ORACLES_PATH=/home/btnt51/ai/opencode/specs/evidence/rust-m0r1-plugin-remote/oracles.json \
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -v -s tests/cli-plugin-remote -p test_plugin_remote.py
```

Private Ref descriptors are Root-verified; do not open them in replay. Namespace
FileRecord paths are data, never host paths to read. Opaque archive members may be
checked by bytes/hash/mode; no fixture/helper source interpretation or execution.
The fixed20commands are manifest.corpus; error/fallback semantics and permission
projection are in oracles.json and the paired public contract.

Actual Original:20CLI,42APIHTTP,81registry/GitHTTP,6transitions. Root verified
26mandatory actors,70physical process results,1180absent paths and namespace teardown.
Source/root public and private evidence bindings are retained; sampling is not exhaustive.
No additional models, external services or real user state participate.
