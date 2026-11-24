#!/bin/sh
set -eu
repo=$(CDPATH= cd -- "$(dirname -- "$0")/../../.." && pwd)
host="$repo/rust/target/v2-base-upgrade"
bun="$repo/rust/target/opencode-231-tools/bun"
PATH="$(dirname -- "$bun"):/home/btnt51/.local/bin:$PATH"
export PATH
exec "$bun" --no-env-file --preload "$host/packages/cli/node_modules/@opentui/solid/scripts/preload.js" --define 'OPENCODE_VERSION:"2.3.2"' "$host/packages/cli/src/index.ts" "$@" 2>"$TMPDIR/../host-scope.jsonl"
