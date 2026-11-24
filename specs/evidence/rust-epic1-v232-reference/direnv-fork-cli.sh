#!/bin/sh
set -eu
repo=$(CDPATH= cd -- "$(dirname -- "$0")/../../.." && pwd)
host="$repo/rust/target/v2-base-upgrade"
bun="$repo/rust/target/opencode-231-tools/bun"
exec "$bun" --no-env-file --define 'OPENCODE_VERSION:"2.3.2"' "$host/packages/cli/src/index.ts" "$@"
