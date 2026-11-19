#!/bin/sh
set -eu

original=$1
owned=$2
electron=$3
cli_dist=$4
bun=$5
node=$6

test "$("$node" --version)" = v22.23.5
test "$("$bun" --version)" = 1.4.2
mount --bind "$original" "$original"
mount -o remount,bind,ro "$original"

checkout="$owned/checkout"
mkdir -p "$checkout/packages" "$owned/home" "$owned/config" "$owned/cache" "$owned/data" "$owned/state" "$owned/tmp"
for name in package.json bun.lock bunfig.toml node_modules tsconfig.json install; do
  if [ -e "$original/$name" ]; then ln -s "$original/$name" "$checkout/$name"; fi
done
for source in "$original"/packages/*; do
  name=$(basename "$source")
  if [ "$name" = desktop ]; then
    cp -a "$source" "$checkout/packages/$name"
  else
    ln -s "$source" "$checkout/packages/$name"
  fi
done

cd "$checkout/packages/desktop"
export PATH="$(dirname "$bun"):$(dirname "$node"):/usr/bin:/bin"
export HOME="$owned/home" XDG_CONFIG_HOME="$owned/config" XDG_CACHE_HOME="$owned/cache"
export XDG_DATA_HOME="$owned/data" XDG_STATE_HOME="$owned/state" TMPDIR="$owned/tmp"
export OPENCODE_VERSION=2.0.16 OPENCODE_CHANNEL=prod OPENCODE_CLI_TARGET=aarch64-unknown-linux-gnu
export OPENCODE_CLI_DIST="$cli_dist" APPIMAGE_TOOLS_PATH="$owned/appimage-tools"
export ELECTRON_BUILDER_CACHE="$owned/cache/electron-builder" NODE_OPTIONS=--max-old-space-size=4096

printf '%s\n' D06_STAGE_PREPARE
"$bun" scripts/prepare.ts
cmp "$cli_dist/cli-linux-arm64/bin/opencode" resources/opencode-cli
test "$(tr -d '\r\n ' < resources/opencode-cli.version)" = 2.0.16

printf '%s\n' D06_STAGE_VITE
"$bun" run build

printf '%s\n' D06_STAGE_PACKAGE
"$node" node_modules/electron-builder/cli.js --linux AppImage --arm64 --publish never \
  --config electron-builder.config.ts "-c.electronDist=$electron"

printf '%s\n' D06_STAGE_EXTRACT
appimage=dist/opencode-desktop-linux-arm64.AppImage
test -s "$appimage"
mkdir -p "$owned/extract"
realpath "$appimage" > "$owned/appimage.path"
(
  cd "$owned/extract"
  "$(cat "$owned/appimage.path")" --appimage-extract > "$owned/extract-image.log"
)
test -s "$owned/extract/squashfs-root/resources/app.asar"
cmp "$cli_dist/cli-linux-arm64/bin/opencode" "$owned/extract/squashfs-root/resources/opencode-cli"
test "$(tr -d '\r\n ' < "$owned/extract/squashfs-root/resources/opencode-cli.version")" = 2.0.16
printf '%s\n' D06_STAGE_PACKAGE_CHECKS_PASSED
