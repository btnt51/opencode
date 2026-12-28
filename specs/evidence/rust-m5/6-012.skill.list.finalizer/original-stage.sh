set -eu
root=$(pwd)
pr=$root/rust/target/seq-refactor-worktree
OPENCODE_BUN=$root/rust/target/opencode-231-tools/bun
package=$root/rust/target/v2-base-upgrade/packages/core
testfile=$pr/rust/e2e/tests/agent-context/original-effect-skill-failure.test.ts
sha256sum "$testfile" "$OPENCODE_BUN" rust/e2e/tests/plugin-server-registry/stage.py
git -C "$package" rev-parse HEAD
git diff --exit-code 0cb1d0f04eade50562487292f53f5146cb07734d v2-base-upgrade -- packages/core/src/{skill,state,plugin,rpc,plugin/host,plugin/promise}.ts packages/plugin/src/promise/adapter.ts packages/core/test/plugin/fixture.ts
profile=$(mktemp -d /tmp/e6-a7-original.XXXXXXXX)
trap 'python3 -c "import shutil,sys;shutil.rmtree(sys.argv[1])" "$profile"' EXIT
file=$(PYTHONPATH=rust/e2e/tests/plugin-server-registry python3 -B -c 'from pathlib import Path;from stage import stage; import sys; print(stage(*map(Path,sys.argv[1:])))' "$testfile" "$profile/workspace" "$package")
cmp "$testfile" "$file"
cd "$package"
env -i HOME="$profile" TMPDIR="$profile" XDG_DATA_HOME="$profile/data" XDG_CONFIG_HOME="$profile/config" XDG_STATE_HOME="$profile/state" XDG_CACHE_HOME="$profile/cache" PATH=/usr/sbin:/usr/bin:/bin timeout 180 unshare -Urnpf --mount-proc bash -ec 'ip link set lo up; "$@"; ps -eo pid,comm' run "$OPENCODE_BUN" test "$file" --timeout 30000
